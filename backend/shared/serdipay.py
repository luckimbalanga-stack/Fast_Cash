"""Paiement PDR via agrégateur (simulation PayPal) : Mobile Money → compte bancaire.

Le PDR choisit son opérateur MM (Airtel, Orange, Vodacom/M-Pesa, AfriMoney),
le montant et le PIN. L’agrégateur crédite le compte bancaire Fast-Cash ;
en cas de succès, le montant est ajouté au solde CDF du point.

Branche réelle (API keys / webhooks) à brancher ici sans changer le flux mobile.
Mode actuel : simulation — toute transaction avec PIN valide réussit
(sauf PIN ``0000`` réservé aux tests d’échec).
"""

from __future__ import annotations

import os
import secrets


OPERATORS = {
    "orange": "Orange Money",
    "airtel": "Airtel Money",
    "mpesa": "M-Pesa (Vodacom)",
    "afrimoney": "AfriMoney (Africell)",
}

AGGREGATOR = "paypal"
AGGREGATOR_LABEL = "PayPal"


def collect_to_bank(
    *,
    network: str,
    amount_cdf: float,
    pin: str,
    pdr_id: int,
    pdr_phone: str | None = None,
) -> dict:
    """Débite le Mobile Money du PDR et crédite le compte bancaire via l’agrégateur.

    Mode actuel : simulation locale (toujours succès si PIN valide).
    - PIN ``0000`` → échec (test)
    - sinon → succès
    Activez le vrai connecteur avec ``SERDIPAY_MODE=live`` + clés d’API.
    """
    if network not in OPERATORS:
        return {
            "ok": False,
            "provider": AGGREGATOR,
            "provider_label": AGGREGATOR_LABEL,
            "network": network,
            "amount_cdf": amount_cdf,
            "message": "Opérateur Mobile Money inconnu.",
        }
    cleaned = (pin or "").strip()
    if len(cleaned) < 4 or not cleaned.isdigit():
        return {
            "ok": False,
            "provider": AGGREGATOR,
            "provider_label": AGGREGATOR_LABEL,
            "network": network,
            "amount_cdf": amount_cdf,
            "message": "Saisissez un code PIN Mobile Money valide (4 à 6 chiffres).",
        }

    mode = (os.environ.get("SERDIPAY_MODE") or "console").strip().lower()
    reference = f"PP-{secrets.token_hex(5).upper()}"
    bank_account = (os.environ.get("SERDIPAY_BANK_ACCOUNT") or "FASTCASH-BANK").strip()

    if mode == "live":
        return {
            "ok": False,
            "provider": AGGREGATOR,
            "provider_label": AGGREGATOR_LABEL,
            "mode": mode,
            "network": network,
            "network_label": OPERATORS[network],
            "amount_cdf": amount_cdf,
            "reference": reference,
            "bank_account": bank_account,
            "pdr_id": pdr_id,
            "pdr_phone": pdr_phone,
            "message": "Agrégateur live non configuré. Contactez l’administration.",
        }

    if cleaned == "0000":
        print(
            f"PayPal (sim) — échec collect {reference} PDR#{pdr_id} {OPERATORS[network]} "
            f"{amount_cdf:g} CDF → {bank_account}",
            flush=True,
        )
        return {
            "ok": False,
            "provider": AGGREGATOR,
            "provider_label": AGGREGATOR_LABEL,
            "mode": mode,
            "network": network,
            "network_label": OPERATORS[network],
            "amount_cdf": amount_cdf,
            "reference": reference,
            "bank_account": bank_account,
            "message": "Paiement refusé par l’agrégateur. Aucun montant n’a été ajouté à votre solde.",
        }

    print(
        f"PayPal (sim) — succès collect {reference} PDR#{pdr_id} {OPERATORS[network]} "
        f"{amount_cdf:g} CDF → compte bancaire {bank_account}",
        flush=True,
    )
    return {
        "ok": True,
        "provider": AGGREGATOR,
        "provider_label": AGGREGATOR_LABEL,
        "mode": mode,
        "network": network,
        "network_label": OPERATORS[network],
        "amount_cdf": amount_cdf,
        "reference": reference,
        "bank_account": bank_account,
        "steps": [
            f"Débit {OPERATORS[network]}",
            f"Routage {AGGREGATOR_LABEL}",
            f"Crédit compte bancaire {bank_account}",
            "Crédit solde CDF du point",
        ],
        "message": (
            f"Paiement {AGGREGATOR_LABEL} réussi : +{amount_cdf:g} CDF ajoutés à votre solde "
            f"(simulation — les vraies API seront branchées plus tard)."
        ),
    }
