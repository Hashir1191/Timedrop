# Phase 51 — merchant pickup management

## Scope

This phase introduces a persisted pickup-request lifecycle for merchant shipments, distinct from customer delivery-slot booking.

## Workflow

1. An approved merchant requests collection for one of its own registered shipments.
2. The pickup date and time window are recorded; the pickup address is taken from the approved merchant application.
3. Operations reviews the pickup queue and assigns an active, available delivery partner.
4. The assigned partner accepts or declines the assignment.
5. After accepting, the partner confirms physical collection. TimeDrop records a parcel custody event and advances the parcel to `picked_up`.

## API

- `GET/POST /api/v1/merchant/pickups` — merchant-owned pickup requests.
- `GET /api/v1/operations/pickups` — operations pickup queue.
- `POST /api/v1/operations/pickups/{id}/assign` — assign an available partner.
- `GET /api/v1/partner/pickups` — pickups assigned to the authenticated partner.
- `POST /api/v1/partner/pickups/{id}/response` — accept, decline, or confirm collection.

## Controls

- Merchants can only request pickups for shipments they own.
- A shipment cannot have more than one active pickup request.
- Partner actions are scoped to the partner currently assigned to that pickup.
- Only valid lifecycle transitions are accepted.
- Operations and partner actions are written to the operations audit log.
- Physical collection writes an append-only parcel custody event.
- Declined/cancelled requests may be resubmitted without deleting their existing row.

## Local validation

Run the full backend test suite and frontend production build through CI before merging. Apply the new Alembic migration to a disposable local database before using the feature against an existing pilot database.

This phase does not provide GPS tracking, automated partner dispatch, SMS notifications, or proof-of-collection photos. Those remain separate follow-up work.
