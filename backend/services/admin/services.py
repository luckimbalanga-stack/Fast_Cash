"""Tableaux de bord, rapports et paramètres."""

from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import and_
from sqlalchemy.orm import Session

from shared.commission_ranges import (
    commission_cut_cdf,
    dumps_ranges,
    parse_commission_ranges,
    validate_commission_ranges,
)
from shared.db import SessionLocal
from shared.models import AdminUser, CarouselSlide, Operation, Pdr, PhoneNumber, User, VipOperation
from shared.operation_rules import amount_cdf, is_pdr_success
from shared.serialize import admin_dict, user_dict
from shared import redis_cache
from shared.settings_repo import (
    APP_SETTING_DEFAULTS,
    SERVICE_FLAGS,
    linked_client_fees,
    invalidate_settings_cache,
    settings_map,
    settings_payload,
    upsert_setting,
)
from shared.utils import (
    KINSHASA,
    NETWORKS,
    detect_network,
    hash_password,
    network_label,
    normalize_phone,
    now_iso,
    round_money,
)


# Compatibilité des imports internes existants.
_settings_map = settings_map
_upsert_setting = upsert_setting


def update_settings(db: Session, data: dict) -> dict:
    current = settings_payload(db)
    if data.get("pdr_min_balance_cdf") is not None:
        value = float(data["pdr_min_balance_cdf"])
        if not 0 <= value <= 500_000_000:
            raise HTTPException(
                status_code=400,
                detail="Le seuil solde PDR doit rester entre 0 et 500 000 000 CDF.",
            )
        current["pdr_min_balance_cdf"] = value
    if data.get("token_minutes") is not None:
        value = int(data["token_minutes"])
        if not 5 <= value <= 180:
            raise HTTPException(status_code=400, detail="La validité du jeton doit rester entre 5 et 180 minutes.")
        current["token_minutes"] = value
    if data.get("usd_cdf_rate") is not None:
        value = float(data["usd_cdf_rate"])
        if not 100 <= value <= 20000:
            raise HTTPException(status_code=400, detail="Taux indicatif hors plage.")
        current["usd_cdf_rate"] = value
    if data.get("search_radius_m") is not None:
        value = int(data["search_radius_m"])
        if not 100 <= value <= 20000:
            raise HTTPException(status_code=400, detail="Le rayon de recherche doit rester entre 100 et 20 000 mètres.")
        current["search_radius_m"] = value
    fee_cdf = None
    if data.get("client_service_fee_cdf") is not None:
        fee_cdf = float(data["client_service_fee_cdf"])
        if not 0 <= fee_cdf <= 50_000_000:
            raise HTTPException(status_code=400, detail="Les frais de services CDF doivent rester entre 0 et 50 000 000.")
    elif data.get("client_service_fee_usd") is not None:
        fee_usd = float(data["client_service_fee_usd"])
        if not 0 <= fee_usd <= 10000:
            raise HTTPException(status_code=400, detail="Les frais de services USD doivent rester entre 0 et 10 000.")
        fee_cdf = fee_usd * float(current.get("usd_cdf_rate") or 2880)
    if fee_cdf is not None or data.get("usd_cdf_rate") is not None:
        source_cdf = fee_cdf if fee_cdf is not None else float(current.get("client_service_fee_cdf") or 0)
        usd, cdf = linked_client_fees(source_cdf, float(current.get("usd_cdf_rate") or 2880))
        current["client_service_fee_usd"] = usd
        current["client_service_fee_cdf"] = cdf
    vip_fee_cdf = None
    if data.get("vip_service_fee_cdf") is not None:
        vip_fee_cdf = float(data["vip_service_fee_cdf"])
        if not 0 <= vip_fee_cdf <= 50_000_000:
            raise HTTPException(status_code=400, detail="Les frais de services VIP CDF doivent rester entre 0 et 50 000 000.")
    elif data.get("vip_service_fee_usd") is not None:
        vip_fee_usd = float(data["vip_service_fee_usd"])
        if not 0 <= vip_fee_usd <= 10000:
            raise HTTPException(status_code=400, detail="Les frais de services VIP USD doivent rester entre 0 et 10 000.")
        vip_fee_cdf = vip_fee_usd * float(current.get("usd_cdf_rate") or 2880)
    if vip_fee_cdf is not None or data.get("usd_cdf_rate") is not None:
        source_cdf = vip_fee_cdf if vip_fee_cdf is not None else float(current.get("vip_service_fee_cdf") or 0)
        usd, cdf = linked_client_fees(source_cdf, float(current.get("usd_cdf_rate") or 2880))
        current["vip_service_fee_usd"] = usd
        current["vip_service_fee_cdf"] = cdf
    if data.get("vip_min_withdrawal_usd") is not None:
        value = float(data["vip_min_withdrawal_usd"])
        if not 1 <= value <= 1_000_000:
            raise HTTPException(status_code=400, detail="Le montant minimum VIP doit rester entre 1 et 1 000 000 USD.")
        current["vip_min_withdrawal_usd"] = round_money(value, "USD")
        current["vip_min_withdrawal_cdf"] = round_money(value * float(current.get("usd_cdf_rate") or 2880), "CDF")
    if data.get("pdr_offer_seconds") is not None:
        value = int(data["pdr_offer_seconds"])
        if not 5 <= value <= 120:
            raise HTTPException(status_code=400, detail="Le délai d'acceptation PDR doit rester entre 5 et 120 secondes.")
        current["pdr_offer_seconds"] = value
    if data.get("app_version") is not None:
        value = str(data["app_version"]).strip()
        if not value:
            raise HTTPException(status_code=400, detail="Indiquez le numéro de version de l’application.")
        current["app_version"] = value
    if data.get("app_min_version") is not None:
        value = str(data["app_min_version"]).strip()
        if not value:
            raise HTTPException(status_code=400, detail="Indiquez la version minimale acceptée.")
        current["app_min_version"] = value
    if data.get("app_download_url") is not None:
        value = str(data["app_download_url"]).strip()
        if value and not (value.startswith("https://") or value.startswith("http://")):
            raise HTTPException(status_code=400, detail="Le lien de téléchargement doit commencer par http:// ou https://.")
        current["app_download_url"] = value
    if data.get("app_update_message") is not None:
        current["app_update_message"] = str(data["app_update_message"]).strip() or APP_SETTING_DEFAULTS["app_update_message"]
    if data.get("commission_ranges") is not None:
        ranges = validate_commission_ranges(parse_commission_ranges(data["commission_ranges"]))
        if not ranges:
            raise HTTPException(status_code=400, detail="Ajoutez au moins une plage de commission.")
        _upsert_setting(db, "commission_ranges", dumps_ranges(ranges))
    for key in (
        "pdr_min_balance_cdf",
        "token_minutes",
        "usd_cdf_rate",
        "search_radius_m",
        "pdr_offer_seconds",
        "client_service_fee_usd",
        "client_service_fee_cdf",
        "vip_service_fee_usd",
        "vip_service_fee_cdf",
        "vip_min_withdrawal_usd",
        "app_version",
        "app_min_version",
        "app_download_url",
        "app_update_message",
    ):
        if key in current:
            _upsert_setting(db, key, str(current[key]))
    for key in SERVICE_FLAGS:
        if data.get(key) is not None:
            enabled = bool(data[key])
            current[key] = enabled
            _upsert_setting(db, key, "1" if enabled else "0")
    # Commit puis invalidation : un GET concurrent ne doit pas recacher l’ancien état.
    db.commit()
    invalidate_settings_cache()
    return settings_payload(db)


