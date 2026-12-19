"""Gestion VIP côté administration : clients, livreurs, assignation."""

from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from shared.models import AdminUser, PhoneNumber, User, VipOperation
from shared.serialize import user_dict
from shared.vip import vip_operation_dict
from services.operations.vip import assign_delivery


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
    return [user_dict(user, numbers_by_user.get(user.id, [])) for user in users]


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


def overview(db: Session) -> dict:
    return {
        "clients": list_vip_clients(db),
        "deliverers": list_deliverers(db),
        "operations": list_vip_operations(db),
    }


def list_vip_operations(db: Session, kind: str | None = None, status: str | None = None) -> list[dict]:
    query = db.query(VipOperation)
    if kind in {"withdrawal", "deposit"}:
        query = query.filter(VipOperation.type == kind)
    if status:
        query = query.filter(VipOperation.status == status)
    rows = query.order_by(VipOperation.created_at.desc()).limit(200).all()
    return [vip_operation_dict(row) for row in rows]


def assign(db: Session, operation_id: int, delivery_user_id: int | None) -> dict:
    return assign_delivery(db, operation_id, delivery_user_id)
