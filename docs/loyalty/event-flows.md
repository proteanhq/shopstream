## Event Flow: PromoCampaign

```mermaid
flowchart TD
    subgraph loyalty_campaign_campaign_PromoCampaign[PromoCampaign]
        agg_loyalty_campaign_campaign_PromoCampaign[PromoCampaign]
        cmd_loyalty_campaign_management_ActivateCampaign[/ActivateCampaign/]
        cmd_loyalty_campaign_management_ExpireCampaign[/ExpireCampaign/]
        cmd_loyalty_campaign_management_LaunchCampaign[/LaunchCampaign/]
        cmd_loyalty_campaign_management_PauseCampaign[/PauseCampaign/]
        evt_loyalty_campaign_events_CampaignActivated([CampaignActivated])
        evt_loyalty_campaign_events_CampaignExpired([CampaignExpired])
        evt_loyalty_campaign_events_CampaignLaunched([CampaignLaunched])
        evt_loyalty_campaign_events_CampaignPaused([CampaignPaused])
        hdlr_loyalty_campaign_management_PromoCampaignHandler[PromoCampaignHandler]
    end
    cmd_loyalty_campaign_management_ActivateCampaign --> hdlr_loyalty_campaign_management_PromoCampaignHandler
    cmd_loyalty_campaign_management_ExpireCampaign --> hdlr_loyalty_campaign_management_PromoCampaignHandler
    cmd_loyalty_campaign_management_LaunchCampaign --> hdlr_loyalty_campaign_management_PromoCampaignHandler
    cmd_loyalty_campaign_management_PauseCampaign --> hdlr_loyalty_campaign_management_PromoCampaignHandler
    hdlr_loyalty_campaign_management_PromoCampaignHandler --> agg_loyalty_campaign_campaign_PromoCampaign
    agg_loyalty_campaign_campaign_PromoCampaign --> evt_loyalty_campaign_events_CampaignActivated
    agg_loyalty_campaign_campaign_PromoCampaign --> evt_loyalty_campaign_events_CampaignExpired
    agg_loyalty_campaign_campaign_PromoCampaign --> evt_loyalty_campaign_events_CampaignLaunched
    agg_loyalty_campaign_campaign_PromoCampaign --> evt_loyalty_campaign_events_CampaignPaused
```

## Event Flow: PoisonPill

```mermaid
flowchart TD
    subgraph loyalty_dlq_poison_PoisonPill[PoisonPill]
        agg_loyalty_dlq_poison_PoisonPill[PoisonPill]
        cmd_loyalty_dlq_poison_EmitPoison[/EmitPoison/]
        evt_loyalty_dlq_poison_PoisonDetonated([PoisonDetonated])
        hdlr_loyalty_dlq_poison_EmitPoisonHandler[EmitPoisonHandler]
    end
    cmd_loyalty_dlq_poison_EmitPoison --> hdlr_loyalty_dlq_poison_EmitPoisonHandler
    hdlr_loyalty_dlq_poison_EmitPoisonHandler --> agg_loyalty_dlq_poison_PoisonPill
    agg_loyalty_dlq_poison_PoisonPill --> evt_loyalty_dlq_poison_PoisonDetonated
```

## Event Flow: Redemption

```mermaid
flowchart TD
    subgraph loyalty_redemption_redemption_Redemption[Redemption]
        agg_loyalty_redemption_redemption_Redemption[Redemption]
        cmd_loyalty_redemption_commands_CompensateRedemption[/CompensateRedemption/]
        cmd_loyalty_redemption_commands_CompleteRedemption[/CompleteRedemption/]
        cmd_loyalty_redemption_commands_IssueRedemptionVoucher[/IssueRedemptionVoucher/]
        cmd_loyalty_redemption_commands_RequestRedemption[/RequestRedemption/]
        cmd_loyalty_redemption_commands_ReserveRedemptionPoints[/ReserveRedemptionPoints/]
        evt_loyalty_redemption_events_PointsReserved([PointsReserved])
        evt_loyalty_redemption_events_RedemptionCompensated([RedemptionCompensated])
        evt_loyalty_redemption_events_RedemptionCompleted([RedemptionCompleted])
        evt_loyalty_redemption_events_RedemptionRequested([RedemptionRequested])
        evt_loyalty_redemption_events_VoucherIssuanceFailed([VoucherIssuanceFailed])
        evt_loyalty_redemption_events_VoucherIssued([VoucherIssued])
        hdlr_loyalty_redemption_commands_RedemptionHandler[RedemptionHandler]
    end
    cmd_loyalty_redemption_commands_CompensateRedemption --> hdlr_loyalty_redemption_commands_RedemptionHandler
    cmd_loyalty_redemption_commands_CompleteRedemption --> hdlr_loyalty_redemption_commands_RedemptionHandler
    cmd_loyalty_redemption_commands_IssueRedemptionVoucher --> hdlr_loyalty_redemption_commands_RedemptionHandler
    cmd_loyalty_redemption_commands_RequestRedemption --> hdlr_loyalty_redemption_commands_RedemptionHandler
    cmd_loyalty_redemption_commands_ReserveRedemptionPoints --> hdlr_loyalty_redemption_commands_RedemptionHandler
    hdlr_loyalty_redemption_commands_RedemptionHandler --> agg_loyalty_redemption_redemption_Redemption
    agg_loyalty_redemption_redemption_Redemption --> evt_loyalty_redemption_events_PointsReserved
    agg_loyalty_redemption_redemption_Redemption --> evt_loyalty_redemption_events_RedemptionCompensated
    agg_loyalty_redemption_redemption_Redemption --> evt_loyalty_redemption_events_RedemptionCompleted
    agg_loyalty_redemption_redemption_Redemption --> evt_loyalty_redemption_events_RedemptionRequested
    agg_loyalty_redemption_redemption_Redemption --> evt_loyalty_redemption_events_VoucherIssuanceFailed
    agg_loyalty_redemption_redemption_Redemption --> evt_loyalty_redemption_events_VoucherIssued
```