def _delta(current: float, previous: float) -> float | None:
    if previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)


def _fee_cdf(fee: float, currency: str, rate: float) -> float:
    value = float(fee or 0)
    if currency == "CDF":
        return value
    return value * float(rate)


def _service_fee_rows(db: Session, window_start: str) -> list[dict]:
    rows: list[dict] = []
    for op in db.query(Operation).filter(Operation.created_at >= window_start, Operation.status == "completed").all():
        rows.append({
            "date": (op.created_at or "")[:10],
            "created_at": op.created_at or "",
            "type": op.type,
            "currency": op.currency,
            "network": op.network,
            "fee": float(op.fees or 0),
        })
    for op in db.query(VipOperation).filter(VipOperation.created_at >= window_start, VipOperation.status == "completed").all():
        rows.append({
            "date": (op.created_at or "")[:10],
            "created_at": op.created_at or "",
            "type": op.type,
            "currency": op.currency,
            "network": op.network,
            "fee": float(op.service_fee or 0),
        })
    return rows


def dashboard(db: Session) -> dict:
    cached = redis_cache.get_json(redis_cache.KEY_ADMIN_DASHBOARD)
    if isinstance(cached, dict) and cached.get("fees_completed") is True:
        return cached

    from sqlalchemy import case, func

    now = datetime.now(KINSHASA)
    recent_start = (now - timedelta(days=15)).isoformat()
    previous_start = (now - timedelta(days=30)).isoformat()
    accepted_states = ("accepted", "payment_pending", "payment_confirmed", "cash_delivered", "completed")

    users = db.query(func.count(User.id)).scalar() or 0
    active_pdr = db.query(func.count(Pdr.id)).filter(Pdr.status == "active", Pdr.is_open.is_(True)).scalar() or 0
    row = db.query(
        func.count(Operation.id),
        func.sum(case((Operation.type == "withdrawal", 1), else_=0)),
        func.sum(case((Operation.type == "deposit", 1), else_=0)),
        func.sum(case((Operation.status == "pending", 1), else_=0)),
        func.sum(case((Operation.status == "refused", 1), else_=0)),
        func.sum(case((Operation.status == "completed", 1), else_=0)),
        func.sum(case((Operation.status.in_(accepted_states), 1), else_=0)),
        func.sum(case((Operation.created_at >= recent_start, 1), else_=0)),
        func.sum(case((and_(Operation.created_at >= previous_start, Operation.created_at < recent_start), 1), else_=0)),
        func.sum(case((and_(Operation.type == "withdrawal", Operation.created_at >= recent_start), 1), else_=0)),
        func.sum(case((and_(Operation.type == "withdrawal", Operation.created_at >= previous_start, Operation.created_at < recent_start), 1), else_=0)),
        func.sum(case((and_(Operation.type == "deposit", Operation.created_at >= recent_start), 1), else_=0)),
        func.sum(case((and_(Operation.type == "deposit", Operation.created_at >= previous_start, Operation.created_at < recent_start), 1), else_=0)),
    ).one()

    (
        total,
        withdrawals,
        deposits,
        pending,
        refused,
        completed,
        positives,
        recent_total,
        prev_total,
        recent_withdrawals,
        prev_withdrawals,
        recent_deposits,
        prev_deposits,
    ) = [int(value or 0) for value in row]
    del withdrawals, deposits, recent_withdrawals, prev_withdrawals, recent_deposits, prev_deposits
    cfg = settings_payload(db)
    usd_rate = float(cfg["usd_cdf_rate"])
    fee_rows = _service_fee_rows(db, "1970-01-01")
    withdrawal_fees = 0.0
    deposit_fees = 0.0
    recent_withdrawal_fees = 0.0
    prev_withdrawal_fees = 0.0
    recent_deposit_fees = 0.0
    prev_deposit_fees = 0.0
    for row_fee in fee_rows:
        amount = _fee_cdf(row_fee["fee"], row_fee["currency"], usd_rate)
        created = row_fee["created_at"]
        if row_fee["type"] == "withdrawal":
            withdrawal_fees += amount
            if created >= recent_start:
                recent_withdrawal_fees += amount
            elif created >= previous_start:
                prev_withdrawal_fees += amount
        else:
            deposit_fees += amount
            if created >= recent_start:
                recent_deposit_fees += amount
            elif created >= previous_start:
                prev_deposit_fees += amount
    rate = round(positives / (positives + refused) * 100, 1) if positives or refused else 0
    payload = {
        "users": {"label": "Utilisateurs", "value": int(users), "delta": None},
        "active_pdr": {"label": "PDR actifs", "value": int(active_pdr), "delta": None},
        "transactions": {"label": "Transactions", "value": total, "delta": _delta(recent_total, prev_total)},
        "withdrawal_fees": {
            "label": "Frais retraits",
            "value": round_money(withdrawal_fees, "CDF"),
            "currency": "CDF",
            "delta": _delta(recent_withdrawal_fees, prev_withdrawal_fees),
        },
        "deposit_fees": {
            "label": "Frais dépôts",
            "value": round_money(deposit_fees, "CDF"),
            "currency": "CDF",
            "delta": _delta(recent_deposit_fees, prev_deposit_fees),
        },
        "pending": {"label": "Demandes en attente", "value": pending, "delta": None},
        "refused": {"label": "Demandes refusées", "value": refused, "delta": None},
        "completed": {"label": "Transactions terminées", "value": completed, "delta": None},
        "acceptance_rate": rate,
        "banner": cfg["banner"],
        "fees_completed": True,
    }
    redis_cache.set_json(redis_cache.KEY_ADMIN_DASHBOARD, payload, ttl=20)
    return payload


