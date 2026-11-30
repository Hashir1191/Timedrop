from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import MerchantPickupRequest, Parcel, ParcelCustodyEvent, ServiceablePincode, User
from app.security import hash_password


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    db = sessions()
    db.add(User(email="ops@example.com", full_name="Operations", password_hash=hash_password("StrongAdminPassword123!"), role="admin", is_active=True))
    db.add(ServiceablePincode(pincode="211001", city="Prayagraj", state="Uttar Pradesh", is_active=True))
    db.commit()
    db.close()

    def override_get_db():
        session = sessions()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def auth(client, email, password):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def merchant_and_parcel(client):
    submitted = client.post("/api/v1/merchant-applications", json={
        "email": "merchant@example.com", "full_name": "Merchant User",
        "password": "StrongMerchantPassword123!", "phone_number": "+919876543210",
        "business_name": "Example Traders", "business_type": "Retail",
        "pickup_address": "12 Market Road", "pickup_city": "Prayagraj",
        "pickup_state": "Uttar Pradesh", "pickup_pincode": "211001",
    })
    assert submitted.status_code == 201, submitted.text
    admin = auth(client, "ops@example.com", "StrongAdminPassword123!")
    app_id = submitted.json()["application"]["id"]
    assert client.post(f"/api/v1/operations/merchant-applications/{app_id}/approve", headers=admin, json={}).status_code == 200
    merchant = auth(client, "merchant@example.com", "StrongMerchantPassword123!")
    parcel = client.post("/api/v1/parcels/", headers=merchant, json={
        "tracking_number": "TD-PICKUP-001", "recipient_name": "Test Recipient",
        "phone": "9876543210", "address_line": "12 Example Test Street",
        "city": "Prayagraj", "state": "Uttar Pradesh", "pincode": "211001",
    })
    assert parcel.status_code == 201, parcel.text
    return admin, merchant, parcel.json()["id"]


def test_merchant_pickup_assignment_and_collection_lifecycle(client):
    admin, merchant, parcel_id = merchant_and_parcel(client)
    pickup = client.post("/api/v1/merchant/pickups", headers=merchant, json={
        "parcel_id": parcel_id, "pickup_date": (date.today() + timedelta(days=1)).isoformat(),
        "window_start": "10:00:00", "window_end": "13:00:00",
    })
    assert pickup.status_code == 201, pickup.text
    item = pickup.json()
    assert item["status"] == "requested"
    assert item["pickup_address"] == "12 Market Road"

    duplicate = client.post("/api/v1/merchant/pickups", headers=merchant, json={
        "parcel_id": parcel_id, "pickup_date": (date.today() + timedelta(days=1)).isoformat(),
        "window_start": "14:00:00", "window_end": "16:00:00",
    })
    assert duplicate.status_code == 409

    partner = client.post("/api/v1/delivery/partners", headers=admin, json={
        "email": "rider@example.com", "full_name": "Demo Rider",
        "password": "StrongRiderPassword123!", "phone": "9876543211",
        "vehicle_type": "two_wheeler",
    })
    assert partner.status_code == 201, partner.text
    assigned = client.post(f"/api/v1/operations/pickups/{item['id']}/assign", headers=admin, json={"partner_id": partner.json()["id"]})
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"

    rider = auth(client, "rider@example.com", "StrongRiderPassword123!")
    assert len(client.get("/api/v1/partner/pickups", headers=rider).json()) == 1
    accepted = client.post(f"/api/v1/partner/pickups/{item['id']}/response", headers=rider, json={"action": "accept"})
    assert accepted.status_code == 200, accepted.text
    collected = client.post(f"/api/v1/partner/pickups/{item['id']}/response", headers=rider, json={"action": "collected", "note": "Package received in good condition"})
    assert collected.status_code == 200, collected.text
    assert collected.json()["status"] == "collected"

    db = next(app.dependency_overrides[get_db]())
    try:
        parcel = db.get(Parcel, parcel_id)
        assert parcel.status == "picked_up"
        custody = db.scalars(select(ParcelCustodyEvent).where(ParcelCustodyEvent.parcel_id == parcel_id)).all()
        assert len(custody) == 1
        assert custody[0].event_type == "merchant_pickup_collected"
    finally:
        db.close()


def test_pickup_requests_are_private_and_partner_cannot_access_another_pickup(client):
    admin, merchant, parcel_id = merchant_and_parcel(client)
    other_registration = client.post("/api/v1/auth/register", json={
        "email": "customer@example.com", "full_name": "Customer",
        "password": "StrongCustomerPassword123!",
    })
    assert other_registration.status_code == 201
    customer = auth(client, "customer@example.com", "StrongCustomerPassword123!")
    assert client.get("/api/v1/merchant/pickups", headers=customer).status_code == 403
    request = client.post("/api/v1/merchant/pickups", headers=merchant, json={
        "parcel_id": parcel_id, "pickup_date": (date.today() + timedelta(days=1)).isoformat(),
        "window_start": "09:00:00", "window_end": "11:00:00",
    })
    assert request.status_code == 201
    assert client.get("/api/v1/operations/pickups", headers=customer).status_code == 403
    assert client.post(f"/api/v1/operations/pickups/{request.json()['id']}/assign", headers=customer, json={"partner_id": 1}).status_code == 403
