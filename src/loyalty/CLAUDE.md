# Loyalty Domain

Reward accounts and points (CQRS) plus event-sourced promotional campaigns. Loyalty is also
ShopStream's **capability-showcase** context — it deliberately exercises Protean building
blocks the other domains don't (domain services, application services, custom repositories,
cache-backed projections, abstract aggregate inheritance, fact events, snapshots, multi-step
upcasters). See root `PROTEAN_COVERAGE.md` for the full matrix, and `docs/loyalty/` for the
domain narrative + scenarios.

## Domain Composition Root

`domain.py` — `loyalty = Domain(name="loyalty")`. Registers `enrich_command` / `enrich_event`
via `register_command_enricher` / `register_event_enricher`. All elements register via
`@loyalty.<element_type>` decorators.

## Configuration

`domain.toml` — PostgreSQL database (`[databases.default]`), a **second SQLite provider**
(`[databases.reporting]`) backing the `CampaignCatalog` read model, Redis broker (DB 8), Message
DB event store, a Redis **cache** (`[caches.loyalty]`, DB 9) for the leaderboard projection,
`snapshot_threshold = 5`, health port 8180 (8181-8189 kept for extra workers, via `port_auto_increment`). Environment overlays for test (`loyalty_test` DB + a
separate SQLite file; `[test.caches.loyalty]` uses the in-memory cache so tests need no Redis
cache), production (async + telemetry), and memory (in-memory/inline adapters — the reporting
provider also runs in-memory there).

The **`reporting` provider is the second persistence provider** — SQLite is embedded (no server),
so it runs in every environment without extra infrastructure. Under Postgres, loyalty therefore
runs two real database engines at once (Postgres + SQLite); `repository_for(CampaignCatalog)`
resolves to the reporting provider transparently. See root `PROTEAN_COVERAGE.md` and
`tests/loyalty/integration/test_second_provider.py`.

## Aggregate: RewardAccount (CQRS)

**File:** `reward/reward_account.py`

Inherits the abstract base aggregate `Auditable` (`@loyalty.aggregate(abstract=True)`:
`created_at` (`auto_now_add`), `updated_at` (`auto_now`), `created_by`, `updated_by`). The
framework stamps the timestamps from the domain clock on save. The `stamp_actor` aggregate
enricher sets the two actor fields from `g.actor_id` (bound by the API from `X-Actor-Id`),
or `"system"` when no actor is bound. `created_by` is set only on the insert, like
`created_at`, so an account row stored before these fields existed keeps both empty.

Root fields: `customer_id`, `status` (`AccountStatus`), `tier` (non-Enum `choices`:
bronze/silver/gold/platinum), `points_balance` (default 0), `lifetime_points` (default 0),
`membership_since` (`Date`), `member_code` (required; `RegexValidator` + custom
`NoTripleRepeatValidator`), `referral_code` (optional; `RegexValidator`), `card`
(`HasOne` MembershipCard), `entries` (`HasMany` PointsLedgerEntry).

### Enums
- `AccountStatus`: Active, Frozen, Closed

### Entities (part_of="RewardAccount")
- `MembershipCard` — `card_number`, `issued_on` (Date), `status` (`HasOne` child)
- `PointsLedgerEntry` — `reward_account` (explicit `Reference`), `entry_type` (choices:
  earn/redeem/transfer_in/transfer_out/adjust), `amount`, `balance_after`, `reason`,
  `occurred_at` (`HasMany` child)

### Invariants
- `balance_never_negative` (`@invariant.post`) — rejects over-redemption / over-transfer
- `closed_accounts_are_immutable` (`@invariant.pre`) — a Closed account cannot be mutated
  (the pre-check sees pre-mutation state, so `close()` itself is allowed)

### Aggregate Methods
| Method | Behavior |
|--------|----------|
| `RewardAccount.enroll(customer_id, member_code?, referral_code?)` | Factory; generates a valid `member_code` if absent; raises `RewardAccountEnrolled` |
| `issue_card(card_number)` | Attaches the 1:1 `MembershipCard` (at most one); raises `MembershipCardIssuedV2` (`issued_on` as a date) |
| `earn_points(amount, reason?)` | Increments balance + lifetime; appends ledger entry; raises `PointsEarned`; may promote tier (raises `TierUpgraded`) |
| `redeem_points(amount, reason?)` | Decrements balance (not lifetime); appends ledger entry; raises `PointsRedeemed` |
| `refund_points(amount, reason?)` | Increments balance (not lifetime, so the tier never changes); appends an `adjust` ledger entry; raises `PointsRefunded` |
| `close()` | Sets status Closed (terminal); raises `RewardAccountClosed` |

