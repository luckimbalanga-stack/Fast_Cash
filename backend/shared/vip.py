"""Sérialisation des opérations VIP."""

from shared.models import VipOperation
from shared.utils import network_label, round_money


def vip_operation_dict(op: VipOperation, *, hide_token: bool = False) -> dict:
    token = None if hide_token else op.token_code
    return {
        "id": op.id,
        "reference": op.reference,
        "type": op.type,
        "user_id": op.user_id,
        "user_name": op.user_name,
        "phone": op.phone,
        "network": op.network,
        "network_label": network_label(op.network),
        "amount": round_money(op.amount, op.currency),
        "currency": op.currency,
        "status": op.status,
        "delivery_user_id": op.delivery_user_id,
        "delivery_name": op.delivery_name or "",
        "token_code": token,
        "token_status": op.token_status,
        "rating_stars": op.rating_stars,
        "rating_comment": op.rating_comment or "",
        "created_at": op.created_at,
        "updated_at": op.updated_at,
    }
