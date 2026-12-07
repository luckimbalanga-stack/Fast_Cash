"""Slides de communication par défaut (client + PDR) et images PNG de secours."""

from __future__ import annotations

import base64
import struct
import zlib


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _lerp(a: int, b: int, t: float) -> int:
    return int(a + (b - a) * t)


def _png_gradient(rgb_a: tuple[int, int, int], rgb_b: tuple[int, int, int], width: int = 640, height: int = 320) -> str:
    """PNG dégradé compact en data URL (compatible Flutter MemoryImage)."""
    rows: list[bytes] = []
    for y in range(height):
        ty = y / max(height - 1, 1)
        row = bytearray()
        row.append(0)  # filter none
        for x in range(width):
            tx = x / max(width - 1, 1)
            t = (tx + ty) / 2
            # Légère variation pour un fond moins plat.
            wave = 0.08 * (1 if (x // 48 + y // 48) % 2 == 0 else -1)
            t = min(1.0, max(0.0, t + wave))
            r = _lerp(rgb_a[0], rgb_b[0], t)
            g = _lerp(rgb_a[1], rgb_b[1], t)
            b = _lerp(rgb_a[2], rgb_b[2], t)
            # Bande sombre en bas pour le texte.
            if y > height * 0.55:
                shade = (y - height * 0.55) / (height * 0.45)
                r = _lerp(r, 15, shade * 0.55)
                g = _lerp(g, 23, shade * 0.55)
                b = _lerp(b, 42, shade * 0.55)
            row.extend((r, g, b))
        rows.append(bytes(row))
    raw = b"".join(rows)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(raw, 9))
        + _png_chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


DEFAULT_IMAGES = (
    _png_gradient((255, 138, 61), (255, 106, 0)),
    _png_gradient((15, 23, 42), (30, 58, 95)),
    _png_gradient((255, 106, 0), (194, 65, 12)),
)


def default_image_for_order(sort_order: int = 0) -> str:
    idx = abs(int(sort_order or 0)) % len(DEFAULT_IMAGES)
    return DEFAULT_IMAGES[idx]


# Trois slides par audience — modifiables ; la réinitialisation les restaure.
DEFAULT_CAROUSEL_SLIDES: tuple[dict, ...] = (
    {
        "audience": "user",
        "title": "Bienvenue sur Fast-Cash",
        "body": "Votre argent, votre monnaie, à proximité.",
        "image_data": DEFAULT_IMAGES[0],
        "sort_order": 0,
        "is_active": True,
    },
    {
        "audience": "user",
        "title": "Retrait ou dépôt près de chez vous",
        "body": "Scannez votre zone pour trouver un PDR ouvert et lancer une opération.",
        "image_data": DEFAULT_IMAGES[1],
        "sort_order": 1,
        "is_active": True,
    },
    {
        "audience": "user",
        "title": "Ticket sécurisé",
        "body": "Finalisez au point de retrait avec votre ticket QR, simplement et en toute confiance.",
        "image_data": DEFAULT_IMAGES[2],
        "sort_order": 2,
        "is_active": True,
    },
    {
        "audience": "pdr",
        "title": "Bienvenue PDR",
        "body": "Gérez vos demandes et votre compte depuis l’application Fast-Cash.",
        "image_data": DEFAULT_IMAGES[0],
        "sort_order": 0,
        "is_active": True,
    },
    {
        "audience": "pdr",
        "title": "Compte et disponibilité",
        "body": "Gardez votre compte alimenté pour rester ouvert et recevoir des demandes.",
        "image_data": DEFAULT_IMAGES[1],
        "sort_order": 1,
        "is_active": True,
    },
    {
        "audience": "pdr",
        "title": "Demandes en direct",
        "body": "Acceptez une demande, scannez le ticket client, puis clôturez l’opération.",
        "image_data": DEFAULT_IMAGES[2],
        "sort_order": 2,
        "is_active": True,
    },
)


def defaults_for_audience(audience: str) -> list[dict]:
    key = (audience or "").strip().lower()
    return [dict(item) for item in DEFAULT_CAROUSEL_SLIDES if item["audience"] == key]
