"""Opérations VIP : création client, PIN simulé, livraison, scan QR."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from shared.models import AdminUser, PhoneNumber, User, VipOperation
from shared.utils import make_reference, now_iso, round_money
from shared.vip import vip_operation_dict
from shared.http import notify


def _notify_admins(db: Session, title: str, body: str, operation_id: int) -> None:
    admins = db.query(AdminUser).filter(AdminUser.status == "active").all()
    for admin in admins:
        notify("admin", admin.id, title, body, operation_id)


def _client_dict(op: VipOperation) -> dict:
    return vip_operation_dict(op, hide_token=op.status != "delivering")


def _primary_number(db: Session, user: User) -> PhoneNumber:
    number = (
        db.query(PhoneNumber)
        .filter(PhoneNumber.user_id == user.id, PhoneNumber.is_primary.is_(True), PhoneNumber.verified.is_(True))
        .one_or_none()
    )
    if number:
        return number
    number = (
        db.query(PhoneNumber)
        .filter(PhoneNumber.user_id == user.id, PhoneNumber.verified.is_(True))
        .order_by(PhoneNumber.is_primary.desc(), PhoneNumber.id.asc())
        .first()
    )
    if not number:
        raise HTTPException(status_code=400, detail="Aucun numéro Mobile Money principal vérifié.")
    return number


def _require_vip(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if not user or user.status != "active":
        raise HTTPException(status_code=403, detail="Compte indisponible.")
    if not bool(getattr(user, "is_vip", False)):
        raise HTTPException(status_code=403, detail="Cette fonctionnalité est réservée aux clients VIP.")
    return user


def _require_delivery(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if not user or user.status != "active":
        raise HTTPException(status_code=403, detail="Compte indisponible.")
    if not bool(getattr(user, "is_delivery", False)):
        raise HTTPException(status_code=403, detail="Cette action est réservée aux livreurs.")
    return user


def get_vip_operation(db: Session, operation_id: int) -> VipOperation:
    op = db.get(VipOperation, operation_id)
    if not op:
        raise HTTPException(status_code=404, detail="Demande VIP introuvable.")
    return op


def _touch(op: VipOperation, status: str) -> None:
    op.status = status
    op.updated_at = now_iso()


def list_for_user(db: Session, user_id: int) -> list[dict]:
    user = db.get(User, user_id)
    if not user or not bool(getattr(user, "is_vip", False)):
        return []
    rows = (
        db.query(VipOperation)
        .filter(VipOperation.user_id == user_id)
        .order_by(VipOperation.created_at.desc())
        .limit(80)
        .all()
    )
    return [_client_dict(row) for row in rows]


def list_for_delivery(db: Session, user_id: int, kind: str | None = None) -> list[dict]:
    user = db.get(User, user_id)
    if not user or not bool(getattr(user, "is_delivery", False)):
        return []
    query = db.query(VipOperation).filter(
        VipOperation.delivery_user_id == user_id,
        VipOperation.status.in_(("delivering", "completed")),
    )
    if kind in {"withdrawal", "deposit"}:
        query = query.filter(VipOperation.type == kind)
    rows = query.order_by(VipOperation.updated_at.desc()).limit(80).all()
    return [vip_operation_dict(row) for row in rows]


def create_vip_operation(db: Session, user_id: int, data: dict) -> dict:
    user = _require_vip(db, user_id)
    kind = (data.get("type") or "").strip()
    if kind not in {"withdrawal", "deposit"}:
        raise HTTPException(status_code=400, detail="Choisissez un retrait ou un dépôt.")
    currency = str(data.get("currency") or "CDF").upper()
    if currency not in {"USD", "CDF"}:
        raise HTTPException(status_code=400, detail="Choisissez USD ou CDF.")
    amount = round_money(float(data.get("amount") or 0), currency)
    minimum = 1 if currency == "USD" else 1000
    if amount < minimum:
        raise HTTPException(status_code=400, detail=f"Montant minimum : {minimum:g} {currency}.")
    number = _primary_number(db, user)
    reference = None
    for _ in range(12):
        candidate = make_reference()
        if db.query(VipOperation.id).filter(VipOperation.reference == candidate).first():
            continue
        reference = candidate
        break
    if not reference:
        raise HTTPException(status_code=500, detail="Impossible de créer la référence VIP.")
    now = now_iso()
    op = VipOperation(
        reference=reference,
        type=kind,
        user_id=user.id,
        user_name=user.name,
        phone=number.phone,
        network=number.network,
        amount=amount,
        currency=currency,
        status="pin_required" if kind == "withdrawal" else "pending",
        created_at=now,
        updated_at=now,
    )
    db.add(op)
    db.flush()
    if kind == "deposit":
        notify(
            "user",
            user.id,
            "Dépôt VIP reçu",
            f"Votre dépôt de {amount:g} {currency} a été reçu. Une personne de l’entreprise arrivera dans un instant, veuillez patienter.",
            op.id,
        )
        _notify_admins(
            db,
            "Dépôt VIP à traiter",
            f"{user.name} · dépôt {amount:g} {currency} · {reference}. Assignez un livreur.",
            op.id,
        )
    return _client_dict(op)


def authorize_vip(db: Session, user_id: int, operation_id: int, pin: str) -> dict:
    _require_vip(db, user_id)
    op = get_vip_operation(db, operation_id)
    if op.user_id != user_id:
        raise HTTPException(status_code=403, detail="Cette demande ne vous appartient pas.")
    if op.type != "withdrawal":
        raise HTTPException(status_code=409, detail="Le code PIN n’est requis que pour un retrait.")
    if op.status != "pin_required":
        raise HTTPException(status_code=409, detail="Cette demande n’attend plus de code PIN.")
    digits = (pin or "").strip()
    if len(digits) != 4 or not digits.isdigit():
        raise HTTPException(status_code=400, detail="Saisissez les 4 chiffres du code PIN.")
    _touch(op, "pending")
    notify(
        "user",
        op.user_id,
        "Retrait VIP accepté",
        f"Votre retrait de {op.amount:g} {op.currency} a été accepté. Patientez : une équipe vous apportera votre argent.",
        op.id,
    )
    _notify_admins(
        db,
        "Retrait VIP à traiter",
        f"{op.user_name} · retrait {op.amount:g} {op.currency} · {op.reference}. Assignez un livreur.",
        op.id,
    )
    return _client_dict(op)


def lookup_vip_token(db: Session, delivery_id: int, code: str) -> dict:
    _require_delivery(db, delivery_id)
    normalized = (code or "").strip().upper()
    op = db.query(VipOperation).filter(VipOperation.token_code == normalized).one_or_none()
    if not op:
        raise HTTPException(status_code=404, detail="Ticket VIP introuvable.")
    if op.delivery_user_id != delivery_id:
        raise HTTPException(status_code=403, detail="Ce ticket n’est pas assigné à votre livraison.")
    return vip_operation_dict(op)


def redeem_vip(db: Session, delivery_id: int, code: str) -> dict:
    _require_delivery(db, delivery_id)
    normalized = (code or "").strip().upper()
    op = db.query(VipOperation).filter(VipOperation.token_code == normalized).one_or_none()
    if not op:
        raise HTTPException(status_code=404, detail="Ticket VIP introuvable.")
    if op.delivery_user_id != delivery_id:
        raise HTTPException(status_code=403, detail="Ce ticket n’est pas assigné à votre livraison.")
    if op.status != "delivering":
        raise HTTPException(status_code=409, detail="Cette livraison n’est plus en cours.")
    op.token_status = "used"
    _touch(op, "completed")
    done = "Retrait VIP effectué" if op.type == "withdrawal" else "Dépôt VIP effectué"
    notify("user", op.user_id, done, f"{done} · {op.amount:g} {op.currency}. Vous pouvez noter la livraison.", op.id)
    notify("user", delivery_id, done, f"{done} pour {op.user_name} · {op.reference}.", op.id)
    return vip_operation_dict(op)


def rate_vip(db: Session, user_id: int, operation_id: int, stars: int, comment: str = "") -> dict:
    _require_vip(db, user_id)
    op = get_vip_operation(db, operation_id)
    if op.user_id != user_id:
        raise HTTPException(status_code=403, detail="Cette demande ne vous appartient pas.")
    if op.status != "completed":
        raise HTTPException(status_code=409, detail="L’évaluation sera disponible à la fin de la livraison.")
    if stars < 1 or stars > 5:
        raise HTTPException(status_code=400, detail="Choisissez une note de 1 à 5 étoiles.")
    if op.rating_stars is not None:
        raise HTTPException(status_code=409, detail="Cette livraison a déjà été évaluée.")
    op.rating_stars = stars
    op.rating_comment = (comment or "").strip()
    op.updated_at = now_iso()
    return vip_operation_dict(op)


def assign_delivery(db: Session, operation_id: int, delivery_user_id: int | None = None) -> dict:
    op = get_vip_operation(db, operation_id)
    if op.status not in {"pending", "delivering"}:
        raise HTTPException(status_code=409, detail="Cette demande ne peut plus être assignée. Le client doit d’abord confirmer le PIN du retrait.")
    courier = None
    if delivery_user_id:
        courier = db.get(User, delivery_user_id)
        if not courier or courier.status != "active" or not bool(getattr(courier, "is_delivery", False)):
            raise HTTPException(status_code=400, detail="Livreur introuvable ou inactif.")
    else:
        couriers = (
            db.query(User)
            .filter(User.is_delivery.is_(True), User.status == "active")
            .all()
        )
        if not couriers:
            raise HTTPException(status_code=409, detail="Aucun livreur actif. Ajoutez un livreur avant d’assigner.")
        load = {
            user.id: db.query(VipOperation)
            .filter(VipOperation.delivery_user_id == user.id, VipOperation.status == "delivering")
            .count()
            for user in couriers
        }
        courier = min(couriers, key=lambda item: (load.get(item.id, 0), item.id))
    op.delivery_user_id = courier.id
    op.delivery_name = courier.name
    op.token_code = op.reference
    op.token_status = "active"
    _touch(op, "delivering")
    verb = "retrait" if op.type == "withdrawal" else "dépôt"
    notify(
        "user",
        op.user_id,
        "Livraison VIP en cours",
        f"{courier.name} a été assigné pour votre {verb} de {op.amount:g} {op.currency}. Présentez le ticket {op.token_code}.",
        op.id,
    )
    notify(
        "user",
        courier.id,
        "Nouvelle livraison VIP",
        f"{op.user_name} · {verb} {op.amount:g} {op.currency} · {op.reference}.",
        op.id,
    )
    return vip_operation_dict(op)


def try_auto_assign(db: Session, operation_id: int) -> dict | None:
    couriers = db.query(User).filter(User.is_delivery.is_(True), User.status == "active").count()
    if not couriers:
        return None
    try:
        return assign_delivery(db, operation_id, None)
    except HTTPException:
        return None