def _parse_day(value: str | None, fallback):
    if not value:
        return fallback
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Date invalide (AAAA-MM-JJ).") from exc


def charts(
    db: Session,
    date_from: str | None = None,
    date_to: str | None = None,
    network: str | None = None,
) -> dict:
    cfg = settings_payload(db)
    rate = float(cfg["usd_cdf_rate"])
    today = datetime.now(KINSHASA).date()
    start = _parse_day(date_from, today - timedelta(days=29))
    end = _parse_day(date_to, today)
    if end < start:
        raise HTTPException(status_code=400, detail="La date de fin doit être postérieure à la date de début.")
    network_key = (network or "").strip().lower() or None
    if network_key and network_key not in NETWORKS:
        raise HTTPException(status_code=400, detail="Opérateur Mobile Money inconnu.")
    span = (end - start).days
    if span > 180:
        raise HTTPException(status_code=400, detail="La période du graphique des frais est limitée à 180 jours.")

    cache_key = redis_cache.charts_cache_key(start.isoformat(), end.isoformat(), network_key)
    cached = redis_cache.get_json(cache_key)
    if isinstance(cached, dict) and cached.get("fees_completed") is True and "pdr_daily" in cached:
        return cached

    window_start = min(today - timedelta(days=29), start).isoformat()
    ops = (
        db.query(Operation)
        .filter(Operation.created_at >= window_start)
        .all()
    )
    fee_rows = _service_fee_rows(db, window_start)
    fees_by_day: dict[str, list[dict]] = defaultdict(list)
    for row in fee_rows:
        fees_by_day[row["date"]].append(row)

    days = [(today - timedelta(days=offset)) for offset in range(29, -1, -1)]
    daily = []
    for day in days:
        key = day.isoformat()
        totals = {
            "CDF": {"withdrawals": 0.0, "deposits": 0.0},
            "USD": {"withdrawals": 0.0, "deposits": 0.0},
        }
        for row in fees_by_day.get(key, []):
            if row["currency"] not in totals:
                continue
            field = "withdrawals" if row["type"] == "withdrawal" else "deposits"
            totals[row["currency"]][field] += row["fee"]
        daily.append({
            "date": key,
            "cdf": {name: round_money(value, "CDF") for name, value in totals["CDF"].items()},
            "usd": {name: round_money(value, "USD") for name, value in totals["USD"].items()},
        })

    operators: dict[str, int] = defaultdict(int)
    currencies: dict[str, int] = defaultdict(int)
    ranking: dict[int, dict] = {}
    accepted_states = {"accepted", "payment_pending", "payment_confirmed", "cash_delivered", "completed"}
    positives = 0
    refused = 0
    for op in ops:
        operators[op.network] += 1
        currencies[op.currency] += 1
        if op.status in accepted_states:
            positives += 1
        elif op.status == "refused":
            refused += 1
        if op.status not in {"refused", "cancelled", "expired", "pending"}:
            bucket = ranking.setdefault(op.pdr_id, {"pdr_id": op.pdr_id, "name": op.pdr_name, "count": 0})
            bucket["count"] += 1
    operator_rows = [
        {"network": key, "label": network_label(key), "count": value}
        for key, value in sorted(operators.items(), key=lambda item: -item[1])
    ]
    top = sorted(ranking.values(), key=lambda item: -item["count"])[:5]

    by_day: dict[str, list[Operation]] = defaultdict(list)
    for op in ops:
        by_day[op.created_at[:10]].append(op)

    ranges = validate_commission_ranges(
        parse_commission_ranges(
            [
                {
                    "min_usd": row["min_usd"],
                    "max_usd": row["max_usd"],
                    "cut_usd": row["cut_usd"],
                    "transaction_type": row.get("transaction_type", "withdrawal"),
                }
                for row in (cfg.get("commission_ranges") or [])
            ]
        )
    )

    pdr_days = [start + timedelta(days=offset) for offset in range(span + 1)]
    pdr_daily = []
    for day in pdr_days:
        key = day.isoformat()
        withdrawal_cuts = 0.0
        deposit_cuts = 0.0
        count = 0
        for op in by_day.get(key, []):
            if not op.pdr_id or not is_pdr_success(op):
                continue
            if network_key and op.network != network_key:
                continue
            try:
                if op.type == "withdrawal":
                    withdrawal_cuts += commission_cut_cdf(
                        ranges,
                        op.amount,
                        op.currency,
                        rate,
                        transaction_type="withdrawal",
                    )
                else:
                    deposit_cuts += commission_cut_cdf(
                        ranges,
                        op.amount,
                        op.currency,
                        rate,
                        transaction_type="deposit",
                    )
            except Exception:
                pass
            count += 1
        pdr_daily.append({
            "date": key,
            "withdrawals": round_money(withdrawal_cuts, "CDF"),
            "cuts": round_money(withdrawal_cuts, "CDF"),
            "deposits": round_money(deposit_cuts, "CDF"),
            "total": round_money(withdrawal_cuts + deposit_cuts, "CDF"),
            "count": count,
        })

    payload = {
        "daily": daily,
        "pdr_daily": pdr_daily,
        "fees_completed": True,
        "pdr_filters": {
            "date_from": start.isoformat(),
            "date_to": end.isoformat(),
            "network": network_key,
        },
        "operators": operator_rows,
        "currencies": [{"currency": key, "count": value} for key, value in currencies.items()],
        "acceptance": {"accepted": positives, "refused": refused},
        "top_pdrs": top,
        "usd_cdf_rate": rate,
    }
    redis_cache.set_json(cache_key, payload, ttl=30)
    return payload


