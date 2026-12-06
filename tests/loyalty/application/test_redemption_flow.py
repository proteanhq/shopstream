"""RedemptionSaga flow tests at the application layer.

The saga's full multi-step logic (reserve → issue → complete, and the compensation branch) is
proven deterministically by the unit tests in ``tests/loyalty/domain/test_redemption_saga.py``
(via ``given`` + mocked dispatch).

Here we drive the saga against real aggregates. Processing ``RequestRedemption`` synchronously
fires the start handler, which reserves points on the RewardAccount and creates the redemption;
the remaining steps (issue voucher → complete, or compensate on failure) now cascade in the same
synchronous pass. Multi-step process managers cascade under ``event_processing="sync"`` since
proteanhq/protean#1048 was fixed, so the saga runs to a terminal state deterministically.
"""

from datetime import UTC, datetime

import pytest
from protean import current_domain

from loyalty.campaign.management import ActivateCampaign, LaunchCampaign
from loyalty.projections.points_leaderboard import PointsLeaderboard
from loyalty.projections.redemption_view import RedemptionView, RedemptionViewProjector
from loyalty.projections.reward_account_view import RewardAccountView
from loyalty.redemption.commands import RequestRedemption
from loyalty.redemption.events import PointsReserved
from loyalty.redemption.saga import RedemptionSaga
from loyalty.reward.enrollment import EnrollRewardAccount
from loyalty.reward.points import EarnPoints
from loyalty.reward.reward_account import RewardAccount


def _funded_account(customer_id="cust-redeem", points=500):
    account_id = current_domain.process(EnrollRewardAccount(customer_id=customer_id), asynchronous=False)
    current_domain.process(EarnPoints(account_id=account_id, amount=points, reason="seed"), asynchronous=False)
    return account_id


def _balance(account_id):
    return current_domain.repository_for(RewardAccount).get(account_id).points_balance


def _request(account_id, points, reward_code="GIFT10"):
    return current_domain.process(
        RequestRedemption(account_id=account_id, points=points, reward_code=reward_code),
        asynchronous=False,
    )


def _view(redemption_id):
    return current_domain.repository_for(RedemptionView).get(redemption_id)


def _assert_refunded(account_id, redemption_id, points):
    assert _view(redemption_id).status == "compensated"
    account = current_domain.repository_for(RewardAccount).get(account_id)
    refunds = [e for e in account.entries if e.entry_type == "adjust"]
    assert len(refunds) == 1
    assert refunds[0].amount == points
    assert refunds[0].reason == f"redemption_refund:{redemption_id}"


class TestRedemptionStart:
    """Deterministic behaviour: the saga starts, reserves points, and records the redemption."""

    def test_request_reserves_points_on_the_account(self):
        account_id = _funded_account(points=500)
        _request(account_id, points=120)
        # The saga's start handler reserved (spent) the points on the account.
        assert _balance(account_id) == 380

    def test_request_creates_redemption_projection(self):
        account_id = _funded_account(customer_id="cust-redeem-2", points=300)
        rid = _request(account_id, points=50, reward_code="GIFT5")

        view = _view(rid)
        assert view.account_id == account_id
        assert view.points == 50
        assert view.reward_code == "GIFT5"
        # The saga cascades to a terminal state in the same synchronous pass.
        assert view.status == "completed"


@pytest.mark.protean_bug(
    issue=1048,
    state="guard",
    bug="Multi-step process managers don't cascade under `sync`.",
)
class TestRedemptionFullFlow:
    """Full saga completion — cascades synchronously (proteanhq/protean#1048 fixed)."""

    def test_successful_redemption_completes_and_spends_points(self):
        account_id = _funded_account(points=500)
        rid = _request(account_id, points=120, reward_code="GIFT10")

        view = _view(rid)
        assert view.status == "completed"
        assert view.voucher_code and view.voucher_code.startswith("VCHR-")
        assert _balance(account_id) == 380  # points spent, not refunded

    def test_voucher_failure_compensates_and_refunds_points(self):
        account_id = _funded_account(customer_id="cust-redeem-fail", points=500)
        rid = _request(account_id, points=100, reward_code="FAIL-STOCK")

        view = _view(rid)
        assert view.status == "compensated"
        assert _balance(account_id) == 500  # compensation refunded the reserved points


