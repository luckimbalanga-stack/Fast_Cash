"""Gestion VIP côté administration : clients, livreurs, frais, numéros, assignation."""

from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from shared.models import AdminUser, PhoneNumber, User, VipOperation, VipWithdrawalNumber
from shared.serialize import user_dict
from shared.settings_repo import settings_payload
from shared.utils import NETWORKS, normalize_phone, now_iso
from shared.vip import vip_number_dict, vip_operation_dict
from services.admin.services import update_settings
from services.operations.vip import assign_delivery, complete_vip_deposit


def _admin(db: Session, admin_id: int) -> AdminUser:
    admin = db.get(AdminUser, admin_id)
    if not admin or admin.status != "active":
        raise HTTPException(status_code=403, detail="Administrateur indisponible.")
    return admin


def _is_super(admin: AdminUser) -> bool:
    return (admin.role or "").strip().lower() in {"superadmin", "admin"}


def _users_payload(db: Session, users: list[User]) -> list[dict]:
    if not users:
        return []
    numbers_by_user: dict[int, list[PhoneNumber]] = defaultdict(list)
    for phone in db.query(PhoneNumber).filter(PhoneNumber.user_id.in_([user.id for user in users])).all():
        numbers_by_user[phone.user_id].append(phone)
    ratings = _courier_ratings(db, [user.id for user in users])
    payload = []
    for user in users:
        item = user_dict(user, numbers_by_user.get(user.id, []))
        item["rating_avg"] = ratings.get(user.id, {}).get("avg")
        item["rating_count"] = ratings.get(user.id, {}).get("count", 0)
        payload.append(item)
    return payload


def _courier_ratings(db: Session, user_ids: list[int]) -> dict[int, dict]:
    if not user_ids:
        return {}
    rows = (
        db.query(VipOperation)
        .filter(
            VipOperation.delivery_user_id.in_(user_ids),
            VipOperation.status == "completed",
            VipOperation.rating_stars.isnot(None),
        )
        .all()
    )
    buckets: dict[int, list[int]] = defaultdict(list)
    for row in rows:
        if row.delivery_user_id is not None and row.rating_stars is not None:
            buckets[row.delivery_user_id].append(int(row.rating_stars))
    return {
        user_id: {"avg": round(sum(stars) / len(stars), 2), "count": len(stars)}
        for user_id, stars in buckets.items()
        if stars
    }


def search_users(db: Session, query: str) -> list[dict]:
    needle = (query or "").strip()
    if len(needle) < 1:
        return []
    like = f"%{needle}%"
    phone_ids = db.query(PhoneNumber.user_id).filter(PhoneNumber.phone.ilike(like))
    rows = (
        db.query(User)
        .filter(
            User.status == "active",
            or_(User.name.ilike(like), User.phone.ilike(like), User.id.in_(phone_ids)),
        )
        .order_by(User.name.asc())
        .limit(12)
        .all()
    )
    return _users_payload(db, rows)


def list_vip_clients(db: Session) -> list[dict]:
    users = db.query(User).filter(User.is_vip.is_(True)).order_by(User.name.asc()).all()
    return _users_payload(db, users)


def add_vip_client(db: Session, user_id: int) -> dict:
    user = db.get(User, user_id)
    if not user or user.status != "active":
        raise HTTPException(status_code=404, detail="Client introuvable.")
    if bool(getattr(user, "is_vip", False)):
        raise HTTPException(status_code=400, detail="Ce client est déjà VIP.")
    user.is_vip = True
    return _users_payload(db, [user])[0]


def remove_vip_client(db: Session, admin_id: int, user_id: int) -> dict:
    admin = _admin(db, admin_id)
    if not _is_super(admin):
        raise HTTPException(status_code=403, detail="Seul un administrateur peut retirer un client VIP.")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Client introuvable.")
    user.is_vip = False
    return _users_payload(db, [user])[0]


