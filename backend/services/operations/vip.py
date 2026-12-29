"""Opérations VIP : frais, numéro de retrait, confirmation, livraison, scan QR."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from shared.models import AdminUser, PhoneNumber, User, VipOperation, VipWithdrawalNumber
from shared.settings_repo import live_controls, service_is_enabled, settings_payload, vip_min_withdrawal
from shared.utils import NETWORKS, make_reference, now_iso, round_money
from shared.vip import vip_operation_dict
from shared.http import notify


def _notify_admins(db: Session, title: str, body: str, operation_id: int) -> None:
    admins = db.query(AdminUser).filter(AdminUser.status == "active").all()
    for admin in admins:
        notify("admin", admin.id, title, body, operation_id)


DEPOSIT_ACTIVE_STATUSES = ("pending", "receiver_assigned", "delivering", "deposit_in_progress", "completed")
DEPOSIT_SCAN_STATUSES = {"receiver_assigned", "delivering"}
DEPOSIT_ASSIGN_STATUSES = {"pending", "receiver_assigned", "delivering"}


def deposit_scan_status(status: str) -> bool:
    return status in DEPOSIT_SCAN_STATUSES


def _client_dict(op: VipOperation) -> dict:
    if op.type == "deposit":
        return vip_operation_dict(op, hide_token=False)
    visible = op.status in {"user_confirmed", "delivering", "completed"}
    return vip_operation_dict(op, hide_token=not visible)


def _vip_fee(db: Session, currency: str) -> float:
    payload = settings_payload(db)
    cdf = float(payload.get("vip_service_fee_cdf") or 0)
    if currency == "CDF":
        return round_money(cdf, "CDF")
    rate = float(payload.get("usd_cdf_rate") or 0) or 2880.0
    return round_money(cdf / rate, "USD")


def _number_for_network(db: Session, user: User, network: str | None) -> PhoneNumber:
    query = db.query(PhoneNumber).filter(PhoneNumber.user_id == user.id, PhoneNumber.verified.is_(True))
    if network:
        query = query.filter(PhoneNumber.network == network)
    number = query.order_by(PhoneNumber.is_primary.desc(), PhoneNumber.id.asc()).first()
    if number:
        return number
    raise HTTPException(status_code=400, detail="Ajoutez un numéro Mobile Money vérifié pour cet opérateur.")


def _company_number(db: Session, network: str) -> VipWithdrawalNumber:
    row = (
        db.query(VipWithdrawalNumber)
        .filter(VipWithdrawalNumber.network == network, VipWithdrawalNumber.is_active.is_(True))
        .order_by(VipWithdrawalNumber.id.asc())
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=409,
            detail="Aucun numéro de retrait n’est défini pour cet opérateur. Contactez le support VIP.",
        )
    return row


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
        VipOperation.status.in_(("delivering", "receiver_assigned", "deposit_in_progress", "completed")),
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
    payload = live_controls(db)
    if not service_is_enabled(payload, vip=True, kind=kind, currency=currency):
        action = "retrait" if kind == "withdrawal" else "dépôt"
        raise HTTPException(status_code=409, detail=f"Le {action} VIP {currency} est temporairement désactivé.")
    if kind == "withdrawal":
        minimum = vip_min_withdrawal(payload, currency)
        if amount < minimum:
            shown = f"{minimum:,.0f}".replace(",", " ") if currency == "CDF" else f"{minimum:g}"
            raise HTTPException(status_code=400, detail=f"Montant minimum de retrait VIP : {shown} {currency}.")
    else:
        minimum = 1 if currency == "USD" else 1000
        if amount < minimum:
            raise HTTPException(status_code=400, detail=f"Montant minimum : {minimum:g} {currency}.")
    network = str(data.get("network") or "").strip().lower() or None
    if network and network not in NETWORKS:
        raise HTTPException(status_code=400, detail="Choisissez un opérateur valide.")
    number = _number_for_network(db, user, network)
    network = number.network
    fees = _vip_fee(db, currency)
    if fees > 0 and not bool(data.get("fees_confirmed")):
        raise HTTPException(status_code=400, detail="Confirmez le paiement des frais de services.")
    location_ref = str(data.get("location_ref") or "").strip()
    lat = data.get("lat")
    lng = data.get("lng")
    parsed_lat = None
    parsed_lng = None
    if kind == "deposit":
        if len(location_ref) < 2:
            raise HTTPException(status_code=400, detail="Indiquez une référence de position.")
        try:
            parsed_lat = float(lat) if lat is not None and lat != "" else None
            parsed_lng = float(lng) if lng is not None and lng != "" else None
        except (TypeError, ValueError) as error:
            raise HTTPException(status_code=400, detail="La localisation GPS est invalide.") from error
    company = _company_number(db, network) if kind == "withdrawal" else None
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
        network=network,
        amount=amount,
        currency=currency,
        status="withdrawal_requested" if kind == "withdrawal" else "pending",
        service_fee=fees,
        company_phone=company.phone if company else "",
        company_name=company.account_name if company else "",
        location_ref=location_ref[:200] if kind == "deposit" else "",
        lat=parsed_lat,
        lng=parsed_lng,
        token_code=reference if kind == "deposit" else None,
        token_status="active" if kind == "deposit" else None,
        created_at=now,
        updated_at=now,
    )
    db.add(op)
    db.flush()
    if kind == "withdrawal":
        notify(
            "user",
            user.id,
            "Retrait VIP demandé",
            (
                f"Effectuez le retrait de {amount:g} {currency} sur le numéro {company.phone} "
                f"au nom de {company.account_name}. Quand c’est fait, confirmez dans cette notification."
            ),
            op.id,
        )
        _notify_admins(
            db,
            "Retrait VIP demandé",
            f"{user.name} · retrait {amount:g} {currency} · {reference}. En attente de confirmation client.",
            op.id,
        )
    else:
        notify(
            "user",
            user.id,
            "Dépôt VIP demandé",
            (
                f"Votre dépôt de {amount:g} {currency} a été reçu. Présentez le ticket {reference} au receveur. "
                "Une personne de l’entreprise arrivera dans un instant."
            ),
            op.id,
        )
        _notify_admins(
            db,
            "Dépôt VIP à traiter",
            f"{user.name} · dépôt {amount:g} {currency} · {reference}. Assignez un receveur.",
            op.id,
        )
    return _client_dict(op)


def authorize_vip(db: Session, user_id: int, operation_id: int, pin: str) -> dict:
    """Compatibilité : les nouveaux retraits VIP n’utilisent plus le PIN."""
    del pin
    _require_vip(db, user_id)
    op = get_vip_operation(db, operation_id)
    if op.user_id != user_id:
        raise HTTPException(status_code=403, detail="Cette demande ne vous appartient pas.")
    if op.type != "withdrawal":
        raise HTTPException(status_code=409, detail="Le code PIN n’est plus requis.")
    if op.status != "pin_required":
        raise HTTPException(status_code=409, detail="Cette demande n’attend plus de code PIN.")
    company = None
    try:
        company = _company_number(db, op.network)
    except HTTPException:
        company = None
    if company:
        op.company_phone = company.phone
        op.company_name = company.account_name
    op.service_fee = op.service_fee or _vip_fee(db, op.currency)
    _touch(op, "withdrawal_requested")
    phone = op.company_phone or "le numéro indiqué"
    name = op.company_name or "Fast-Cash"
    notify(
        "user",
        op.user_id,
        "Retrait VIP demandé",
        f"Effectuez le retrait de {op.amount:g} {op.currency} sur le numéro {phone} au nom de {name}. Quand c’est fait, confirmez dans cette notification.",
        op.id,
    )
    return _client_dict(op)


def confirm_vip_withdrawal(db: Session, user_id: int, operation_id: int, data: dict) -> dict:
    _require_vip(db, user_id)
    op = get_vip_operation(db, operation_id)
    if op.user_id != user_id:
        raise HTTPException(status_code=403, detail="Cette demande ne vous appartient pas.")
    if op.type != "withdrawal":
        raise HTTPException(status_code=409, detail="La confirmation concerne uniquement un retrait.")
    if op.status not in {"withdrawal_requested", "pin_required"}:
        raise HTTPException(status_code=409, detail="Ce retrait n’attend plus de confirmation.")
    location_ref = str(data.get("location_ref") or "").strip()
    if len(location_ref) < 2:
        raise HTTPException(status_code=400, detail="Indiquez une référence de position.")
    lat = data.get("lat")
    lng = data.get("lng")
    try:
        op.lat = float(lat) if lat is not None and lat != "" else None
        op.lng = float(lng) if lng is not None and lng != "" else None
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail="La localisation GPS est invalide.") from error
    op.location_ref = location_ref[:200]
    op.confirmed_at = now_iso()
    op.token_code = op.reference
    op.token_status = "active"
    _touch(op, "user_confirmed")
    notify(
        "user",
        op.user_id,
        "Retrait VIP en cours de livraison",
        (
            f"Votre retrait de {op.amount:g} {op.currency} est en cours de livraison. "
            f"Patientez, la vérification est en cours à notre niveau. Ticket {op.token_code}."
        ),
        op.id,
    )
    _notify_admins(
        db,
        "Retrait VIP confirmé",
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
    if op.type == "deposit":
        if op.status not in DEPOSIT_SCAN_STATUSES:
            raise HTTPException(status_code=409, detail="Ce dépôt n’attend plus le scan du receveur.")
        op.token_status = "used"
        _touch(op, "deposit_in_progress")
        notify(
            "user",
            op.user_id,
            "Dépôt en cours",
            f"Le receveur a scanné votre ticket. Votre dépôt de {op.amount:g} {op.currency} est en cours.",
            op.id,
        )
        notify(
            "user",
            delivery_id,
            "Dépôt en cours",
            f"Collecte enregistrée pour {op.user_name} · {op.amount:g} {op.currency} · {op.reference}.",
            op.id,
        )
        _notify_admins(
            db,
            "Dépôt VIP en cours",
            f"{op.user_name} · dépôt {op.amount:g} {op.currency} · {op.reference}. Confirmez la fin du dépôt.",
            op.id,
        )
        return vip_operation_dict(op)
    if op.status != "delivering":
        raise HTTPException(status_code=409, detail="Cette livraison n’est plus en cours.")
    op.token_status = "used"
    _touch(op, "completed")
    notify("user", op.user_id, "Retrait VIP effectué", f"Retrait VIP effectué · {op.amount:g} {op.currency}. Notez le service du livreur.", op.id)
    notify("user", delivery_id, "Retrait VIP effectué", f"Retrait VIP effectué pour {op.user_name} · {op.reference}.", op.id)
    return vip_operation_dict(op)


def complete_vip_deposit(db: Session, operation_id: int) -> dict:
    op = get_vip_operation(db, operation_id)
    if op.type != "deposit":
        raise HTTPException(status_code=409, detail="La clôture concerne uniquement un dépôt.")
    if op.status != "deposit_in_progress":
        raise HTTPException(status_code=409, detail="Le receveur doit d’abord scanner le ticket du client.")
    _touch(op, "completed")
    notify(
        "user",
        op.user_id,
        "Dépôt VIP effectué",
        f"Votre dépôt de {op.amount:g} {op.currency} est effectué. Notez le service du receveur.",
        op.id,
    )
    if op.delivery_user_id:
        notify(
            "user",
            op.delivery_user_id,
            "Dépôt VIP effectué",
            f"Dépôt effectué pour {op.user_name} · {op.reference}.",
            op.id,
        )
    return vip_operation_dict(op)


def rate_vip(db: Session, user_id: int, operation_id: int, stars: int, comment: str = "") -> dict:
    _require_vip(db, user_id)
    op = get_vip_operation(db, operation_id)
    if op.user_id != user_id:
        raise HTTPException(status_code=403, detail="Cette demande ne vous appartient pas.")
    if op.status != "completed":
        raise HTTPException(status_code=409, detail="L’évaluation sera disponible à la fin de l’opération.")
    if stars < 1 or stars > 5:
        raise HTTPException(status_code=400, detail="Choisissez une note de 1 à 5 étoiles.")
    if op.rating_stars is not None:
        raise HTTPException(status_code=409, detail="Cette livraison a déjà été évaluée.")
    op.rating_stars = stars
    op.rating_comment = (comment or "").strip()
    op.updated_at = now_iso()
    if op.delivery_user_id:
        note = f"{stars}/5"
        extra = f" · {op.rating_comment}" if op.rating_comment else ""
        notify(
            "user",
            op.delivery_user_id,
            "Note de livraison VIP",
            f"{op.user_name} vous a attribué {note}{extra}.",
            op.id,
        )
    return vip_operation_dict(op)


def assign_delivery(db: Session, operation_id: int, delivery_user_id: int | None = None) -> dict:
    op = get_vip_operation(db, operation_id)
    if op.type == "deposit":
        if op.status not in DEPOSIT_ASSIGN_STATUSES:
            raise HTTPException(status_code=409, detail="Ce dépôt ne peut plus être assigné.")
    else:
        allowed = {"user_confirmed", "pending", "delivering"}
        if op.status not in allowed:
            raise HTTPException(status_code=409, detail="Le client VIP doit d’abord confirmer son retrait.")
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
            .filter(
                VipOperation.delivery_user_id == user.id,
                VipOperation.status.in_(("delivering", "receiver_assigned", "deposit_in_progress")),
            )
            .count()
            for user in couriers
        }
        courier = min(couriers, key=lambda item: (load.get(item.id, 0), item.id))
    op.delivery_user_id = courier.id
    op.delivery_name = courier.name
    if not op.token_code:
        op.token_code = op.reference
        op.token_status = "active"
    if op.type == "deposit":
        _touch(op, "receiver_assigned")
        notify(
            "user",
            op.user_id,
            "Receveur en cours",
            (
                f"{courier.name} a été assigné pour collecter votre dépôt de {op.amount:g} {op.currency}. "
                f"Présentez le ticket {op.token_code}."
            ),
            op.id,
        )
        notify(
            "user",
            courier.id,
            "Nouvelle collecte VIP",
            (
                f"{op.user_name} · {op.phone} · dépôt {op.amount:g} {op.currency} · {op.reference}"
                f"{' · ' + op.location_ref if op.location_ref else ''}."
            ),
            op.id,
        )
        return vip_operation_dict(op)
    _touch(op, "delivering")
    notify(
        "user",
        op.user_id,
        "Livraison VIP en cours",
        f"{courier.name} a été assigné pour votre retrait de {op.amount:g} {op.currency}. Présentez le ticket {op.token_code}.",
        op.id,
    )
    notify(
        "user",
        courier.id,
        "Nouvelle livraison VIP",
        f"{op.user_name} · retrait {op.amount:g} {op.currency} · {op.reference}.",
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
