"""Domain tests for RewardAccount.refund_points (a failed redemption's refund)."""

import pytest
from protean.exceptions import ValidationError

from loyalty.reward.events import PointsEarned, PointsRefunded, TierUpgraded
from loyalty.reward.reward_account import RewardAccount


def _account(points=0):
    account = RewardAccount.enroll(customer_id="cust-refund")
    if points:
        account.earn_points(points)
    account._events.clear()
    return account


class TestRefundPoints:
    def test_refund_adds_to_the_balance(self):
        account = _account(points=200)
        account.refund_points(50)
        assert account.points_balance == 250

    def test_refund_leaves_lifetime_points_and_tier_unchanged_across_a_threshold(self):
        account = _account(points=900)
        account.refund_points(900)  # earn_points(900) here would reach silver
        assert account.points_balance == 1800
        assert account.lifetime_points == 900
        assert account.tier == "bronze"

    def test_refund_records_one_adjust_ledger_entry(self):
        account = _account(points=200)
        entries_before = len(account.entries)
        account.refund_points(40, reason="redemption_refund:red-1")
        assert len(account.entries) == entries_before + 1
        entry = account.entries[-1]
        assert entry.entry_type == "adjust"
        assert entry.amount == 40
        assert entry.balance_after == 240
        assert entry.reason == "redemption_refund:red-1"

    def test_refund_raises_only_points_refunded(self):
        account = _account(points=900)
        account.refund_points(900, reason="redemption_refund:red-1")
        assert len(account._events) == 1
        event = account._events[0]
        assert isinstance(event, PointsRefunded)
        assert event.points == 900
        assert event.balance_after == 1800
        assert event.reason == "redemption_refund:red-1"
        assert event.customer_id == "cust-refund"
        assert not any(isinstance(e, (PointsEarned, TierUpgraded)) for e in account._events)

    @pytest.mark.parametrize("amount", [0, -10])
    def test_non_positive_refund_is_rejected(self, amount):
        account = _account(points=200)
        with pytest.raises(ValidationError):
            account.refund_points(amount)
        assert account.points_balance == 200
        assert account._events == []
