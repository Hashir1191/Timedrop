from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import MerchantPickupEvent, ParcelCustodyEvent, ServiceablePincode, User
from app.security import hash_password


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    db = testing_session()
    db.add(User(email="admin-pickup@example.com", full_name="Pickup Admin",
        password_hash=hash_password("StrongAdminPassword123!"), role="admin", is_active=True))
    db.add(ServiceablePincode(pincode="211001", city="Prayagraj", state="Uttar Pradesh", is_active=True))
    db.commit()
    db.close()

    def override_get_db():
        session = testing_session()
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


def login(client, email, password):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_approved_merchant(client, email="merchant-pickup@example.com"):
    submitted = client.post("/api/v1/merchant-applications", json={
        "email": email, "full_name": "Pickup Merchant", "password": "StrongMerchantPassword123!",
        "phone_number": "+919876543"+("211" if email.startswith("merchant-pickup") else "212"), "business_name": "Pickup Store", "business_type": "Retail",
        "pickup_address": "12 Market Road", "pickup_city": "Prayagraj",
        "pickup_state": "Uttar Pradesh", "pickup_pincode": "211001",
    })
    assert submitted.status_code == 201
    admin = login(client, "admin-pickup@example.com", "StrongAdminPassword123!")
    approved = client.post(
        f"/api/v1/operations/merchant-applications/{submitted.json()['application']['id']}/approve",
        headers=admin, json={},
    )
    assert approved.status_code == 200
    return login(client, email, "StrongMerchantPassword123!"), admin


def create_parcel(client, headers, tracking="PICKUP-TD-001"):
    response = client.post("/api/v1/parcels/", headers=headers, json={
        "tracking_number": tracking, "recipient_name": "Asha Sharma", "phone": "9876543210",
        "address_line": "20 Civil Lines", "city": "Prayagraj", "state": "Uttar Pradesh",
        "pincode": "211001",
    })
    assert response.status_code == 201
    return response.json()["id"]


def test_merchant_can_request_pickup_and_cannot_duplicate_active_request(client):
    merchant, _ = create_approved_merchant(client)
    parcel_id = create_parcel(client, merchant)
    payload = {"parcel_id": parcel_id, "pickup_date": (date.today()+timedelta(days=1)).isoformat(),
        "window_start": "10:00:00", "window_end": "13:00:00"}
    created = client.post("/api/v1/pickups", headers=merchant, json=payload)
    assert created.status_code == 201
    assert created.json()["status"] == "requested"
    assert created.json()["pickup_address"] == "12 Market Road"
    duplicate = client.post("/api/v1/pickups", headers=merchant, json=payload)
    assert duplicate.status_code == 409
    assert len(client.get("/api/v1/pickups/merchant", headers=merchant).json()) == 1


def test_pickup_assignment_acceptance_and_collection_records_custody(client):
    merchant, admin = create_approved_merchant(client)
    parcel_id = create_parcel(client, merchant)
    requested = client.post("/api/v1/pickups", headers=merchant, json={
        "parcel_id": parcel_id, "pickup_date": (date.today()+timedelta(days=1)).isoformat(),
        "window_start": "10:00:00", "window_end": "13:00:00",
    })
    assert requested.status_code == 201
    partner_created = client.post("/api/v1/delivery/partners", headers=admin, json={
        "email": "partner-pickup@example.com", "full_name": "Pickup Partner",
        "password": "StrongPartnerPassword123!", "phone": "9876543212",
        "vehicle_type": "two_wheeler", "max_active_assignments": 5,
    })
    assert partner_created.status_code == 201
    partner_id = partner_created.json()["id"]
    assigned = client.post(f"/api/v1/pickups/{requested.json()['id']}/assign",
        headers=admin, json={"partner_id": partner_id})
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "assigned"
    partner = login(client, "partner-pickup@example.com", "StrongPartnerPassword123!")
    accepted = client.post(f"/api/v1/pickups/{requested.json()['id']}/decision",
        headers=partner, json={"decision": "accept"})
    assert accepted.status_code == 200
    collected = client.post(f"/api/v1/pickups/{requested.json()['id']}/collect", headers=partner)
    assert collected.status_code == 200
    assert collected.json()["status"] == "collected"
    assert collected.json()["collected_at"] is not None
    db = next(app.dependency_overrides[get_db]())
    try:
        custody = db.scalar(select(ParcelCustodyEvent).where(ParcelCustodyEvent.parcel_id == parcel_id))
        events = db.scalars(select(MerchantPickupEvent).where(
            MerchantPickupEvent.pickup_request_id == requested.json()["id"]
        )).all()
        assert custody is not None and custody.event_type == "merchant_collected"
        assert [event.to_status for event in events] == ["requested", "assigned", "accepted", "collected"]
    finally:
        db.close()


def test_pickup_data_is_not_visible_to_another_merchant_or_partner(client):
    merchant, _ = create_approved_merchant(client)
    parcel_id = create_parcel(client, merchant)
    requested = client.post("/api/v1/pickups", headers=merchant, json={
        "parcel_id": parcel_id, "pickup_date": (date.today()+timedelta(days=1)).isoformat(),
        "window_start": "10:00:00", "window_end": "13:00:00",
    })
    assert requested.status_code == 201
    other, _ = create_approved_merchant(client, "another-pickup@example.com")
    assert client.get("/api/v1/pickups/merchant", headers=other).json() == []
    assert client.post(f"/api/v1/pickups/{requested.json()['id']}/cancel", headers=other).status_code == 404
