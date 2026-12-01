"""Paiement PDR via agrégateur SerdiPay (Mobile Money → compte bancaire).

Le PDR choisit son opérateur MM, le montant et le PIN. SerdiPay crédite
le compte bancaire Fast-Cash ; en cas de succès, le montant est ajouté
au solde CDF du point.

Branche réelle (API keys / webhooks) à brancher ici sans changer le flux mobile.
"""

from __future__ import annotations

import os
import secrets


OPERATORS = {
    "orange": "Orange Money",
    "airtel": "Airtel Money",
    "mpesa": "M-Pesa",
    "afrimoney": "AfriMoney",
}


def collect_to_bank(
    *,
    network: str,
    amount_cdf: float,
    pin: str,
    pdr_id: int,
    pdr_phone: str | None = None,
) -> dict:
    """Débite le Mobile Money du PDR et crédite le compte bancaire via SerdiPay.

    Mode actuel : simulation locale.
    - PIN ``0000`` → échec
    - sinon → succès
    Activez le vrai connecteur avec ``SERDIPAY_MODE=live`` + clés d’API.
    """
    if network not in OPERATORS:
        return {
            "ok": False,
            "provider": "serdipay",
            "network": network,
            "amount_cdf": amount_cdf,
            "message": "Opérateur Mobile Money inconnu.",
        }
    cleaned = (pin or "").strip()
    if len(cleaned) < 4 or not cleaned.isdigit():
        return {
            "ok": False,
            "provider": "serdipay",
            "network": network,
            "amount_cdf": amount_cdf,
            "message": "Saisissez un code PIN Mobile Money valide (4 à 6 chiffres).",
        }

    mode = (os.environ.get("SERDIPAY_MODE") or "console").strip().lower()
    reference = f"SP-{secrets.token_hex(5).upper()}"
    bank_account = (os.environ.get("SERDIPAY_BANK_ACCOUNT") or "FASTCASH-BANK").strip()

    # Live : brancher ici l’API SerdiPay (collect MM → settlement bancaire).
    if mode == "live":
        # Placeholder : tant que le connecteur n’est pas branché, on refuse.
        return {
            "ok": False,
            "provider": "serdipay",
            "mode": mode,
            "network": network,
            "network_label": OPERATORS[network],
            "amount_cdf": amount_cdf,
            "reference": reference,
            "bank_account": bank_account,
            "pdr_id": pdr_id,
            "pdr_phone": pdr_phone,
            "message": "SerdiPay live non configuré. Contactez l’administration.",
        }

    if cleaned == "0000":
        print(
            f"SerdiPay — échec collect {reference} PDR#{pdr_id} {OPERATORS[network]} {amount_cdf:g} CDF → {bank_account}",
            flush=True,
        )
        return {
            "ok": False,
            "provider": "serdipay",
            "mode": mode,
            "network": network,
            "network_label": OPERATORS[network],
            "amount_cdf": amount_cdf,
            "reference": reference,
            "bank_account": bank_account,
            "message": "Paiement SerdiPay refusé. Aucun montant n’a été ajouté à votre solde.",
        }

    print(
        f"SerdiPay — succès collect {reference} PDR#{pdr_id} {OPERATORS[network]} "
        f"{amount_cdf:g} CDF → compte bancaire {bank_account}",
        flush=True,
    )
    return {
        "ok": True,
        "provider": "serdipay",
        "mode": mode,
        "network": network,
        "network_label": OPERATORS[network],
        "amount_cdf": amount_cdf,
        "reference": reference,
        "bank_account": bank_account,
        "message": f"Paiement SerdiPay réussi : +{amount_cdf:g} CDF ajoutés à votre solde.",
    }