**Tier progression:** earning points can promote the account when **lifetime** points cross a
threshold (`TIER_THRESHOLDS`: silver 1 000, gold 5 000, platinum 20 000; `tier_for_lifetime_points`).
A promotion raises `TierUpgraded`; tiers never downgrade (redeeming spends balance, not lifetime).

### Helpers
- `generate_member_code(length=8)` — module-level; produces a validator-passing code.
- `NoTripleRepeatValidator` — custom callable field validator (composed with `RegexValidator`).

## Aggregate: PromoCampaign (Event-Sourced)

**File:** `campaign/campaign.py` — `@loyalty.aggregate(is_event_sourced=True, fact_events=True)`

Root fields: `campaign_code`, `name`, `discount_type` (choices:
percentage/fixed/points_multiplier), `discount_value`, `status` (draft/active/paused/expired),
`starts_on` (Date), `ends_on` (Date), `launched_at`.

### Aggregate Methods
| Method | Behavior |
|--------|----------|
| `PromoCampaign.launch(...)` | Factory via `_create_new()`; raises `CampaignLaunched` (v3) |
| `activate()` | draft/paused &rarr; active; raises `CampaignActivated` |
| `pause(reason?)` | active &rarr; paused; raises `CampaignPaused` |
| `expire()` | any &rarr; expired (terminal); raises `CampaignExpired` |

All state changes are applied via `@apply` handlers for event-sourcing replay. With
`fact_events=True`, a complete-state `PromoCampaignFactEvent` is auto-emitted on the
`loyalty::promo_campaign-fact-<id>` stream after each persist. `snapshot_threshold=5` allows
snapshot-based reconstruction; `domain.create_snapshot(PromoCampaign, id)` /
`create_snapshots(PromoCampaign)` create them.

A snapshot that no longer builds (for example a field renamed, removed, newly required or narrowed) is discarded with a
`snapshot_discarded` warning on the `protean.snapshot` logger, and the campaign loads by full
replay (`verification/metamorphic/test_stale_snapshot_falls_back_to_replay.py`). A snapshot that
still builds is used as it is. A field added with a default must not get its value from an
`@apply` handler, or old snapshots load the default. Rebuild snapshots
(`protean snapshot create`) after such a change.

The lifecycle is driven through CQRS commands (`campaign/management.py`), projected into the
`CampaignCatalog` read model (see Projections), and exposed via the campaign API (see API).

## Aggregate: Redemption + RedemptionSaga (Process Manager)

**Files:** `redemption/redemption.py` (aggregate), `redemption/events.py`, `redemption/commands.py`,
`redemption/voucher.py` (failable voucher port), `redemption/saga.py` (process manager).

`Redemption` is a small state aggregate for one points-for-voucher redemption
(`requested → points_reserved → voucher_issued → completed`, with a `compensated` branch). Each
transition raises an event carrying `redemption_id`. The aggregate only records *what happened*;
the **`RedemptionSaga`** owns the decisions.

`RedemptionSaga` (`@loyalty.process_manager(stream_categories=["loyalty::redemption"])`) is
ShopStream's **second** process manager and the one that exercises the saga features the ordering
`OrderCheckoutSaga` does not:

- **dict `correlate`** — `correlate={"redemption_id": "redemption_id"}` (maps a PM field to the
  event field), vs the ordering saga's bare-string form;
- a **compensation** path — on `VoucherIssuanceFailed` it refunds the reserved points (a
  compensating `RefundPoints` command, which adds no lifetime points and ignores promo
  multipliers) and marks the redemption compensated;
- explicit **`end=True`** on the terminal compensation handler (the success branch ends via
  **`mark_as_complete()`** instead, so both finalisation styles appear).

Flow: `RedemptionRequested` (start) → reserve points (`RedeemPoints` on the RewardAccount) +
advance to `points_reserved` → issue voucher → `VoucherIssued` ⇒ complete (`mark_as_complete()`),
or `VoucherIssuanceFailed` ⇒ **compensate** (refund, `end=True`). The start handler checks
`RewardAccount.redemption_blocker(points)` before it dispatches `RedeemPoints`. When the account
cannot cover the points, the saga records `rejected` and ends without dispatching anything. A
failed nested `RedeemPoints` would roll back the saga's own transaction, so it cannot catch the error
afterwards. Its full forward + compensation
logic is unit-tested with `given()` in `tests/loyalty/domain/test_redemption_saga.py`.