## Event Flow: Auditable

```mermaid
flowchart TD
    subgraph loyalty_reward_reward_account_Auditable[Auditable]
        agg_loyalty_reward_reward_account_Auditable[Auditable]
    end
```

## Event Flow: RewardAccount

```mermaid
flowchart TD
    subgraph loyalty_reward_reward_account_RewardAccount[RewardAccount]
        agg_loyalty_reward_reward_account_RewardAccount[RewardAccount]
        cmd_loyalty_reward_enrollment_EnrollRewardAccount[/EnrollRewardAccount/]
        cmd_loyalty_reward_points_EarnPoints[/EarnPoints/]
        cmd_loyalty_reward_points_RedeemPoints[/RedeemPoints/]
        cmd_loyalty_reward_points_RefundPoints[/RefundPoints/]
        evt_loyalty_reward_events_MembershipCardIssued([MembershipCardIssued])
        evt_loyalty_reward_events_MembershipCardIssuedV2([MembershipCardIssuedV2])
        evt_loyalty_reward_events_PointsEarned([PointsEarned])
        evt_loyalty_reward_events_PointsRedeemed([PointsRedeemed])
        evt_loyalty_reward_events_PointsRefunded([PointsRefunded])
        evt_loyalty_reward_events_RewardAccountClosed([RewardAccountClosed])
        evt_loyalty_reward_events_RewardAccountEnrolled([RewardAccountEnrolled])
        evt_loyalty_reward_events_TierUpgraded([TierUpgraded])
        hdlr_loyalty_reward_enrollment_EnrollRewardAccountHandler[EnrollRewardAccountHandler]
        hdlr_loyalty_reward_points_PointsHandler[PointsHandler]
    end
    cmd_loyalty_reward_enrollment_EnrollRewardAccount --> hdlr_loyalty_reward_enrollment_EnrollRewardAccountHandler
    hdlr_loyalty_reward_enrollment_EnrollRewardAccountHandler --> agg_loyalty_reward_reward_account_RewardAccount
    cmd_loyalty_reward_points_EarnPoints --> hdlr_loyalty_reward_points_PointsHandler
    cmd_loyalty_reward_points_RedeemPoints --> hdlr_loyalty_reward_points_PointsHandler
    cmd_loyalty_reward_points_RefundPoints --> hdlr_loyalty_reward_points_PointsHandler
    hdlr_loyalty_reward_points_PointsHandler --> agg_loyalty_reward_reward_account_RewardAccount
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_MembershipCardIssued
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_MembershipCardIssuedV2
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_PointsEarned
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_PointsRedeemed
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_PointsRefunded
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_RewardAccountClosed
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_RewardAccountEnrolled
    agg_loyalty_reward_reward_account_RewardAccount --> evt_loyalty_reward_events_TierUpgraded
```

## Downstream Consumers