def reports(db: Session, date_from: str | None, date_to: str | None, network: str | None = None) -> dict:
    cfg = settings_payload(db)
    rate = float(cfg["usd_cdf_rate"])
    network_key = (network or "").strip().lower() or None
    if network_key and network_key not in NETWORKS:
        raise HTTPException(status_code=400, detail="Opérateur Mobile Money inconnu.")
    query = db.query(Operation)
    if date_from:
        query = query.filter(Operation.created_at >= date_from)
    if date_to:
        query = query.filter(Operation.created_at <= f"{date_to}T23:59:59.999999")
    if network_key:
        query = query.filter(Operation.network == network_key)
    selected = query.all()

    def bucket(key_fn):
        grouped: dict[str, dict] = {}
        for op in selected:
            key = key_fn(op) or "—"
            row = grouped.setdefault(key, {"key": key, "count": 0, "usd": 0.0, "cdf": 0.0, "cdf_equiv": 0.0})
            row["count"] += 1
            cdf_equiv = amount_cdf(op, rate)
            row["cdf_equiv"] += cdf_equiv
            if op.currency == "USD":
                row["usd"] += op.amount
            else:
                row["cdf"] += op.amount
        rows = list(grouped.values())
        for row in rows:
            row["usd"] = round_money(row["usd"], "USD")
            row["cdf"] = round_money(row["cdf"], "CDF")
            row["cdf_equiv"] = round_money(row["cdf_equiv"], "CDF")
        return sorted(rows, key=lambda item: -item["count"])

    success = [op for op in selected if op.pdr_id and is_pdr_success(op)]
    success_volume = round_money(sum(amount_cdf(op, rate) for op in success), "CDF")
    min_balance = float(cfg.get("pdr_min_balance_cdf", 50000))
    return {
        "count": len(selected),
        "by_type": bucket(lambda op: op.type),
        "by_network": bucket(lambda op: network_label(op.network)),
        "by_commune": bucket(lambda op: op.pdr_commune),
        "by_status": bucket(lambda op: op.status),
        "by_pdr": bucket(lambda op: op.pdr_name or f"PDR #{op.pdr_id}"),
        "by_client": bucket(lambda op: op.user_name or f"Client #{op.user_id}"),
        "pdr_success": {
            "count": len(success),
            "volume_cdf": success_volume,
            "min_balance_cdf": round_money(min_balance, "CDF"),
        },
        "usd_cdf_rate": rate,
        "network": network_key,
    }