**Sync cascade ([proteanhq/protean#1048](https://github.com/proteanhq/protean/issues/1048), fixed):**
multi-step PMs used to stop after the reserve step under `event_processing="sync"`, because a later
handler re-entered before the start transition persisted. Protean now drains sync events
breadth-first, so the saga completes, and the synchronous end-to-end completion tests pass as guards.
`RedemptionView._set` still skips a transition event whose create row is missing. That skip was the
#1048 workaround; it stays as a guard against out-of-order delivery.

## Events

**RewardAccount events** (`reward/events.py`): `RewardAccountEnrolled`, `PointsEarned`,
`PointsRedeemed`, `PointsRefunded`, `TierUpgraded`, `MembershipCardIssuedV2`,
`MembershipCardIssued` (deprecated), `RewardAccountClosed`.

`PointsEarned` and `PointsRedeemed` carry the count in `points`, declared with
`renamed_from="amount"`, so stored payloads written under the old name still load. The
`EarnPoints`/`RedeemPoints` commands and the ledger entry keep `amount`.
`MembershipCardIssued` (with `issued_on` as a string) is deprecated and superseded by
`MembershipCardIssuedV2`. Nothing raises it any more. It stays registered until it is removed,
so raising it emits a `ProteanDeprecationWarning` and `protean check` reports `DEPRECATED_ELEMENT`.

`RewardAccountEnrolled`, `PointsEarned`, `PointsRedeemed`, and `TierUpgraded` are
**`published=True`** — dual-written to the external bus so other contexts react (loyalty is an
event **producer**, not just a consumer). They carry `customer_id` so consumers can address the
customer without a loyalty lookup. Notifications' `LoyaltyEventsSubscriber` turns `TierUpgraded`
and `PointsRedeemed` into customer notifications.

**PromoCampaign events** (`campaign/events.py`): `CampaignLaunched` (`__version__ = 3`),
`CampaignActivated`, `CampaignPaused`, `CampaignExpired` (+ auto `PromoCampaignFactEvent`).
`CampaignPaused` is `lenient=True`: a stored payload with an unknown field loads, and the dropped
names go to `metadata.extensions["_dropped_fields"]`. Every other loyalty event stays strict.

### Upcasters
**File:** `campaign/upcasters.py` — the only **multi-step** upcaster chain in ShopStream:
- `UpcastCampaignLaunchedV1ToV2` — renames `discount_pct` &rarr; `discount_value`, adds `discount_type`
- `UpcastCampaignLaunchedV2ToV3` — adds optional `starts_on` / `ends_on`

V1->V2 names its event as a string (`event_type="CampaignLaunched"`); V2->V3 passes the class.
Both forms are supported, and a v1 replay runs both.

## Commands & Handlers

| File | Commands | Handler |
|------|---------|---------|
| `reward/enrollment.py` | `EnrollRewardAccount` | `EnrollRewardAccountHandler` |
| `reward/points.py` | `EarnPoints`, `RedeemPoints`, `RefundPoints` | `PointsHandler` |
| `campaign/management.py` | `LaunchCampaign`, `ActivateCampaign`, `PauseCampaign`, `ExpireCampaign` | `PromoCampaignHandler` |

Points transfer is **not** a CQRS command — see the domain/application services below.

### Active-campaign points multiplier (cross-aggregate read)

`PointsHandler.earn` consults the **CampaignCatalog** read model (via
`campaign/multiplier.py → active_points_multiplier()`) before crediting points: an active
`points_multiplier` PromoCampaign boosts the amount earned (the most generous active one wins;
no active campaign ⇒ multiplier 1). This is the one place the RewardAccount write path performs
a cross-aggregate read, and it reads the **read model** rather than reaching into PromoCampaign's
event stream.

## Domain Service & Application Service

- **`reward/transfer.py`** — `TransferPoints`, a callable domain service
  (`part_of=[RewardAccount, RewardAccount]`) with `@invariant.pre` (both active) and
  `@invariant.post` (points conserved). Moves points between two accounts.
- **`reward/services.py`** — `LoyaltyService`, an `@loyalty.application_service`. Its
  `transfer_points` use case (`@use_case`) loads both accounts, runs `TransferPoints`, persists
  both in one UoW, and returns synchronously. Invoked directly (not via `domain.process()`).

## Custom Repository

**File:** `reward/repository.py` — `RewardAccountRepository` (`@loyalty.repository`). Adds
domain queries via `self._dao`: `top_savers` (order_by + limit), `never_redeemed`
(`F("lifetime_points")` comparison), `eligible_for_promo` (`Q` OR + `in`/`gte` lookups).
`repository_for(RewardAccount)` returns this repo, with the default `add`/`get` inherited.

## Cross-Domain Integration

### Inbound: Identity → Loyalty
**File:** `reward/identity_subscriber.py` — `@loyalty.subscriber(broker="global",
stream="identity::customer")`. On `CustomerRegistered`, auto-enrols a reward account by
dispatching `EnrollRewardAccount` (subscriber **pattern A** — translate event to command).
Idempotent (skips if the customer already has an account), so at-least-once delivery is safe.
This is how every customer gets a reward account through the normal event flow — no enrolment
endpoint required.

### Inbound: Ordering → Loyalty
**File:** `reward/ordering_subscriber.py` — `@loyalty.subscriber(broker="global",
stream="ordering::order")`. On `OrderDelivered`, awards a delivery bonus by loading the
customer's `RewardAccount` and calling `earn_points` **directly** (subscriber **pattern B** —
direct aggregate mutation). ACL: raw dict payload, type filtering, no shared event classes.

### Inbound: Reviews → Loyalty
**File:** `reward/reviews_subscriber.py` — `@loyalty.subscriber(broker="global",
stream="reviews::review")`. On `ReviewApproved`, awards a review bonus (`REVIEW_BONUS_POINTS`)
by loading the customer's `RewardAccount` and calling `earn_points` (subscriber **pattern B**).

### Inbound: Payments → Loyalty
**File:** `reward/payments_subscriber.py` — `@loyalty.subscriber(broker="global",
stream="payments::payment")`. On `RefundCompleted`, claws back points (1 per unit refunded) via
`RewardAccount.claw_back_points`, which is **clamped to the balance** (a refund never drives the
account negative) and records an `adjust` ledger entry (subscriber **pattern B**). Payments'
`RefundCompleted` now carries `customer_id`, so the reward account resolves without an extra lookup.

### Outbound: Loyalty → Notifications (producer)
Loyalty's `published=True` events (`TierUpgraded`, `PointsRedeemed`, …) flow to the external
bus; Notifications' `LoyaltyEventsSubscriber` (`notifications/notification/loyalty_subscriber.py`)
turns them into `TierUpgraded` / `PointsRedeemed` customer notifications. Loyalty is thus both a
**consumer** (Identity / Ordering / Reviews / Payments) and a **producer** of cross-domain events.

## Projections

**Directory:** `projections/`

| File | Projection | Storage | Projector |
|------|-----------|---------|-----------|
| `reward_account_view.py` | `RewardAccountView` | Database | `RewardAccountViewProjector` ([RewardAccount]) |
| `points_leaderboard.py` | `PointsLeaderboard` | **Cache** (`cache="loyalty"`) | `PointsLeaderboardProjector` ([RewardAccount]) |
| `campaign_catalog.py` | `CampaignCatalog` | Database (**`reporting` provider — SQLite**) | `CampaignCatalogProjector` ([PromoCampaign]) |
| `redemption_view.py` | `RedemptionView` | Database | `RedemptionViewProjector` ([Redemption]) |

`CampaignCatalog` projects the event-sourced PromoCampaign's delta events into a flat,
queryable catalog — the read side the points-earning multiplier consults and the campaign API
lists from. `RedemptionView` tracks each redemption's saga progress for the redemption API.

`PointsLeaderboard` is the only cache-backed projection in ShopStream. Write via
`current_domain.cache_for(PointsLeaderboard).add(...)`; read via
`current_domain.view_for(PointsLeaderboard).get(...)`. `repository_for` does **not** serve
cache projections.

`reward_account_view_model.py` holds a **custom `@database_model`** (`RewardAccountViewPostgresModel`)
for `RewardAccountView` — a hand-written SQLAlchemy model that overrides the auto-generated columns
(`Text` + an indexed `customer_id`). It is registered `database="postgresql"`, so Protean uses it
only under the Postgres provider and falls back to the auto-generated model under the in-memory
provider (keeping both CI jobs green). This is ShopStream's only custom database model; see
`tests/loyalty/integration/test_custom_database_model.py`.

## Queries (read side)

**Files:** `projections/reward_account_view_queries.py`, `projections/points_leaderboard_queries.py`,
`projections/campaign_catalog_queries.py`, `projections/redemption_view_queries.py`.
`@loyalty.query` DTOs + `@loyalty.query_handler` with `@read` methods (no UnitOfWork) back the read
endpoints: `GetRewardAccount` (DB `RewardAccountView` via `view_for`), `GetLeaderboardStanding`
(cache `PointsLeaderboard` via `view_for`), `GetCampaign` / `ListCampaigns` (DB `CampaignCatalog`;
`ListCampaigns` demonstrates a filtered, ordered projection query), and `GetRedemption` (DB
`RedemptionView`). Invoked with `current_domain.dispatch(query)`.

## API

**Package:** `api/` — `APIRouter(prefix="/loyalty", tags=["loyalty"])`, wired into `src/app.py`
(middleware maps `/loyalty` → loyalty). Writes go through commands / the application service;
reads through query handlers.

| Method | Path | Maps to |
|--------|------|---------|
| POST | `/loyalty/accounts` | `EnrollRewardAccount` |
| POST | `/loyalty/accounts/{id}/earn` | `EarnPoints` |
| POST | `/loyalty/accounts/{id}/earn-async` | `EarnPoints` (`asynchronous=True`, returns 202; the only async-command path) |
| POST | `/loyalty/accounts/{id}/redeem` | `RedeemPoints` |
| POST | `/loyalty/transfers` | `LoyaltyService.transfer_points` (application service, direct) |
| GET | `/loyalty/accounts/{id}` | `GetRewardAccount` → RewardAccountView (DB) |
| GET | `/loyalty/accounts/{id}/points` | `GetLeaderboardStanding` → PointsLeaderboard (cache) |
| POST | `/loyalty/campaigns` | `LaunchCampaign` |
| POST | `/loyalty/campaigns/{id}/activate` | `ActivateCampaign` |
| POST | `/loyalty/campaigns/{id}/pause` | `PauseCampaign` |
| POST | `/loyalty/campaigns/{id}/expire` | `ExpireCampaign` |
| GET | `/loyalty/campaigns` | `ListCampaigns` → CampaignCatalog (DB; `?status=`) |
| GET | `/loyalty/campaigns/{id}` | `GetCampaign` → CampaignCatalog (DB) |
| POST | `/loyalty/redemptions` | `RequestRedemption` (starts the `RedemptionSaga`) |
| GET | `/loyalty/redemptions/{id}` | `GetRedemption` → RedemptionView (DB) |

`LaunchCampaign` accepts `starts_on`/`ends_on` (`Date`) and the multiplier honours the active
window — `Date` fields flow through a command end-to-end
([proteanhq/protean#1046](https://github.com/proteanhq/protean/issues/1046), fixed on main).

## Dead Letter Queue (DLQ) demo

**Files:** `dlq/poison.py` (the intentional-failure fixtures). `PoisonPill` is a tiny aggregate
on its own `loyalty::poison_pill` stream. Its broker-stream handler `PoisonEventHandler` **always
raises**. Under asynchronous event processing the engine delivers `PoisonDetonated`, the handler
fails, and after the retries are exhausted the engine routes the message to `loyalty::poison_pill:dlq`.

`tests/loyalty/integration/test_dlq.py` is ShopStream's **only engine-driven test** (`@pytest.mark.engine`):
it flips loyalty to async + fast-fail retries, processes `EmitPoison`, runs the engine through `protean.testing.drain`,
then asserts the message is in the DLQ via `broker.dlq_depth` / `dlq_list` and **replays** it with
`broker.dlq_replay`. It skips under the in-memory broker, because the InlineBroker's `dlq_*` API
reads only the broker's native DLQ, not the `{stream}:dlq` stream the subscription writes (a
Protean bug, pinned in `verification/regression/`). It also **runs locally only**: driving a full
engine inside pytest is unreliable in CI — even isolated with every broker reachable, the engine's
poll loops drop their Redis connections mid-run (filed upstream as **proteanhq/protean#1055**), so
CI deselects it with `-m "not engine"`. #1055 is fixed in the Protean pin; CI still deselects it until
an engine CI job is re-added. Locally it runs under `make test` / `make test-loyalty`.
The command-handler half (`EmitPoison` → fail) is covered synchronously by
`tests/loyalty/application/test_poison_command.py`. `PoisonEventHandler` and
`PoisonEventStoreHandler` (below) are the only intentional failures in ShopStream. Both run in
every `make engine-loyalty`, and only a `PoisonDetonated` event makes them fail.

`tests/loyalty/integration/test_dlq_ownership.py` checks the routing without the engine, on the
InlineBroker and on Redis. It drives a `StreamSubscription` for `PoisonEventHandler` through
`get_next_batch_of_messages` and `process_batch`. Since Protean's ADR-0042 the subscription alone
retries and dead-letters: an exhausted message lands once on `loyalty::poison_pill:dlq`, never in
the InlineBroker's native DLQ, and leaves no `retry_counts` entry. While the DLQ publish fails, the
broker holds the message and redelivers it; once the DLQ is back, it lands there once.
`tests/payments/integration/test_dlq_ownership.py` checks the same for a `BrokerSubscription`
(`OrderReturnedSubscriber` on `ordering::order`).

### Event-store DLQ

`PoisonEventStoreHandler` handles the same `PoisonDetonated` with
`subscription_type=SubscriptionType.EVENT_STORE`. The string `"event_store"` makes `protean ir`
fail, a Protean bug pinned in `verification/regression/test_ir.py`. The engine runs an
`EventStoreSubscription` for the handler on `loyalty::poison_pill`, the only event-store
subscription in ShopStream. The handler fails until its class attribute `heal` is set, and
records each call's note in `seen`. When the recovery pass runs out of retries, the subscription
records the global position as `Exhausted` in its `failed-*` stream in the event store. The
operator commands read that stream: `protean eventstore dlq list`, `inspect <pos>`,
`replay <pos>` (re-runs the handler; a repeat failure reopens the position for the next restart)
and `purge <pos>` (appends `Purged`). `tests/loyalty/integration/test_eventstore_dlq.py` drives
the subscription without the engine, under both the memory stores and Message DB, and runs each
command through Typer's `CliRunner`. `protean subscriptions status` reports `dlq_depth` 0 for
this subscription even with a position exhausted
([proteanhq/protean#1921](https://github.com/proteanhq/protean/issues/1921), pinned as a strict
xfail in `verification/regression/`). The event-store subscription is single-writer. Run exactly
one loyalty engine process: Protean refuses `--workers` above 1 for it, but nothing stops a
second `make engine-loyalty` or a compose `engine-loyalty` with more than one replica.

## Tests

`tests/loyalty/{domain,application,integration,bdd,property}/`:
- **domain** — aggregate behaviour (RewardAccount, PromoCampaign, TransferPoints, Redemption,
  upcasters) and the `RedemptionSaga` via `given()` (both the complete and compensation branches);
- **application** — command/projection flows, campaign handlers + CampaignCatalog + points
  multiplier, the application service, custom repository, pattern-B subscribers, ES persistence +
  fact events + snapshots, and **optimistic-concurrency** tests (`test_concurrency.py`: a stale
  writer is rejected with `ExpectedVersionError`, no lost updates);
- **integration** — API tests (TestClient over account / campaign / redemption endpoints), the
  async-command path (`test_async_command.py`), the engine-driven **DLQ** test
  (`test_dlq.py`, Redis-only, skips on memory), the DLQ ownership tests
  (`test_dlq_ownership.py`, both brokers, no engine), and the event-store DLQ commands
  (`test_eventstore_dlq.py`, both stores, no engine);
- **bdd** — `pytest-bdd` scenarios (rewards lifecycle, points transfer, campaign lifecycle,
  redemption) in `features/*.feature`;
- **property** — Hypothesis tests (`test_points_conservation.py`): points conservation,
  balance non-negativity, lifetime monotonicity, tier-as-a-function-of-lifetime, transfer
  conservation.

Run with `make test-loyalty` (all layers), `make test-loyalty-domain` / `-application`, in memory
via `make test-memory*`, or against Postgres via `make test`.

**End-to-end:** `make verify-loyalty` (`scripts/verify-loyalty.sh`) drives the full pipeline
(commands → outbox → Redis Streams → projectors + cache, the transfer service, the active-campaign
multiplier, and the RedemptionSaga to completion) over HTTP against a running stack — requires
`make api` + `make engine-loyalty`.
