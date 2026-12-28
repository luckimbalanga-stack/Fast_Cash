"""Accès typé aux paramètres globaux (noyau partagé — DIP / SRP) + cache Redis/TTL."""

import time
from threading import Lock

from sqlalchemy.orm import Session

from shared.commission_ranges import (
    DEFAULT_COMMISSION_RANGES,
    dumps_ranges,
    parse_commission_ranges,
    ranges_with_display,
    validate_commission_ranges,
)
from shared.models import Setting
from shared import redis_cache
from shared.utils import round_money

APP_SETTING_DEFAULTS = {
    "app_version": "1.0.0",
    "app_min_version": "1.0.0",
    "app_download_url": "",
    "app_update_message": "Une nouvelle version de Fast-Cash est disponible. Téléchargez-la pour continuer.",
    "pdr_offer_seconds": "30",
    "pdr_min_balance_cdf": "50000",
    "client_service_fee_usd": "1",
    "client_service_fee_cdf": "2000",
    "vip_service_fee_usd": "1",
    "vip_service_fee_cdf": "2000",
    "vip_min_withdrawal_usd": "500",
    "service_withdrawal_usd": "1",
    "service_withdrawal_cdf": "1",
    "service_deposit_usd": "1",
    "service_deposit_cdf": "1",
    "service_vip_withdrawal_usd": "1",
    "service_vip_withdrawal_cdf": "1",
    "service_vip_deposit_usd": "1",
    "service_vip_deposit_cdf": "1",
    "commission_ranges": dumps_ranges(DEFAULT_COMMISSION_RANGES),
}

SERVICE_FLAGS = (
    "service_withdrawal_usd",
    "service_withdrawal_cdf",
    "service_deposit_usd",
    "service_deposit_cdf",
    "service_vip_withdrawal_usd",
    "service_vip_withdrawal_cdf",
    "service_vip_deposit_usd",
    "service_vip_deposit_cdf",
)


def setting_enabled(raw: dict, key: str) -> bool:
    value = str(raw.get(key, APP_SETTING_DEFAULTS.get(key, "1"))).strip().lower()
    return value not in {"0", "false", "off", "no"}


def service_flag_key(*, vip: bool, kind: str, currency: str) -> str:
    prefix = "service_vip_" if vip else "service_"
    return f"{prefix}{kind}_{currency.lower()}"


def service_is_enabled(payload: dict, *, vip: bool, kind: str, currency: str) -> bool:
    key = service_flag_key(vip=vip, kind=kind, currency=currency)
    if key in payload:
        value = payload.get(key)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() not in {"0", "false", "off", "no"}
    return True


def vip_min_withdrawal(payload: dict, currency: str) -> float:
    usd = float(payload.get("vip_min_withdrawal_usd") or APP_SETTING_DEFAULTS["vip_min_withdrawal_usd"])
    rate = float(payload.get("usd_cdf_rate") or 0) or 2880.0
    if currency == "USD":
        return round_money(usd, "USD")
    return round_money(usd * rate, "CDF")

def linked_client_fees(fee_cdf: float, rate: float) -> tuple[float, float]:
    """Le frais CDF fait foi ; le frais USD est le même montant converti au taux."""
    fx = float(rate) if rate else 2880.0
    if fx <= 0:
        fx = 2880.0
    cdf = round_money(float(fee_cdf or 0), "CDF")
    usd = round_money(cdf / fx, "USD")
    return usd, cdf


_CACHE_TTL_S = 30
_cache_lock = Lock()
_cache_payload: dict | None = None
_cache_raw: dict[str, str] | None = None
_cache_at = 0.0


def invalidate_settings_cache() -> None:
    global _cache_payload, _cache_raw, _cache_at
    with _cache_lock:
        _cache_payload = None
        _cache_raw = None
        _cache_at = 0.0
    redis_cache.invalidate_settings()
    # Les stats admin dépendent des plages / taux.
    redis_cache.invalidate_admin_stats()


def settings_map(db: Session) -> dict[str, str]:
    global _cache_raw, _cache_at
    now = time.monotonic()
    with _cache_lock:
        if _cache_raw is not None and (now - _cache_at) < _CACHE_TTL_S:
            return dict(_cache_raw)

    cached = redis_cache.get_json(redis_cache.KEY_SETTINGS_MAP)
    if isinstance(cached, dict):
        with _cache_lock:
            _cache_raw = {str(k): str(v) for k, v in cached.items()}
            _cache_at = now
        return dict(_cache_raw)

    raw = {row.key: row.value for row in db.query(Setting).all()}
    redis_cache.set_json(redis_cache.KEY_SETTINGS_MAP, raw, ttl=_CACHE_TTL_S)
    with _cache_lock:
        _cache_raw = dict(raw)
        _cache_at = now
    return raw


