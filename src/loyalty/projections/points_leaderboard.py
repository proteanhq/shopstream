"""PointsLeaderboard — a CACHE-backed projection of live points balances.

Exercises a cache-backed projection (`cache="loyalty"`, backed by Redis in real envs
and an in-memory cache in tests) — distinct from the database-backed projections used
everywhere else in ShopStream. Cache-backed projections are written via `current_domain.cache_for(...).add(instance)`
and read via `cache_for(...).get(key)` (or `view_for(...)`), NOT `repository_for(...)` —
that routes to a database provider and fails for a cache projection (provider is None).
"""

from protean.core.projector import on
from protean.fields import Identifier, Integer, String
from protean.utils.globals import current_domain

from loyalty.domain import loyalty
from loyalty.reward.events import (
    PointsEarned,
    PointsRedeemed,
    PointsRefunded,
    RewardAccountEnrolled,
)
from loyalty.reward.reward_account import RewardAccount


@loyalty.projection(cache="loyalty")
class PointsLeaderboard:
    account_id: str = Identifier(identifier=True, required=True)
    customer_id: str = String(required=True)
    tier: str | None = String()
    points_balance: int = Integer(default=0)


# Not marked idempotent=True: Protean keeps no processed-message marker for a
# cache-backed projection, so the option would do nothing. No handler adds to a
# stored value: enrolment writes a zero balance and the points handlers write
# the absolute balance_after from the event. So a redelivery that arrives before
# any newer event leaves the entry unchanged. A late one restores an older balance.
@loyalty.projector(projector_for=PointsLeaderboard, aggregates=[RewardAccount])
class PointsLeaderboardProjector:
    @on(RewardAccountEnrolled)
    def on_enrolled(self, event: RewardAccountEnrolled) -> None:
        current_domain.cache_for(PointsLeaderboard).add(
            PointsLeaderboard(
                account_id=event.account_id,
                customer_id=event.customer_id,
                tier=event.tier,
                points_balance=0,
            )
        )

    @on(PointsEarned)
    def on_earned(self, event: PointsEarned) -> None:
        self._set_balance(event.account_id, event.balance_after)

    @on(PointsRedeemed)
    def on_redeemed(self, event: PointsRedeemed) -> None:
        self._set_balance(event.account_id, event.balance_after)

    @on(PointsRefunded)
    def on_refunded(self, event: PointsRefunded) -> None:
        self._set_balance(event.account_id, event.balance_after)

    def _set_balance(self, account_id: str, balance: int) -> None:
        # Read the existing entry through view_for (which builds the cache key),
        # then re-write the updated record through the cache provider.
        entry = current_domain.view_for(PointsLeaderboard).get(account_id)
        entry.points_balance = balance
        current_domain.cache_for(PointsLeaderboard).add(entry)
