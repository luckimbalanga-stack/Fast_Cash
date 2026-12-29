"""Contrôleur HTTP du service Administration."""

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from services.admin import services
from services.admin import vip as vip_admin
from services.admin.views import (
    AdminPatch,
    AdminWrite,
    CarouselSlidePatch,
    CarouselSlideWrite,
    SettingsWrite,
    UserImportBody,
    VipAssignBody,
    VipFeesBody,
    VipMinWithdrawalBody,
    VipUserBody,
    VipWithdrawalNumberBody,
)
from shared.utils import parse_bearer
from services.pdr import services as pdr_services
from services.pdr.views import PdrImportBody
from shared.db import get_db, get_db_readonly
from shared.utils import require_roles

router = APIRouter()


def _admin(authorization: str | None) -> None:
    require_roles(authorization, "admin")


@router.get("/admin/dashboard")
def dashboard(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.dashboard(db)


@router.get(
    "/admin/charts",
    summary="Graphiques dashboard",
    description=(
        "`daily` : frais de services des retraits/dépôts terminés, CDF & USD. "
        "`pdr_daily.withdrawals` / `cuts` : coupes commission **retrait** (CDF). "
        "`pdr_daily.deposits` : coupes commission **dépôt** (CDF). Filtre optionnel opérateur / dates."
    ),
    tags=["Admin"],
)
def charts(
    date_from: str | None = None,
    date_to: str | None = None,
    network: str | None = None,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return services.charts(db, date_from, date_to, network)


@router.get("/admin/reports")
def reports(
    date_from: str | None = None,
    date_to: str | None = None,
    network: str | None = None,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return services.reports(db, date_from, date_to, network)


@router.get("/admin/users")
def users(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.list_users(db)


@router.post("/admin/users/import")
def import_users(body: UserImportBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.import_users(db, [row.model_dump() for row in body.users])


@router.post(
    "/admin/pdrs/import",
    summary="Import masse de points de retrait",
    description="Chaque ligne crée un PDR avec mot de passe temporaire 10 chiffres et solde CDF à 0.",
)
def import_pdrs(body: PdrImportBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return pdr_services.import_pdrs(db, [row.model_dump() for row in body.pdrs])


@router.get("/admin/admins")
def admins(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.list_admins(db)


@router.post("/admin/admins")
def create_admin(body: AdminWrite, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.create_admin(db, body.model_dump())


@router.patch("/admin/admins/{admin_id}")
def update_admin(admin_id: int, body: AdminPatch, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.update_admin(db, admin_id, body.model_dump(exclude_unset=True))


@router.get(
    "/settings",
    summary="Lire les paramètres globaux",
    description=(
        "Retourne frais, taux USD/CDF, rayon, délai offre PDR, versions app, et "
        "`commission_ranges` enrichies (équivalents CDF + % coupe vs max de plage)."
    ),
    tags=["Paramètres"],
)
def settings(db: Session = Depends(get_db)):
    return services.settings_payload(db)


@router.put(
    "/settings",
    summary="Mettre à jour les paramètres",
    description=(
        "Mise à jour partielle. Pour `commission_ranges` : au moins une plage, sans chevauchement "
        "(ex. 1–10 puis 11–15). Auth admin requise."
    ),
    tags=["Paramètres"],
)
def update_settings(body: SettingsWrite, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.update_settings(db, body.model_dump(exclude_unset=True))


@router.get(
    "/communication/carousel",
    summary="Carrousel public (app mobile)",
    description="Slides actives pour `audience=user` ou `audience=pdr`.",
    tags=["Communication"],
)
def public_carousel(audience: str = "user", db: Session = Depends(get_db)):
    return services.list_carousel_slides(db, audience=audience, active_only=True)


@router.get(
    "/admin/communication/carousel",
    summary="Tous les slides (admin)",
    tags=["Communication"],
)
def admin_carousel(audience: str | None = None, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.list_carousel_slides(db, audience=audience or None, active_only=False)


@router.post(
    "/admin/communication/carousel",
    summary="Créer un slide",
    tags=["Communication"],
)
def create_carousel(body: CarouselSlideWrite, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.create_carousel_slide(db, body.model_dump())


@router.post(
    "/admin/communication/carousel/reset",
    summary="Réinitialiser les carrousels",
    description="Remet les 3 slides par défaut (client et/ou PDR). Les modifications actuelles sont perdues.",
    tags=["Communication"],
)
def reset_carousel(audience: str | None = None, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.reset_carousel_slides(db, audience=audience or None)


@router.patch(
    "/admin/communication/carousel/{slide_id}",
    summary="Modifier un slide",
    tags=["Communication"],
)
def update_carousel(
    slide_id: int,
    body: CarouselSlidePatch,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return services.update_carousel_slide(db, slide_id, body.model_dump(exclude_unset=True))


@router.delete(
    "/admin/communication/carousel/{slide_id}",
    summary="Supprimer un slide",
    tags=["Communication"],
)
def delete_carousel(slide_id: int, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return services.delete_carousel_slide(db, slide_id)


def _admin_id(authorization: str | None) -> int:
    role, ident = parse_bearer(authorization)
    if role != "admin":
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Cette action n'est pas autorisée pour ce profil.")
    return ident


@router.get("/admin/vip/overview")
def vip_overview(authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _admin(authorization)
    return vip_admin.overview(db)


@router.get("/admin/vip/search")
def vip_search(q: str = "", authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _admin(authorization)
    return vip_admin.search_users(db, q)


@router.get("/admin/vip/clients")
def vip_clients(authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _admin(authorization)
    return vip_admin.list_vip_clients(db)


@router.post("/admin/vip/clients")
def vip_add_client(body: VipUserBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return vip_admin.add_vip_client(db, body.user_id)


@router.delete("/admin/vip/clients/{user_id}")
def vip_remove_client(user_id: int, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_id = _admin_id(authorization)
    return vip_admin.remove_vip_client(db, admin_id, user_id)


@router.get("/admin/vip/deliverers")
def vip_deliverers(authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _admin(authorization)
    return vip_admin.list_deliverers(db)


@router.post("/admin/vip/deliverers")
def vip_add_deliverer(body: VipUserBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return vip_admin.add_deliverer(db, body.user_id)


@router.delete("/admin/vip/deliverers/{user_id}")
def vip_remove_deliverer(user_id: int, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    admin_id = _admin_id(authorization)
    return vip_admin.remove_deliverer(db, admin_id, user_id)


@router.get("/admin/vip/operations")
def vip_operations(
    type: str | None = None,
    status: str | None = None,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db_readonly),
):
    _admin(authorization)
    return vip_admin.list_vip_operations(db, kind=type, status=status)


@router.post("/admin/vip/operations/{operation_id}/assign")
def vip_assign(
    operation_id: int,
    body: VipAssignBody,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return vip_admin.assign(db, operation_id, body.delivery_user_id)


@router.post("/admin/vip/operations/{operation_id}/complete-deposit")
def vip_complete_deposit(
    operation_id: int,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return vip_admin.complete_deposit(db, operation_id)


@router.get("/admin/vip/fees")
def vip_fees(authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _admin(authorization)
    return vip_admin.vip_fees(db)


@router.put("/admin/vip/fees")
def vip_save_fees(body: VipFeesBody, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    _admin(authorization)
    return vip_admin.save_vip_fees(db, body.vip_service_fee_cdf)


@router.put("/admin/vip/min-withdrawal")
def vip_save_min_withdrawal(
    body: VipMinWithdrawalBody,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return vip_admin.save_vip_min_withdrawal(db, body.vip_min_withdrawal_usd)


@router.get("/admin/vip/withdrawal-numbers")
def vip_withdrawal_numbers(authorization: str | None = Header(default=None), db: Session = Depends(get_db_readonly)):
    _admin(authorization)
    return vip_admin.list_withdrawal_numbers(db)


@router.post("/admin/vip/withdrawal-numbers")
def vip_add_withdrawal_number(
    body: VipWithdrawalNumberBody,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return vip_admin.add_withdrawal_number(db, body.network, body.phone, body.account_name)


@router.delete("/admin/vip/withdrawal-numbers/{number_id}")
def vip_remove_withdrawal_number(
    number_id: int,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    _admin(authorization)
    return vip_admin.remove_withdrawal_number(db, number_id)
