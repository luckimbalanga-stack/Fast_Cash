"""Accès Firestore compatible avec les IDs entiers Fast-Cash.

Collections miroir des tables SQLAlchemy :
  users, phone_numbers, otp_challenges, pdrs, ratings, operations,
  timeline_events, notifications, settings, admins, _counters, _meta
"""

from __future__ import annotations

from typing import Any

from shared.firebase_app import get_firestore_client


COLLECTIONS = (
    "users",
    "phone_numbers",
    "otp_challenges",
    "pdrs",
    "ratings",
    "operations",
    "timeline_events",
    "notifications",
    "settings",
    "admins",
)


def _db():
    return get_firestore_client()


def next_id(collection: str) -> int:
    """Incrémente un compteur atomique et renvoie le nouvel ID entier."""
    from google.cloud.firestore_v1 import transactional

    client = _db()
    counter_ref = client.collection("_counters").document(collection)

    @transactional
    def _bump(transaction):
        snap = counter_ref.get(transaction=transaction)
        current = int((snap.to_dict() or {}).get("value") or 0) if snap.exists else 0
        nxt = current + 1
        transaction.set(counter_ref, {"value": nxt}, merge=True)
        return nxt

    return int(_bump(client.transaction()))


def set_counter(collection: str, value: int) -> None:
    _db().collection("_counters").document(collection).set({"value": int(value)}, merge=True)


def doc_ref(collection: str, doc_id: int | str):
    return _db().collection(collection).document(str(doc_id))


def get_doc(collection: str, doc_id: int | str) -> dict[str, Any] | None:
    snap = doc_ref(collection, doc_id).get()
    if not snap.exists:
        return None
    data = snap.to_dict() or {}
    data.setdefault("id", _coerce_id(snap.id, data))
    return data


def _coerce_id(snap_id: str, data: dict[str, Any]) -> int | str:
    if "id" in data:
        return data["id"]
    try:
        return int(snap_id)
    except ValueError:
        return snap_id


def upsert_doc(collection: str, doc_id: int | str, payload: dict[str, Any]) -> dict[str, Any]:
    body = {k: v for k, v in payload.items() if k != "id"}
    body["id"] = int(doc_id) if str(doc_id).isdigit() else doc_id
    doc_ref(collection, doc_id).set(body, merge=True)
    return get_doc(collection, doc_id) or body


def create_doc(collection: str, payload: dict[str, Any], *, doc_id: int | None = None) -> dict[str, Any]:
    new_id = doc_id if doc_id is not None else next_id(collection)
    return upsert_doc(collection, new_id, payload)


def delete_doc(collection: str, doc_id: int | str) -> None:
    doc_ref(collection, doc_id).delete()


def query_docs(
    collection: str,
    *,
    filters: list[tuple[str, str, Any]] | None = None,
    order_by: str | None = None,
    descending: bool = False,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    from google.cloud.firestore import Query

    ref: Any = _db().collection(collection)
    for field, op, value in filters or []:
        ref = ref.where(field, op, value)
    if order_by:
        direction = Query.DESCENDING if descending else Query.ASCENDING
        ref = ref.order_by(order_by, direction=direction)
    if limit is not None:
        ref = ref.limit(limit)
    rows: list[dict[str, Any]] = []
    for snap in ref.stream():
        data = snap.to_dict() or {}
        data.setdefault("id", _coerce_id(snap.id, data))
        rows.append(data)
    return rows


def get_setting(key: str, default: str | None = None) -> str | None:
    row = get_doc("settings", key)
    if not row:
        return default
    value = row.get("value")
    return default if value is None else str(value)


def put_setting(key: str, value: str) -> None:
    doc_ref("settings", key).set({"key": key, "value": value}, merge=True)


def ensure_meta() -> None:
    doc_ref("_meta", "health").set(
        {
            "service": "fast-cash",
            "backend": "firestore",
            "ok": True,
        },
        merge=True,
    )


def seed_firestore_if_empty() -> None:
    """Seed minimal si aucune donnée PDR / settings (premier boot production)."""
    ensure_meta()
    existing = list(_db().collection("settings").limit(1).stream())
    if existing:
        return
    from shared.utils import now_iso

    put_setting("pdr_min_balance_cdf", "50000")
    put_setting("token_minutes", "12")
    put_setting("usd_cdf_rate", "2880")
    put_setting("search_radius_m", "18000")
    put_setting("pdr_offer_seconds", "30")
    put_setting("client_service_fee_usd", "1")
    put_setting("client_service_fee_cdf", "2000")
    put_setting("vip_service_fee_usd", "1")
    put_setting("vip_service_fee_cdf", "2000")
    put_setting("vip_min_withdrawal_usd", "500")
    put_setting("service_withdrawal_usd", "1")
    put_setting("service_withdrawal_cdf", "1")
    put_setting("service_deposit_usd", "1")
    put_setting("service_deposit_cdf", "1")
    put_setting("service_vip_withdrawal_usd", "1")
    put_setting("service_vip_withdrawal_cdf", "1")
    put_setting("service_vip_deposit_usd", "1")
    put_setting("service_vip_deposit_cdf", "1")
    put_setting("banner", "")
    put_setting("app_version", "1.0.0")
    put_setting("app_min_version", "1.0.0")
    put_setting("app_download_url", "")
    put_setting("app_update_message", "Une nouvelle version de Fast-Cash est disponible.")
    put_setting(
        "commission_ranges",
        '[{"min_usd":1,"max_usd":10,"cut_usd":0.5,"transaction_type":"withdrawal"}]',
    )
    # Compteurs démarrés à 0
    for name in COLLECTIONS:
        if name == "settings":
            continue
        set_counter(name, 0)
    doc_ref("_meta", "seed").set({"seeded_at": now_iso(), "source": "firestore_boot"}, merge=True)
