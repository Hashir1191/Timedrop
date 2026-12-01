from datetime import date, datetime, time, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import (
    DeliveryAssignment, DeliveryBooking, DeliveryLocationUpdate, DeliveryPartner,
    DeliverySlot, Parcel, User,
)
from app.security import hash_password


@pytest.fixture()
def tracking_setup():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    db = testing_session()

    admin = User(email="tracking-admin@example.com", full_name="Tracking Admin",
        password_hash=hash_password("StrongAdminPassword123!"), role="admin", is_active=True)
    customer = User(email="tracking-customer@example.com", full_name="Parcel Customer",
        password_hash=hash_password("StrongCustomerPassword123!"), role="customer", is_active=True)
    other = User(email="tracking-other@example.com", full_name="Other Customer",
        password_hash=hash_password("StrongOtherPassword123!"), role="customer", is_active=True)
    partner_user = User(email="tracking-partner@example.com", full_name="Delivery Partner",
        password_hash=hash_password("StrongPartnerPassword123!"), role="delivery_partner", is_active=True)
    db.add_all([admin, customer, other, partner_user])
    db.flush()

    partner = DeliveryPartner(user_id=partner_user.id, phone="9876543210", is_available=True)
    parcel = Parcel(
        owner_id=customer.id, tracking_number="TD-LIVE-001", recipient_name="Parcel Customer",
        phone="9876543211", address_line="12 Civil Lines", city="Prayagraj",
        state="Uttar Pradesh", pincode="211001", status="out_for_delivery",
    )
    db.add_all([partner, parcel])
    db.flush()
    slot = DeliverySlot(delivery_date=date.today(), start_time=time(10), end_time=time(13),
        capacity=10, booked_count=1, is_active=True)
    db.add(slot)
    db.flush()
    db.add(DeliveryBooking(parcel_id=parcel.id, slot_id=slot.id, status="booked"))
    assignment = DeliveryAssignment(parcel_id=parcel.id, partner_id=partner.id, status="out_for_delivery")
    db.add(assignment)
    db.flush()
    location = DeliveryLocationUpdate(
        assignment_id=assignment.id, latitude=25.4358, longitude=81.8463,
        accuracy_meters=12.5, recorded_at=datetime.now(timezone.utc),
    )
    db.add(location)
    db.commit()
    ids = {"assignment": assignment.id, "parcel": parcel.id, "location": location.id}
    db.close()

    def override_get_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, testing_session, ids
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def auth(client, email, password):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_customer_and_operations_can_view_only_authorized_live_tracking(tracking_setup):
    client, _, ids = tracking_setup
    customer = auth(client, "tracking-customer@example.com", "StrongCustomerPassword123!")
    other = auth(client, "tracking-other@example.com", "StrongOtherPassword123!")
    admin = auth(client, "tracking-admin@example.com", "StrongAdminPassword123!")

    own_location = client.get(
        f"/api/v1/delivery/parcels/{ids['parcel']}/live-location", headers=customer
    )
    assert own_location.status_code == 200
    assert own_location.json()["latitude"] == pytest.approx(25.4358)
    assert own_location.json()["location_status"] == "live"

    hidden_location = client.get(
        f"/api/v1/delivery/parcels/{ids['parcel']}/live-location", headers=other
    )
    assert hidden_location.status_code == 404

    operations = client.get("/api/v1/delivery/operations/live-tracking", headers=admin)
    assert operations.status_code == 200
    assert len(operations.json()) == 1
    assert operations.json()[0]["assignment_id"] == ids["assignment"]
    assert operations.json()[0]["longitude"] == pytest.approx(81.8463)

    forbidden = client.get("/api/v1/delivery/operations/live-tracking", headers=customer)
    assert forbidden.status_code == 403


def test_terminal_delivery_state_deletes_precise_location_telemetry(tracking_setup):
    client, testing_session, ids = tracking_setup
    partner = auth(client, "tracking-partner@example.com", "StrongPartnerPassword123!")
    response = client.patch(
        f"/api/v1/delivery/assignments/{ids['assignment']}/status",
        headers=partner,
        json={"status": "failed", "failure_reason": "Recipient unavailable"},
    )
    assert response.status_code == 200

    db = testing_session()
    try:
        retained = db.scalar(select(DeliveryLocationUpdate).where(
            DeliveryLocationUpdate.id == ids["location"]
        ))
        assert retained is None
    finally:
        db.close()


def test_customer_location_expires_after_24_hour_retention_window(tracking_setup):
    client, testing_session, ids = tracking_setup
    customer = auth(client, "tracking-customer@example.com", "StrongCustomerPassword123!")

    db = testing_session()
    try:
        location = db.get(DeliveryLocationUpdate, ids["location"])
        location.recorded_at = datetime.now(timezone.utc).replace(tzinfo=None)
        from datetime import timedelta
        location.recorded_at = location.recorded_at - timedelta(hours=25)
        db.commit()
    finally:
        db.close()

    response = client.get(
        f"/api/v1/delivery/parcels/{ids['parcel']}/live-location", headers=customer
    )
    assert response.status_code == 200
    assert response.json()["location_status"] == "awaiting_location"
    assert response.json()["latitude"] is None

    db = testing_session()
    try:
        assert db.get(DeliveryLocationUpdate, ids["location"]) is None
    finally:
        db.close()
