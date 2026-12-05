from datetime import datetime, timezone
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_operations_audit
from app.database import get_db
from app.models import MerchantWorkspaceConfig, User
from app.security import get_current_user

router = APIRouter(prefix="/api/v1/merchant/workspace-config", tags=["Merchant workspace configuration"])

DEFAULT_CONFIG = {
    "custom_fields": [],
    "product_categories": [],
    "locations": [],
    "enabled_services": ["standard_delivery"],
    "preferences": {"email_updates": True, "sms_updates": False, "default_package_type": "parcel"},
}
ALLOWED_SERVICES = {
    "standard_delivery", "express_delivery", "same_day_delivery",
    "cash_on_delivery", "prepaid", "fragile_handling", "insurance", "packaging",
}
FIELD_TYPES = {"text", "number", "date", "select", "checkbox"}


class CustomField(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    label: str = Field(min_length=2, max_length=60)
    field_type: str = Field(pattern=r"^(text|number|date|select|checkbox)$")
    required: bool = False
    options: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("label")
    @classmethod
    def clean_label(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("options")
    @classmethod
    def clean_options(cls, values: list[str]) -> list[str]:
        cleaned = [" ".join(value.split()) for value in values]
        if any(not value or len(value) > 60 for value in cleaned):
            raise ValueError("Select options must contain 1–60 characters.")
        if len({value.casefold() for value in cleaned}) != len(cleaned):
            raise ValueError("Select options must be unique.")
        return cleaned

    @model_validator(mode="after")
    def validate_options(self):
        if self.field_type == "select" and not self.options:
            raise ValueError("Select fields need at least one option.")
        if self.field_type != "select" and self.options:
            raise ValueError("Options are only supported for select fields.")
        return self


class WorkspaceLocation(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    address: str = Field(min_length=5, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pincode: str = Field(pattern=r"^[1-9][0-9]{5}$")
    is_default: bool = False

    @field_validator("name", "address", "city", "state")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return " ".join(value.split())


class WorkspacePreferences(BaseModel):
    email_updates: bool = True
    sms_updates: bool = False
    default_package_type: str = Field(default="parcel", pattern=r"^(parcel|document|box|pallet)$")


class MerchantWorkspaceConfigUpdate(BaseModel):
    custom_fields: list[CustomField] = Field(default_factory=list, max_length=30)
    product_categories: list[str] = Field(default_factory=list, max_length=50)
    locations: list[WorkspaceLocation] = Field(default_factory=list, max_length=10)
    enabled_services: list[str] = Field(default_factory=lambda: ["standard_delivery"], max_length=8)
    preferences: WorkspacePreferences = Field(default_factory=WorkspacePreferences)

    @field_validator("product_categories")
    @classmethod
    def clean_categories(cls, values: list[str]) -> list[str]:
        cleaned = [" ".join(value.split()) for value in values]
        if any(not value or len(value) > 60 for value in cleaned):
            raise ValueError("Category names must contain 1–60 characters.")
        if len({value.casefold() for value in cleaned}) != len(cleaned):
            raise ValueError("Category names must be unique.")
        return cleaned

    @field_validator("enabled_services")
    @classmethod
    def validate_services(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values) or any(value not in ALLOWED_SERVICES for value in values):
            raise ValueError("Choose only supported services, without duplicates.")
        if "standard_delivery" not in values:
            raise ValueError("Standard delivery must remain enabled.")
        return values

    @model_validator(mode="after")
    def validate_configuration(self):
        keys = [field.key for field in self.custom_fields]
        if len(set(keys)) != len(keys):
            raise ValueError("Custom field keys must be unique.")
        if self.locations and sum(location.is_default for location in self.locations) != 1:
            raise ValueError("Choose exactly one default location.")
        return self


def _merchant(user: User) -> None:
    if user.role != "merchant":
        raise HTTPException(status_code=403, detail="Merchant account permission required.")


@router.get("")
def get_workspace_config(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _merchant(current_user)
    record = db.scalar(select(MerchantWorkspaceConfig).where(MerchantWorkspaceConfig.merchant_id == current_user.id))
    return record.config_json if record else DEFAULT_CONFIG


@router.put("")
def save_workspace_config(data: MerchantWorkspaceConfigUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _merchant(current_user)
    record = db.scalar(
        select(MerchantWorkspaceConfig)
        .where(MerchantWorkspaceConfig.merchant_id == current_user.id)
        .with_for_update()
    )
    payload = data.model_dump(mode="json")
    changed_fields = [key for key in payload if record is None or record.config_json.get(key) != payload[key]]
    if record is None:
        record = MerchantWorkspaceConfig(merchant_id=current_user.id, config_json=payload, updated_at=datetime.now(timezone.utc))
        db.add(record)
        db.flush()
    else:
        record.config_json = payload
        record.updated_at = datetime.now(timezone.utc)
    record_operations_audit(
        db,
        actor_id=current_user.id,
        action="merchant_workspace_config_updated",
        entity_type="merchant_workspace_config",
        entity_id=record.id,
        summary="Merchant updated workspace configuration.",
        changed_fields=changed_fields,
    )
    db.commit()
    db.refresh(record)
    return record.config_json