def upsert_setting(db: Session, key: str, value: str) -> None:
    row = db.get(Setting, key)
    if not row:
        db.add(Setting(key=key, value=value))
    else:
        row.value = value
    invalidate_settings_cache()


def live_controls(db: Session) -> dict:
    """Lit les drapeaux de service et le minimum VIP sans cache inter-processus."""
    raw = {row.key: row.value for row in db.query(Setting).all()}
    rate = float(raw.get("usd_cdf_rate", "2880") or 2880)
    min_usd = round_money(
        float(raw.get("vip_min_withdrawal_usd", APP_SETTING_DEFAULTS["vip_min_withdrawal_usd"])),
        "USD",
    )
    payload = {
        "usd_cdf_rate": rate,
        "vip_min_withdrawal_usd": min_usd,
        "vip_min_withdrawal_cdf": round_money(min_usd * rate, "CDF"),
    }
    for key in SERVICE_FLAGS:
        payload[key] = setting_enabled(raw, key)
    return payload


def settings_payload(db: Session) -> dict:
    global _cache_payload, _cache_at
    now = time.monotonic()
    with _cache_lock:
        if _cache_payload is not None and (now - _cache_at) < _CACHE_TTL_S:
            return dict(_cache_payload)

    cached = redis_cache.get_json(redis_cache.KEY_SETTINGS_PAYLOAD)
    if (
        isinstance(cached, dict)
        and "pdr_min_balance_cdf" in cached
        and "client_service_fee_usd" in cached
        and "vip_service_fee_cdf" in cached
        and "vip_min_withdrawal_usd" in cached
        and "service_withdrawal_usd" in cached
    ):
        with _cache_lock:
            _cache_payload = dict(cached)
            _cache_at = now
        return dict(cached)

    raw = settings_map(db)
    rate = float(raw.get("usd_cdf_rate", "2880"))
    ranges_raw = raw.get("commission_ranges", APP_SETTING_DEFAULTS["commission_ranges"])
    try:
        ranges = validate_commission_ranges(parse_commission_ranges(ranges_raw))
    except Exception:
        ranges = list(DEFAULT_COMMISSION_RANGES)
    if not ranges:
        ranges = list(DEFAULT_COMMISSION_RANGES)
    fee_usd, fee_cdf = linked_client_fees(
        float(raw.get("client_service_fee_cdf", APP_SETTING_DEFAULTS["client_service_fee_cdf"])),
        rate,
    )
    vip_usd, vip_cdf = linked_client_fees(
        float(raw.get("vip_service_fee_cdf", APP_SETTING_DEFAULTS["vip_service_fee_cdf"])),
        rate,
    )
    payload = {
        "fee_percent": 0.0,
        "client_service_fee_usd": fee_usd,
        "client_service_fee_cdf": fee_cdf,
        "vip_service_fee_usd": vip_usd,
        "vip_service_fee_cdf": vip_cdf,
        "vip_min_withdrawal_usd": round_money(
            float(raw.get("vip_min_withdrawal_usd", APP_SETTING_DEFAULTS["vip_min_withdrawal_usd"])),
            "USD",
        ),
        "vip_min_withdrawal_cdf": round_money(
            float(raw.get("vip_min_withdrawal_usd", APP_SETTING_DEFAULTS["vip_min_withdrawal_usd"])) * rate,
            "CDF",
        ),
        "pdr_min_balance_cdf": float(
            raw.get("pdr_min_balance_cdf", APP_SETTING_DEFAULTS["pdr_min_balance_cdf"])
        ),
        "token_minutes": int(float(raw.get("token_minutes", "30"))),
        "usd_cdf_rate": rate,
        "search_radius_m": int(float(raw.get("search_radius_m", "1000"))),
        "pdr_offer_seconds": int(float(raw.get("pdr_offer_seconds", APP_SETTING_DEFAULTS.get("pdr_offer_seconds", "30")))),
        "banner": raw.get("banner", ""),
        "app_version": raw.get("app_version", APP_SETTING_DEFAULTS["app_version"]),
        "app_min_version": raw.get("app_min_version", APP_SETTING_DEFAULTS["app_min_version"]),
        "app_download_url": raw.get("app_download_url", APP_SETTING_DEFAULTS["app_download_url"]),
        "app_update_message": raw.get("app_update_message", APP_SETTING_DEFAULTS["app_update_message"]),
        "commission_ranges": ranges_with_display(ranges, rate),
    }
    for key in SERVICE_FLAGS:
        payload[key] = setting_enabled(raw, key)
    redis_cache.set_json(redis_cache.KEY_SETTINGS_PAYLOAD, payload, ttl=_CACHE_TTL_S)
    with _cache_lock:
        _cache_payload = dict(payload)
        _cache_at = now
    return payload
