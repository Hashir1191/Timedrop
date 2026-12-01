from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import record_operations_audit
from app.database import get_db
from app.models import (
    DeliveryPartner, MerchantApplication, MerchantPickupEvent,
    MerchantPickupRequest, Parcel, ParcelCustodyEvent, User,
)
from app.security import get_current_user, require_admin, require_delivery_partner

router = APIRouter(prefix="/api/v1/pickups", tags=["Merchant pickups"])
ACTIVE_STATUSES = ("requested", "assigned", "accepted")


class PickupRequestCreate(BaseModel):
    parcel_id: int = Field(gt=0)
    pickup_date: date
    window_start: time
    window_end: time
    merchant_note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_window(self):
        if self.window_end <= self.window_start:
            raise ValueError("Pickup window end must be later than its start.")
        if self.pickup_date < date.today():
            raise ValueError("Pickup date cannot be in the past.")
        if self.merchant_note is not None:
            self.merchant_note = self.merchant_note.strip() or None
        return self


class PickupAssign(BaseModel):
    partner_id: int = Field(gt=0)


class PickupDecision(BaseModel):
    decision: str = Field(pattern="^(accept|decline)$")
    note: str | None = Field(default=None, max_length=500)


def _payload(db: Session, item: MerchantPickupRequest) -> dict:
    parcel = db.get(Parcel, item.parcel_id)
    merchant = db.get(User, item.merchant_id)
    partner = db.get(DeliveryPartner, item.partner_id) if item.partner_id else None
    partner_user = db.get(User, partner.user_id) if partner else None
    return {
        "id": item.id, "parcel_id": item.parcel_id, "tracking_number": parcel.tracking_number,
        "recipient_name": parcel.recipient_name, "merchant_id": item.merchant_id,
        "merchant_name": merchant.full_name, "partner_id": item.partner_id,
        "partner_name": partner_user.full_name if partner_user else None,
        "pickup_date": item.pickup_date, "window_start": item.window_start,
        "window_end": item.window_end, "pickup_address": item.pickup_address,
        "pickup_city": item.pickup_city, "pickup_state": item.pickup_state,
        "pickup_pincode": item.pickup_pincode, "status": item.status,
        "merchant_note": item.merchant_note, "partner_note": item.partner_note,
        "requested_at": item.requested_at, "assigned_at": item.assigned_at,
        "collected_at": item.collected_at,
    }


def _event(db: Session, item: MerchantPickupRequest, actor: User, event_type: str,
           old_status: str | None, note: str | None = None) -> None:
    db.add(MerchantPickupEvent(
        pickup_request_id=item.id, actor_id=actor.id, event_type=event_type,
        from_status=old_status, to_status=item.status, note=note,
    ))


@router.post("", status_code=status.HTTP_201_CREATED)
def request_pickup(data: PickupRequestCreate, db: Session = Depends(get_db),
                   merchant: User = Depends(get_current_user)):
    if merchant.role != "merchant":
        raise HTTPException(status_code=403, detail="Approved merchant access is required.")
    application = db.scalar(select(MerchantApplication).where(
        MerchantApplication.user_id == merchant.id, MerchantApplication.status == "approved"
    ))
    if application is None:
        raise HTTPException(status_code=403, detail="An approved merchant profile is required.")
    parcel = db.get(Parcel, data.parcel_id)
    if parcel is None or parcel.owner_id != merchant.id:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    existing = db.scalar(select(MerchantPickupRequest).where(
        MerchantPickupRequest.parcel_id == parcel.id,
        MerchantPickupRequest.status.in_(ACTIVE_STATUSES),
    ))
    if existing:
        raise HTTPException(status_code=409, detail="This shipment already has an active pickup request.")
    item = MerchantPickupRequest(
        parcel_id=parcel.id, merchant_id=merchant.id, pickup_date=data.pickup_date,
        window_start=data.window_start, window_end=data.window_end,
        pickup_address=application.pickup_address, pickup_city=application.pickup_city,
        pickup_state=application.pickup_state, pickup_pincode=application.pickup_pincode,
        merchant_note=data.merchant_note,
    )
    db.add(item)
    db.flush()
    _event(db, item, merchant, "requested", None, data.merchant_note)
    db.commit()
    db.refresh(item)
    return _payload(db, item)


@router.get("/merchant")
def list_merchant_pickups(db: Session = Depends(get_db), merchant: User = Depends(get_current_user)):
    if merchant.role != "merchant":
        raise HTTPException(status_code=403, detail="Merchant access is required.")
    rows = db.scalars(select(MerchantPickupRequest).where(
        MerchantPickupRequest.merchant_id == merchant.id
    ).order_by(MerchantPickupRequest.requested_at.desc()).limit(100)).all()
    return [_payload(db, item) for item in rows]