def list_users(db: Session) -> list[dict]:
    from collections import defaultdict

    from sqlalchemy import func

    users = db.query(User).order_by(User.created_at.desc()).all()
    if not users:
        return []
    user_ids = [user.id for user in users]
    numbers_by_user: dict[int, list] = defaultdict(list)
    for phone in db.query(PhoneNumber).filter(PhoneNumber.user_id.in_(user_ids)).all():
        numbers_by_user[phone.user_id].append(phone)
    counts = dict(
        db.query(Operation.user_id, func.count(Operation.id))
        .filter(Operation.user_id.in_(user_ids))
        .group_by(Operation.user_id)
        .all()
    )
    return [user_dict(user, numbers_by_user.get(user.id, []), int(counts.get(user.id, 0))) for user in users]


def _resolve_network(phone: str, network: str | None) -> str:
    raw = (network or "").strip().lower().replace(" ", "").replace("-", "").replace("_", "")
    aliases = {
        "orange": "orange",
        "orangemoney": "orange",
        "airtel": "airtel",
        "airtelmoney": "airtel",
        "mpesa": "mpesa",
        "m-pesa": "mpesa",
        "vodacom": "mpesa",
        "afrimoney": "afrimoney",
        "afri": "afrimoney",
    }
    chosen = aliases.get(raw) or (network.strip().lower() if network else None)
    if chosen in NETWORKS:
        return chosen
    guessed = detect_network(phone)
    if guessed:
        return guessed
    raise HTTPException(status_code=400, detail="Réseau Mobile Money inconnu (orange, airtel, mpesa, afrimoney).")