class TestFailedRedemptionRefund:
    """A failed redemption returns exactly the reserved points and nothing more."""

    def test_refund_ignores_an_active_points_multiplier(self):
        account_id = _funded_account(customer_id="cust-refund-promo", points=500)
        campaign_id = current_domain.process(
            LaunchCampaign(
                campaign_code="DOUBLE",
                name="Double points",
                discount_type="points_multiplier",
                discount_value=2,
            ),
            asynchronous=False,
        )
        current_domain.process(ActivateCampaign(campaign_id=campaign_id), asynchronous=False)
        current_domain.process(EarnPoints(account_id=account_id, amount=10, reason="promo"), asynchronous=False)
        assert _balance(account_id) == 520  # the x2 campaign is in effect

        rid = _request(account_id, points=100, reward_code="FAIL-STOCK")

        _assert_refunded(account_id, rid, points=100)
        assert _balance(account_id) == 520

    def test_refund_adds_no_lifetime_points_and_keeps_the_tier(self):
        account_id = _funded_account(customer_id="cust-refund-tier", points=900)
        rid = _request(account_id, points=900, reward_code="FAIL-STOCK")

        _assert_refunded(account_id, rid, points=900)

        account = current_domain.repository_for(RewardAccount).get(account_id)
        assert account.points_balance == 900
        assert account.lifetime_points == 900
        assert account.tier == "bronze"

    def test_refund_restores_the_account_view_balance_only(self):
        account_id = _funded_account(customer_id="cust-refund-view", points=500)
        rid = _request(account_id, points=100, reward_code="FAIL-STOCK")

        _assert_refunded(account_id, rid, points=100)

        view = current_domain.repository_for(RewardAccountView).get(account_id)
        assert view.points_balance == 500
        assert view.lifetime_points == 500
        assert view.tier == "bronze"

    def test_refund_restores_the_leaderboard_balance(self):
        account_id = _funded_account(customer_id="cust-refund-board", points=500)
        rid = _request(account_id, points=100, reward_code="FAIL-STOCK")

        _assert_refunded(account_id, rid, points=100)

        entry = current_domain.view_for(PointsLeaderboard).get(account_id)
        assert entry.points_balance == 500


class TestRedemptionRejected:
    """An account that cannot cover the redemption: the saga records the rejection."""

    def test_insufficient_balance_persists_the_rejected_saga(self):
        account_id = _funded_account(customer_id="cust-redeem-poor", points=40)
        rid = _request(account_id, points=100)

        # The saga's rejection is stored. Before the pre-check, the failed nested
        # RedeemPoints rolled back the saga's own transaction, so nothing was stored.
        stream = f"{RedemptionSaga.meta_.stream_category}-{rid}"
        transitions = current_domain.event_store.store.read(stream)
        assert len(transitions) == 1
        assert transitions[0].data["state"]["status"] == "rejected"
        assert transitions[0].data["state"]["failure_reason"] == "Points balance cannot be negative"
        assert _balance(account_id) == 40  # nothing was deducted


class TestRedemptionViewOutOfOrder:
    def test_update_before_the_view_exists_is_skipped(self):
        repo = current_domain.repository_for(RedemptionView)
        assert repo.get_or_none("redemption-not-yet-viewed") is None

        RedemptionViewProjector().on_points_reserved(
            PointsReserved(
                redemption_id="redemption-not-yet-viewed",
                account_id="acct-x",
                points=10,
                reserved_at=datetime.now(UTC),
            )
        )

        assert repo.get_or_none("redemption-not-yet-viewed") is None
