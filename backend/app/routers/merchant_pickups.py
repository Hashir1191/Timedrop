from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_operations_audit
from app.database import get_db
from app.models import (
    DeliveryPartner, MerchantApplication, MerchantPickupRequest, Parcel,
    ParcelCustodyEvent, User,
)
from app.security import get_current_user, require_admin, require_delivery_partner

merchant_router = APIRouter(prefix="/api/v1/merchant/pickups", tags=["Merchant pickups"])
operations_router = APIRouter(prefix="/api/v1/operations/pickups", tags=["Merchant pickups"])
partner_router = APIRouter(prefix="/api/v1/partner/pickups", tags=["Merchant pickups"])


class PickupRequestCreate(BaseModel):
    parcel_id: int = Field(gt=0)
    pickup_date: date
    window_start: time
    window_end: time

    @model_validator(mode="after")
    def validate_window(self):
        if self.window_end <= self.window_start:
            raise ValueError("Pickup window end must be later than its start.")
        if self.pickup_date < date.today():
            raise ValueError("Pickup date cannot be in the past.")
        return self


class PickupAssignmentCreate(BaseModel):
    partner_id: int = Field(gt=0)


class PickupPartnerResponse(BaseModel):
    action: str = Field(pattern="^(accept|decline|collected)$")
    note: str | None = Field(default=None, max_length=300)


def pickup_payload(db: Session, item: MerchantPickupRequest) -> dict:
    parcel = db.get(Parcel, item.parcel_id)
    merchant = db.get(User, item.merchant_id)
    partner = db.get(DeliveryPartner, item.partner_id) if item.partner_id else None
    partner_user = db.get(User, partner.user_id) if partner else None
    return {
        "id": item.id,
        "parcel_id": item.parcel_id,
        "tracking_number": parcel.tracking_number if parcel else "",
        "recipient_name": parcel.recipient_name if parcel else "",
        "merchant_id": item.merchant_id,
        "merchant_name": merchant.full_name if merchant else "Merchant",
        "partner_id": item.partner_id,
        "partner_name": partner_user.full_name if partner_user else None,
        "pickup_date": item.pickup_date,
        "window_start": item.window_start,
        "window_end": item.window_end,
        "pickup_address": item.pickup_address,
        "pickup_city": item.pickup_city,
        "pickup_state": item.pickup_state,
        "pickup_pincode": item.pickup_pincode,
        "status": item.status,
        "partner_note": item.partner_note,
        "requested_at": item.requested_at,
        "assigned_at": item.assigned_at,
        "responded_at": item.responded_at,
        "collected_at": item.collected_at,
    }