def create_user(db: Session, data: dict) -> dict:
    name = (data.get("name") or "").strip()
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Indiquez un nom d’au moins 2 caractères.")
    phone = normalize_phone(data["phone"])
    status = (data.get("status") or "active").strip().lower()
    if status in {"actif", "active"}:
        status = "active"
    elif status in {"suspendu", "suspended", "inactif", "inactive"}:
        status = "suspended"
    if status not in {"active", "suspended"}:
        raise HTTPException(status_code=400, detail="Statut inconnu (actif ou suspendu).")
    if db.query(Pdr).filter(Pdr.phone == phone).first():
        raise HTTPException(status_code=400, detail="Ce numéro appartient déjà à un point de retrait.")
    if db.query(User).filter(User.phone == phone).first() or db.query(PhoneNumber).filter(PhoneNumber.phone == phone).first():
        raise HTTPException(status_code=400, detail="Ce numéro est déjà utilisé.")
    network = _resolve_network(phone, data.get("network"))
    user = User(name=name, phone=phone, status=status, created_at=now_iso())
    db.add(user)
    db.flush()
    db.add(
        PhoneNumber(
            user_id=user.id,
            phone=phone,
            network=network,
            is_primary=True,
            verified=True,
            created_at=now_iso(),
        )
    )
    db.flush()
    numbers = db.query(PhoneNumber).filter(PhoneNumber.user_id == user.id).all()
    return user_dict(user, numbers, 0)


def import_users(db: Session, rows: list[dict]) -> dict:
    created = []
    errors = []
    for index, row in enumerate(rows, start=1):
        try:
            created.append(create_user(db, row))
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
            errors.append({"row": index, "phone": str(row.get("phone") or ""), "name": str(row.get("name") or ""), "error": detail})
        except Exception as exc:  # noqa: BLE001
            errors.append({"row": index, "phone": str(row.get("phone") or ""), "name": str(row.get("name") or ""), "error": str(exc)})
    return {
        "created_count": len(created),
        "error_count": len(errors),
        "created": created,
        "errors": errors,
    }


def list_admins(db: Session) -> list[dict]:
    return [admin_dict(admin) for admin in db.query(AdminUser).order_by(AdminUser.id.asc()).all()]


