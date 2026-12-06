"""Earn, redeem and refund points on a reward account."""

from protean.fields import Identifier, Integer, String
from protean.utils.globals import current_domain
from protean.utils.mixins import handle

from loyalty.campaign.multiplier import active_points_multiplier
from loyalty.domain import loyalty
from loyalty.reward.reward_account import RewardAccount


@loyalty.command(part_of="RewardAccount")
class EarnPoints:
    account_id: str = Identifier(required=True)
    amount: int = Integer(required=True)
    reason: str = String(max_length=255, default="order")


@loyalty.command(part_of="RewardAccount")
class RedeemPoints:
    account_id: str = Identifier(required=True)
    amount: int = Integer(required=True)
    reason: str = String(max_length=255, default="redemption")


@loyalty.command(part_of="RewardAccount")
class RefundPoints:
    account_id: str = Identifier(required=True)
    amount: int = Integer(required=True)
    reason: str = String(max_length=255, default="redemption_refund")


@loyalty.command_handler(part_of=RewardAccount)
class PointsHandler:
    @handle(EarnPoints)
    def earn(self, command: EarnPoints) -> None:
        repo = current_domain.repository_for(RewardAccount)
        account = repo.get(command.account_id)
        # Cross-aggregate read: an active points_multiplier PromoCampaign boosts the
        # points earned. With no active campaign the multiplier is 1 (no change).
        multiplier = active_points_multiplier()
        effective = command.amount * multiplier
        reason = command.reason if multiplier == 1 else f"{command.reason} (x{multiplier} promo)"
        account.earn_points(effective, reason=reason)
        repo.add(account)

    @handle(RedeemPoints)
    def redeem(self, command: RedeemPoints) -> None:
        repo = current_domain.repository_for(RewardAccount)
        account = repo.get(command.account_id)
        account.redeem_points(command.amount, reason=command.reason)
        repo.add(account)

    @handle(RefundPoints)
    def refund(self, command: RefundPoints) -> None:
        # No promo multiplier: the saga passes the exact points the redemption reserved.
        repo = current_domain.repository_for(RewardAccount)
        account = repo.get(command.account_id)
        account.refund_points(command.amount, reason=command.reason)
        repo.add(account)