@merchant_router.get("")
def list_merchant_pickups(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "merchant":
        raise HTTPException(status_code=403, detail="Merchant account required.")
    rows = db.scalars(
        select(MerchantPickupRequest)
        .where(MerchantPickupRequest.merchant_id == user.id)
        .order_by(MerchantPickupRequest.requested_at.desc())
    ).all()
    return [pickup_payload(db, row) for row in rows]


@merchant_router.post("", status_code=status.HTTP_201_CREATED)
def create_merchant_pickup(data: PickupRequestCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "merchant":
        raise HTTPException(status_code=403, detail="Merchant account required.")
    parcel = db.get(Parcel, data.parcel_id)
    if parcel is None or parcel.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    if parcel.status not in {"registered", "scheduled"}:
        raise HTTPException(status_code=409, detail="Only registered shipments can be scheduled for pickup.")
    existing = db.scalar(select(MerchantPickupRequest).where(MerchantPickupRequest.parcel_id == parcel.id))
    application = db.scalar(select(MerchantApplication).where(
        MerchantApplication.user_id == user.id,
        MerchantApplication.status == "approved",
    ))
    if application is None:
        raise HTTPException(status_code=409, detail="Approved merchant pickup details are unavailable.")
    if existing and existing.status not in {"declined", "cancelled"}:
        raise HTTPException(status_code=409, detail="A pickup request already exists for this shipment.")
    if existing:
        item = existing
        item.pickup_date = data.pickup_date
        item.window_start = data.window_start
        item.window_end = data.window_end
        item.pickup_address = application.pickup_address
        item.pickup_city = application.pickup_city
        item.pickup_state = application.pickup_state
        item.pickup_pincode = application.pickup_pincode
        item.partner_id = None
        item.partner_note = None
        item.status = "requested"
        item.assigned_at = None
        item.responded_at = None
        item.collected_at = None
    else:
        item = MerchantPickupRequest(
            parcel_id=parcel.id, merchant_id=user.id, pickup_date=data.pickup_date,
            window_start=data.window_start, window_end=data.window_end,
            pickup_address=application.pickup_address, pickup_city=application.pickup_city,
            pickup_state=application.pickup_state, pickup_pincode=application.pickup_pincode,
            status="requested",
        )
        db.add(item)
        db.flush()
    record_operations_audit(db, actor_id=user.id, action="merchant_pickup.requested",
        entity_type="merchant_pickup", entity_id=item.id,
        summary=f"Pickup requested for shipment {parcel.tracking_number}",
        changed_fields=["pickup_date", "window_start", "window_end", "status"])
    db.commit()
    db.refresh(item)
    return pickup_payload(db, item)


@operations_router.get("")
def list_operations_pickups(
    pickup_status: str | None = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    statement = select(MerchantPickupRequest).order_by(
        MerchantPickupRequest.pickup_date, MerchantPickupRequest.window_start
    )
    if pickup_status:
        allowed = {"requested", "assigned", "accepted", "declined", "collected", "cancelled"}
        if pickup_status not in allowed:
            raise HTTPException(status_code=422, detail="Unsupported pickup status.")
        statement = statement.where(MerchantPickupRequest.status == pickup_status)
    return [pickup_payload(db, row) for row in db.scalars(statement).all()]


@operations_router.post("/{pickup_id}/assign")
def assign_pickup(
    pickup_id: int, data: PickupAssignmentCreate,
    db: Session = Depends(get_db), admin: User = Depends(require_admin),
):
    item = db.get(MerchantPickupRequest, pickup_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Pickup request not found.")
    if item.status not in {"requested", "declined"}:
        raise HTTPException(status_code=409, detail="Only new or declined pickups can be assigned.")
    partner = db.get(DeliveryPartner, data.partner_id)
    partner_user = db.get(User, partner.user_id) if partner else None
    if partner is None or partner_user is None or not partner_user.is_active or not partner.is_available:
        raise HTTPException(status_code=409, detail="Selected delivery partner is not available.")
    item.partner_id = partner.id
    item.status = "assigned"
    item.assigned_at = datetime.now(timezone.utc)
    item.responded_at = None
    item.partner_note = None
    record_operations_audit(db, actor_id=admin.id, action="merchant_pickup.assigned",
        entity_type="merchant_pickup", entity_id=item.id,
        summary=f"Assigned pickup request #{item.id} to partner #{partner.id}",
        changed_fields=["partner_id", "status", "assigned_at"])
    db.commit()
    db.refresh(item)
    return pickup_payload(db, item)


@partner_router.get("")
def list_partner_pickups(db: Session = Depends(get_db), user: User = Depends(require_delivery_partner)):
    partner = db.scalar(select(DeliveryPartner).where(DeliveryPartner.user_id == user.id))
    if partner is None:
        raise HTTPException(status_code=404, detail="Delivery partner profile not found.")
    rows = db.scalars(select(MerchantPickupRequest).where(
        MerchantPickupRequest.partner_id == partner.id,
        MerchantPickupRequest.status.in_([ "assigned", "accepted" ]),
    ).order_by(MerchantPickupRequest.pickup_date, MerchantPickupRequest.window_start)).all()
    return [pickup_payload(db, row) for row in rows]


@partner_router.post("/{pickup_id}/response")
def respond_to_pickup(
    pickup_id: int, data: PickupPartnerResponse,
    db: Session = Depends(get_db), user: User = Depends(require_delivery_partner),
):
    partner = db.scalar(select(DeliveryPartner).where(DeliveryPartner.user_id == user.id))
    item = db.get(MerchantPickupRequest, pickup_id)
    if partner is None or item is None or item.partner_id != partner.id:
        raise HTTPException(status_code=404, detail="Assigned pickup not found.")
    now = datetime.now(timezone.utc)
    if data.action == "accept":
        if item.status != "assigned":
            raise HTTPException(status_code=409, detail="Only assigned pickups can be accepted.")
        item.status = "accepted"
        item.responded_at = now
    elif data.action == "decline":
        if item.status != "assigned":
            raise HTTPException(status_code=409, detail="Only assigned pickups can be declined.")
        item.status = "declined"
        item.responded_at = now
    else:
        if item.status != "accepted":
            raise HTTPException(status_code=409, detail="Accept the pickup before confirming collection.")
        parcel = db.get(Parcel, item.parcel_id)
        item.status = "collected"
        item.collected_at = now
        if parcel:
            parcel.status = "picked_up"
        application = db.scalar(select(MerchantApplication).where(MerchantApplication.user_id == item.merchant_id))
        db.add(ParcelCustodyEvent(
            parcel_id=item.parcel_id, actor_id=user.id, event_type="merchant_pickup_collected",
            package_condition="received", received_from=application.contact_name if application else "Merchant",
            handed_to=user.full_name, note=(data.note or "Merchant pickup confirmed")[:500],
        ))
    item.partner_note = data.note
    record_operations_audit(db, actor_id=user.id, action=f"merchant_pickup.{data.action}",
        entity_type="merchant_pickup", entity_id=item.id,
        summary=f"Partner {data.action} pickup request #{item.id}",
        changed_fields=["status", "responded_at" if data.action != "collected" else "collected_at"])
    db.commit()
    db.refresh(item)
    return pickup_payload(db, item)