def create_admin(db: Session, data: dict) -> dict:
    email = data["email"].strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Adresse e-mail invalide.")
    if data["role"] not in {"superadmin", "support"}:
        raise HTTPException(status_code=400, detail="Rôle inconnu.")
    password = data.get("password") or ""
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Le mot de passe doit contenir au moins 8 caractères.")
    if db.query(AdminUser).filter(AdminUser.email == email).first():
        raise HTTPException(status_code=400, detail="Cet e-mail est déjà utilisé.")
    admin = AdminUser(
        name=data["name"].strip(),
        email=email,
        password_hash=hash_password(password),
        role=data["role"],
        status="active",
        created_at=now_iso(),
    )
    db.add(admin)
    db.flush()
    return admin_dict(admin)


def update_admin(db: Session, admin_id: int, data: dict) -> dict:
    admin = db.get(AdminUser, admin_id)
    if not admin:
        raise HTTPException(status_code=404, detail="Administrateur introuvable.")
    if data.get("name"):
        admin.name = data["name"].strip()
    if data.get("role"):
        if data["role"] not in {"superadmin", "support"}:
            raise HTTPException(status_code=400, detail="Rôle inconnu.")
        admin.role = data["role"]
    if data.get("status"):
        if data["status"] not in {"active", "suspended"}:
            raise HTTPException(status_code=400, detail="Statut inconnu.")
        admin.status = data["status"]
    return admin_dict(admin)


_CAROUSEL_AUDIENCES = {"user", "pdr"}
_MAX_IMAGE_CHARS = 1_800_000  # ~1.3 Mo en data URL


def _carousel_dict(slide: CarouselSlide) -> dict:
    return {
        "id": slide.id,
        "audience": slide.audience,
        "title": slide.title or "",
        "body": slide.body or "",
        "image_data": slide.image_data or "",
        "sort_order": int(slide.sort_order or 0),
        "is_active": bool(slide.is_active),
        "created_at": slide.created_at,
        "updated_at": slide.updated_at,
    }


def _normalize_audience(raw: str | None) -> str:
    value = (raw or "").strip().lower()
    if value not in _CAROUSEL_AUDIENCES:
        raise HTTPException(status_code=400, detail="Audience invalide (user ou pdr).")
    return value


def _normalize_image(raw: str | None, *, sort_order: int = 0, fallback: bool = False) -> str:
    from shared.carousel_defaults import default_image_for_order

    value = (raw or "").strip()
    if not value:
        return default_image_for_order(sort_order) if fallback else ""
    if len(value) > _MAX_IMAGE_CHARS:
        raise HTTPException(status_code=400, detail="Image trop lourde (max ~1,3 Mo).")
    if value.startswith("https://") or value.startswith("http://") or value.startswith("data:image/"):
        return value
    raise HTTPException(status_code=400, detail="Image : URL http(s) ou data URL image uniquement.")


def _insert_default_slides(db: Session, audience: str) -> list[CarouselSlide]:
    from shared.carousel_defaults import defaults_for_audience

    now = now_iso()
    created: list[CarouselSlide] = []
    for item in defaults_for_audience(audience):
        slide = CarouselSlide(
            audience=item["audience"],
            title=item["title"],
            body=item["body"],
            image_data=item["image_data"],
            sort_order=int(item["sort_order"]),
            is_active=bool(item.get("is_active", True)),
            created_at=now,
            updated_at=now,
        )
        db.add(slide)
        created.append(slide)
    db.flush()
    return created


_CAROUSEL_DEFAULTS_VERSION = "brand-v3"


def ensure_default_carousel_slides(db: Session | None = None) -> dict:
    """Crée / aligne les 3 slides client + 3 slides PDR sur la charte Fast-Cash."""
    owns = db is None
    session = db or SessionLocal()
    try:
        from shared.models import Setting

        version_row = session.get(Setting, "carousel_defaults_version")
        current = (version_row.value if version_row else "") or ""
        inserted = {"user": 0, "pdr": 0}
        # Une seule migration automatique vers les visuels charte (brand-v2).
        if current != _CAROUSEL_DEFAULTS_VERSION:
            for audience in ("user", "pdr"):
                session.query(CarouselSlide).filter(CarouselSlide.audience == audience).delete(synchronize_session=False)
                rows = _insert_default_slides(session, audience)
                inserted[audience] = len(rows)
            if version_row is None:
                session.add(Setting(key="carousel_defaults_version", value=_CAROUSEL_DEFAULTS_VERSION))
            else:
                version_row.value = _CAROUSEL_DEFAULTS_VERSION
        else:
            for audience in ("user", "pdr"):
                count = session.query(CarouselSlide).filter(CarouselSlide.audience == audience).count()
                if count == 0:
                    rows = _insert_default_slides(session, audience)
                    inserted[audience] = len(rows)
        if owns:
            session.commit()
        else:
            session.flush()
        return {"ok": True, "inserted": inserted, "version": _CAROUSEL_DEFAULTS_VERSION}
    except Exception:
        if owns:
            session.rollback()
        raise
    finally:
        if owns:
            session.close()