@router.get("/operations")
def list_pickup_queue(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = db.scalars(select(MerchantPickupRequest).order_by(
        MerchantPickupRequest.pickup_date, MerchantPickupRequest.window_start,
        MerchantPickupRequest.requested_at,
    ).limit(200)).all()
    return [_payload(db, item) for item in rows]


@router.get("/partner")
def list_partner_pickups(db: Session = Depends(get_db), partner_user: User = Depends(require_delivery_partner)):
    partner = db.scalar(select(DeliveryPartner).where(DeliveryPartner.user_id == partner_user.id))
    if partner is None:
        return []
    rows = db.scalars(select(MerchantPickupRequest).where(
        MerchantPickupRequest.partner_id == partner.id,
        MerchantPickupRequest.status.in_(("assigned", "accepted", "declined", "collected")),
    ).order_by(MerchantPickupRequest.pickup_date, MerchantPickupRequest.window_start).limit(100)).all()
    return [_payload(db, item) for item in rows]


@router.post("/{pickup_id}/assign")
def assign_pickup(pickup_id: int, data: PickupAssign, db: Session = Depends(get_db),
                  admin: User = Depends(require_admin)):
    item = db.get(MerchantPickupRequest, pickup_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if item.status not in ("requested", "declined"):
        raise HTTPException(status_code=409, detail="Only new or declined requests can be assigned.")
    partner = db.get(DeliveryPartner, data.partner_id)
    partner_user = db.get(User, partner.user_id) if partner else None
    if partner is None or partner_user is None or not partner_user.is_active or not partner.is_available:
        raise HTTPException(status_code=409, detail="Select an active, available delivery partner.")
    active_pickups = db.scalar(select(func.count(MerchantPickupRequest.id)).where(
        MerchantPickupRequest.partner_id == partner.id,
        MerchantPickupRequest.status.in_(("assigned", "accepted")),
    )) or 0
    if active_pickups >= partner.max_active_assignments:
        raise HTTPException(status_code=409, detail="This partner has reached their active pickup capacity.")
    old_status = item.status
    item.partner_id = partner.id
    item.status = "assigned"
    item.assigned_at = datetime.now(timezone.utc)
    _event(db, item, admin, "assigned", old_status)
    record_operations_audit(db, actor_id=admin.id, action="merchant_pickup.assigned",
        entity_type="merchant_pickup", entity_id=item.id,
        summary=f"Assigned pickup #{item.id} to partner #{partner.id}",
        changed_fields=["partner_id", "status", "assigned_at"])
    db.commit()
    db.refresh(item)
    return _payload(db, item)


@router.post("/{pickup_id}/decision")
def decide_pickup(pickup_id: int, data: PickupDecision, db: Session = Depends(get_db),
                  partner_user: User = Depends(require_delivery_partner)):
    partner = db.scalar(select(DeliveryPartner).where(DeliveryPartner.user_id == partner_user.id))
    item = db.get(MerchantPickupRequest, pickup_id)
    if item is None or partner is None or item.partner_id != partner.id:
        raise HTTPException(status_code=404, detail="Assigned pickup not found.")
    if item.status != "assigned":
        raise HTTPException(status_code=409, detail="This pickup is no longer awaiting your response.")
    old_status = item.status
    item.status = "accepted" if data.decision == "accept" else "declined"
    item.partner_note = data.note.strip() if data.note and data.note.strip() else None
    _event(db, item, partner_user, f"partner_{data.decision}", old_status, item.partner_note)
    db.commit()
    db.refresh(item)
    return _payload(db, item)


@router.post("/{pickup_id}/collect")
def confirm_pickup_collection(pickup_id: int, db: Session = Depends(get_db),
                              partner_user: User = Depends(require_delivery_partner)):
    partner = db.scalar(select(DeliveryPartner).where(DeliveryPartner.user_id == partner_user.id))
    item = db.get(MerchantPickupRequest, pickup_id)
    if item is None or partner is None or item.partner_id != partner.id:
        raise HTTPException(status_code=404, detail="Assigned pickup not found.")
    if item.status != "accepted":
        raise HTTPException(status_code=409, detail="Accept the pickup before confirming collection.")
    old_status = item.status
    item.status = "collected"
    item.collected_at = datetime.now(timezone.utc)
    parcel = db.get(Parcel, item.parcel_id)
    merchant = db.get(User, item.merchant_id)
    db.add(ParcelCustodyEvent(
        parcel_id=parcel.id, actor_id=partner_user.id, event_type="merchant_collected",
        package_condition="intact", received_from=merchant.full_name,
        handed_to=partner_user.full_name, note="Merchant pickup confirmed by assigned delivery partner.",
    ))
    _event(db, item, partner_user, "collected", old_status)
    db.commit()
    db.refresh(item)
    return _payload(db, item)


@router.post("/{pickup_id}/cancel")
def cancel_pickup(pickup_id: int, db: Session = Depends(get_db),
                  merchant: User = Depends(get_current_user)):
    if merchant.role != "merchant":
        raise HTTPException(status_code=403, detail="Merchant access is required.")
    item = db.get(MerchantPickupRequest, pickup_id)
    if item is None or item.merchant_id != merchant.id:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if item.status not in ("requested", "assigned"):
        raise HTTPException(status_code=409, detail="This pickup can no longer be cancelled.")
    old_status = item.status
    item.status = "cancelled"
    _event(db, item, merchant, "cancelled", old_status)
    db.commit()
    db.refresh(item)
    return _payload(db, item)
