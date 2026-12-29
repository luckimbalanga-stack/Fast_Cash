"""Routes client / livreur des opérations VIP."""

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from services.operations import vip
from shared.db import get_db, get_db_readonly
from shared.utils import require_roles

router = APIRouter()


class VipCreateBody(BaseModel):
    type: str = Field(description="withdrawal | deposit")
    amount: float
    currency: str = "CDF"
    network: str | None = Field(default=None, description="orange | airtel | mpesa | afrimoney")
    fees_confirmed: bool = False
    location_ref: str | None = Field(default=None, max_length=200)
    lat: float | None = None
    lng: float | None = None


class VipPinBody(BaseModel):
    pin: str


class VipConfirmBody(BaseModel):
    location_ref: str = Field(min_length=2, max_length=200)
    lat: float | None = None
    lng: float | None = None


class VipTokenBody(BaseModel):
    code: str


class VipRatingBody(BaseModel):
    stars: int
    comment: str = ""


@router.get("/vip")
def list_my_vip(authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _role, user_id = require_roles(authorization, "user")
    return vip.list_for_user(db, user_id)


@router.post("/vip")
def create_vip(body: VipCreateBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _role, user_id = require_roles(authorization, "user")
    return vip.create_vip_operation(db, user_id, body.model_dump())


@router.get("/vip/deliveries")
def list_deliveries(
    type: str | None = None,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db_readonly),
):
    _role, user_id = require_roles(authorization, "user")
    return vip.list_for_delivery(db, user_id, type)


@router.get("/vip/token/{code}")
def lookup_token(code: str, authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _role, user_id = require_roles(authorization, "user")
    return vip.lookup_vip_token(db, user_id, code)


@router.post("/vip/token/redeem")
def redeem_token(body: VipTokenBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _role, user_id = require_roles(authorization, "user")
    return vip.redeem_vip(db, user_id, body.code)


@router.get("/vip/{operation_id}")
def get_vip(operation_id: int, authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _role, user_id = require_roles(authorization, "user")
    op = vip.get_vip_operation(db, operation_id)
    if op.user_id != user_id and op.delivery_user_id != user_id:
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Cette demande ne vous appartient pas.")
    from shared.vip import vip_operation_dict

    visible = op.status in {"user_confirmed", "delivering", "completed"}
    hide_token = op.user_id == user_id and op.type == "withdrawal" and not visible
    if op.user_id == user_id and op.type == "deposit":
        hide_token = False
    return vip_operation_dict(op, hide_token=hide_token)


@router.post("/vip/{operation_id}/confirm")
def confirm_vip(
    operation_id: int,
    body: VipConfirmBody,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _role, user_id = require_roles(authorization, "user")
    return vip.confirm_vip_withdrawal(db, user_id, operation_id, body.model_dump())


@router.post("/vip/{operation_id}/authorize")
def authorize_vip(
    operation_id: int,
    body: VipPinBody,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _role, user_id = require_roles(authorization, "user")
    return vip.authorize_vip(db, user_id, operation_id, body.pin)


@router.post("/vip/{operation_id}/rate")
def rate_vip(
    operation_id: int,
    body: VipRatingBody,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _role, user_id = require_roles(authorization, "user")
    return vip.rate_vip(db, user_id, operation_id, body.stars, body.comment)