def list_carousel_slides(db: Session, *, audience: str | None = None, active_only: bool = False) -> list[dict]:
    ensure_default_carousel_slides(db)
    query = db.query(CarouselSlide)
    if audience:
        query = query.filter(CarouselSlide.audience == _normalize_audience(audience))
    if active_only:
        query = query.filter(CarouselSlide.is_active.is_(True))
    rows = query.order_by(CarouselSlide.audience.asc(), CarouselSlide.sort_order.asc(), CarouselSlide.id.asc()).all()
    return [_carousel_dict(row) for row in rows]


def create_carousel_slide(db: Session, data: dict) -> dict:
    audience = _normalize_audience(data.get("audience"))
    now = now_iso()
    sort_order = int(data.get("sort_order") or 0)
    slide = CarouselSlide(
        audience=audience,
        title=(data.get("title") or "").strip()[:160],
        body=(data.get("body") or "").strip(),
        image_data=_normalize_image(data.get("image_data"), sort_order=sort_order, fallback=True),
        sort_order=sort_order,
        is_active=bool(data.get("is_active", True)),
        created_at=now,
        updated_at=now,
    )
    if not slide.title and not slide.body and not slide.image_data:
        raise HTTPException(status_code=400, detail="Ajoutez au moins un titre, un texte ou une image.")
    db.add(slide)
    db.flush()
    return _carousel_dict(slide)


def update_carousel_slide(db: Session, slide_id: int, data: dict) -> dict:
    slide = db.get(CarouselSlide, slide_id)
    if not slide:
        raise HTTPException(status_code=404, detail="Slide introuvable.")
    if data.get("audience") is not None:
        slide.audience = _normalize_audience(data.get("audience"))
    if data.get("title") is not None:
        slide.title = (data.get("title") or "").strip()[:160]
    if data.get("body") is not None:
        slide.body = (data.get("body") or "").strip()
    if data.get("sort_order") is not None:
        slide.sort_order = int(data.get("sort_order") or 0)
    if data.get("image_data") is not None:
        slide.image_data = _normalize_image(
            data.get("image_data"),
            sort_order=slide.sort_order,
            fallback=True,
        )
    if data.get("is_active") is not None:
        slide.is_active = bool(data.get("is_active"))
    if not (slide.image_data or "").strip():
        slide.image_data = _normalize_image("", sort_order=slide.sort_order, fallback=True)
    if not slide.title and not slide.body and not slide.image_data:
        raise HTTPException(status_code=400, detail="Ajoutez au moins un titre, un texte ou une image.")
    slide.updated_at = now_iso()
    return _carousel_dict(slide)


def delete_carousel_slide(db: Session, slide_id: int) -> dict:
    slide = db.get(CarouselSlide, slide_id)
    if not slide:
        raise HTTPException(status_code=404, detail="Slide introuvable.")
    db.delete(slide)
    return {"ok": True, "id": slide_id}


def reset_carousel_slides(db: Session, audience: str | None = None) -> list[dict]:
    """Supprime les slides (audience ou toutes) et restaure les 3 par défaut."""
    from shared.models import Setting

    targets = [_normalize_audience(audience)] if audience else ["user", "pdr"]
    for key in targets:
        db.query(CarouselSlide).filter(CarouselSlide.audience == key).delete(synchronize_session=False)
        _insert_default_slides(db, key)
    version_row = db.get(Setting, "carousel_defaults_version")
    if version_row is None:
        db.add(Setting(key="carousel_defaults_version", value=_CAROUSEL_DEFAULTS_VERSION))
    else:
        version_row.value = _CAROUSEL_DEFAULTS_VERSION
    db.flush()
    return list_carousel_slides(db, audience=audience or None, active_only=False)
