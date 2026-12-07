"""Slides de communication par défaut (client + PDR) — charte Fast-Cash."""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

_ASSETS = Path(__file__).resolve().parent / "carousel_assets"


@lru_cache(maxsize=8)
def _asset_data_url(filename: str) -> str:
    path = _ASSETS / filename
    raw = path.read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")


def default_image_for_order(sort_order: int = 0) -> str:
    names = ("proximite.jpg", "kiosk.jpg", "cash.jpg")
    idx = abs(int(sort_order or 0)) % len(names)
    return _asset_data_url(names[idx])


def _default_slides() -> tuple[dict, ...]:
    proximite = _asset_data_url("proximite.jpg")
    kiosk = _asset_data_url("kiosk.jpg")
    cash = _asset_data_url("cash.jpg")
    return (
        {
            "audience": "user",
            "title": "Votre argent, à proximité",
            "body": "Trouvez un PDR ouvert autour de vous et retirez ou déposez en toute confiance.",
            "image_data": proximite,
            "sort_order": 0,
            "is_active": True,
        },
        {
            "audience": "user",
            "title": "Un point de retrait près de chez vous",
            "body": "Des agents Fast-Cash prêts à vous servir rapidement, dans votre quartier.",
            "image_data": kiosk,
            "sort_order": 1,
            "is_active": True,
        },
        {
            "audience": "user",
            "title": "Rapide. Proche. Intégral.",
            "body": "Tout le montant, dans la devise choisie — finalisez avec votre ticket QR au PDR.",
            "image_data": cash,
            "sort_order": 2,
            "is_active": True,
        },
        {
            "audience": "pdr",
            "title": "Votre PDR, au cœur du réseau",
            "body": "Recevez les demandes des clients proches et restez visible sur la carte Fast-Cash.",
            "image_data": proximite,
            "sort_order": 0,
            "is_active": True,
        },
        {
            "audience": "pdr",
            "title": "Accueillez vos clients",
            "body": "Acceptez une demande, scannez le ticket et remettez le cash en toute simplicité.",
            "image_data": kiosk,
            "sort_order": 1,
            "is_active": True,
        },
        {
            "audience": "pdr",
            "title": "Compte toujours prêt",
            "body": "Gardez votre compte alimenté pour rester ouvert et servir plus de clients.",
            "image_data": cash,
            "sort_order": 2,
            "is_active": True,
        },
    )


def defaults_for_audience(audience: str) -> list[dict]:
    key = (audience or "").strip().lower()
    return [dict(item) for item in _default_slides() if item["audience"] == key]