def list_deliverers(db: Session) -> list[dict]:
    users = db.query(User).filter(User.is_delivery.is_(True)).order_by(User.name.asc()).all()
    return _users_payload(db, users)


def add_deliverer(db: Session, user_id: int) -> dict:
    user = db.get(User, user_id)
    if not user or user.status != "active":
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")
    if bool(getattr(user, "is_delivery", False)):
        raise HTTPException(status_code=400, detail="Cet utilisateur est déjà livreur.")
    user.is_delivery = True
    return _users_payload(db, [user])[0]


def remove_deliverer(db: Session, admin_id: int, user_id: int) -> dict:
    admin = _admin(db, admin_id)
    if not _is_super(admin):
        raise HTTPException(status_code=403, detail="Seul un administrateur peut retirer un livreur.")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur introuvable.")
    user.is_delivery = False
    return _users_payload(db, [user])[0]


def vip_fees(db: Session) -> dict:
    payload = settings_payload(db)
    return {
        "vip_service_fee_cdf": payload.get("vip_service_fee_cdf"),
        "vip_service_fee_usd": payload.get("vip_service_fee_usd"),
        "usd_cdf_rate": payload.get("usd_cdf_rate"),
        "vip_min_withdrawal_usd": payload.get("vip_min_withdrawal_usd"),
        "vip_min_withdrawal_cdf": payload.get("vip_min_withdrawal_cdf"),
    }


def save_vip_min_withdrawal(db: Session, min_usd: float) -> dict:
    update_settings(db, {"vip_min_withdrawal_usd": min_usd})
    return vip_fees(db)


def save_vip_fees(db: Session, fee_cdf: float) -> dict:
    update_settings(db, {"vip_service_fee_cdf": fee_cdf})
    return vip_fees(db)


def list_withdrawal_numbers(db: Session) -> list[dict]:
    rows = db.query(VipWithdrawalNumber).order_by(VipWithdrawalNumber.network.asc(), VipWithdrawalNumber.id.asc()).all()
    return [vip_number_dict(row) for row in rows]


def add_withdrawal_number(db: Session, network: str, phone: str, account_name: str) -> dict:
    operator = (network or "").strip().lower()
    if operator not in NETWORKS:
        raise HTTPException(status_code=400, detail="Choisissez un opérateur valide.")
    name = (account_name or "").strip()
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Indiquez le nom du numéro de retrait.")
    normalized = normalize_phone(phone)
    row = VipWithdrawalNumber(
        network=operator,
        phone=normalized,
        account_name=name,
        is_active=True,
        created_at=now_iso(),
    )
    db.add(row)
    db.flush()
    return vip_number_dict(row)


def remove_withdrawal_number(db: Session, number_id: int) -> dict:
    row = db.get(VipWithdrawalNumber, number_id)
    if not row:
        raise HTTPException(status_code=404, detail="Numéro de retrait introuvable.")
    db.delete(row)
    return {"ok": True, "id": number_id}


def overview(db: Session) -> dict:
    return {
        "clients": list_vip_clients(db),
        "deliverers": list_deliverers(db),
        "operations": list_vip_operations(db),
        "fees": vip_fees(db),
        "withdrawal_numbers": list_withdrawal_numbers(db),
    }


def list_vip_operations(db: Session, kind: str | None = None, status: str | None = None) -> list[dict]:
    query = db.query(VipOperation)
    if kind in {"withdrawal", "deposit"}:
        query = query.filter(VipOperation.type == kind)
    if status:
        query = query.filter(VipOperation.status == status)
    rows = query.order_by(VipOperation.created_at.desc()).limit(400).all()
    return [vip_operation_dict(row) for row in rows]


def assign(db: Session, operation_id: int, delivery_user_id: int | None) -> dict:
    return assign_delivery(db, operation_id, delivery_user_id)


def complete_deposit(db: Session, operation_id: int) -> dict:
    return complete_vip_deposit(db, operation_id)