```mermaid
flowchart LR
    evt_loyalty_campaign_events_CampaignActivated([CampaignActivated])
    evt_loyalty_campaign_events_CampaignExpired([CampaignExpired])
    evt_loyalty_campaign_events_CampaignLaunched([CampaignLaunched])
    evt_loyalty_campaign_events_CampaignPaused([CampaignPaused])
    evt_loyalty_dlq_poison_PoisonDetonated([PoisonDetonated])
    evt_loyalty_redemption_events_PointsReserved([PointsReserved])
    evt_loyalty_redemption_events_RedemptionCompensated([RedemptionCompensated])
    evt_loyalty_redemption_events_RedemptionCompleted([RedemptionCompleted])
    evt_loyalty_redemption_events_RedemptionRequested([RedemptionRequested])
    evt_loyalty_redemption_events_VoucherIssuanceFailed([VoucherIssuanceFailed])
    evt_loyalty_redemption_events_VoucherIssued([VoucherIssued])
    evt_loyalty_reward_events_PointsEarned([PointsEarned])
    evt_loyalty_reward_events_PointsRedeemed([PointsRedeemed])
    evt_loyalty_reward_events_PointsRefunded([PointsRefunded])
    evt_loyalty_reward_events_RewardAccountClosed([RewardAccountClosed])
    evt_loyalty_reward_events_RewardAccountEnrolled([RewardAccountEnrolled])
    evt_loyalty_reward_events_TierUpgraded([TierUpgraded])
    subgraph event_handlers["Event Handlers"]
        eh_loyalty_dlq_poison_PoisonEventHandler[PoisonEventHandler]
        eh_loyalty_dlq_poison_PoisonEventStoreHandler[PoisonEventStoreHandler]
    end
    subgraph process_managers["Process Managers"]
        pm_loyalty_redemption_saga_RedemptionSaga["RedemptionSaga (start, end)"]
    end
    subgraph projectors["Projectors"]
        proj_loyalty_projections_campaign_catalog_CampaignCatalogProjector[CampaignCatalogProjector → CampaignCatalog]
        proj_loyalty_projections_points_leaderboard_PointsLeaderboardProjector[PointsLeaderboardProjector → PointsLeaderboard]
        proj_loyalty_projections_redemption_view_RedemptionViewProjector[RedemptionViewProjector → RedemptionView]
        proj_loyalty_projections_reward_account_view_RewardAccountViewProjector[RewardAccountViewProjector → RewardAccountView]
    end
    evt_loyalty_dlq_poison_PoisonDetonated --> eh_loyalty_dlq_poison_PoisonEventHandler
    evt_loyalty_dlq_poison_PoisonDetonated --> eh_loyalty_dlq_poison_PoisonEventStoreHandler
    evt_loyalty_redemption_events_PointsReserved --> pm_loyalty_redemption_saga_RedemptionSaga
    evt_loyalty_redemption_events_RedemptionRequested -->|start| pm_loyalty_redemption_saga_RedemptionSaga
    evt_loyalty_redemption_events_VoucherIssuanceFailed -->|end| pm_loyalty_redemption_saga_RedemptionSaga
    evt_loyalty_redemption_events_VoucherIssued --> pm_loyalty_redemption_saga_RedemptionSaga
    evt_loyalty_campaign_events_CampaignActivated --> proj_loyalty_projections_campaign_catalog_CampaignCatalogProjector
    evt_loyalty_campaign_events_CampaignExpired --> proj_loyalty_projections_campaign_catalog_CampaignCatalogProjector
    evt_loyalty_campaign_events_CampaignLaunched --> proj_loyalty_projections_campaign_catalog_CampaignCatalogProjector
    evt_loyalty_campaign_events_CampaignPaused --> proj_loyalty_projections_campaign_catalog_CampaignCatalogProjector
    evt_loyalty_reward_events_PointsEarned --> proj_loyalty_projections_points_leaderboard_PointsLeaderboardProjector
    evt_loyalty_reward_events_PointsRedeemed --> proj_loyalty_projections_points_leaderboard_PointsLeaderboardProjector
    evt_loyalty_reward_events_PointsRefunded --> proj_loyalty_projections_points_leaderboard_PointsLeaderboardProjector
    evt_loyalty_reward_events_RewardAccountEnrolled --> proj_loyalty_projections_points_leaderboard_PointsLeaderboardProjector
    evt_loyalty_redemption_events_PointsReserved --> proj_loyalty_projections_redemption_view_RedemptionViewProjector
    evt_loyalty_redemption_events_RedemptionCompensated --> proj_loyalty_projections_redemption_view_RedemptionViewProjector
    evt_loyalty_redemption_events_RedemptionCompleted --> proj_loyalty_projections_redemption_view_RedemptionViewProjector
    evt_loyalty_redemption_events_RedemptionRequested --> proj_loyalty_projections_redemption_view_RedemptionViewProjector
    evt_loyalty_redemption_events_VoucherIssuanceFailed --> proj_loyalty_projections_redemption_view_RedemptionViewProjector
    evt_loyalty_redemption_events_VoucherIssued --> proj_loyalty_projections_redemption_view_RedemptionViewProjector
    evt_loyalty_reward_events_PointsEarned --> proj_loyalty_projections_reward_account_view_RewardAccountViewProjector
    evt_loyalty_reward_events_PointsRedeemed --> proj_loyalty_projections_reward_account_view_RewardAccountViewProjector
    evt_loyalty_reward_events_PointsRefunded --> proj_loyalty_projections_reward_account_view_RewardAccountViewProjector
    evt_loyalty_reward_events_RewardAccountClosed --> proj_loyalty_projections_reward_account_view_RewardAccountViewProjector
    evt_loyalty_reward_events_RewardAccountEnrolled --> proj_loyalty_projections_reward_account_view_RewardAccountViewProjector
    evt_loyalty_reward_events_TierUpgraded --> proj_loyalty_projections_reward_account_view_RewardAccountViewProjector
```
