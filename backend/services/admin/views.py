"""Contrats du service Administration (schémas OpenAPI / Swagger)."""

from pydantic import BaseModel, Field


class AdminWrite(BaseModel):
    name: str = Field(min_length=2, description="Nom affiché de l’administrateur")
    email: str = Field(description="E-mail de connexion")
    password: str = Field(min_length=8, max_length=80, description="Mot de passe (8 caractères min.)")
    role: str = Field(default="support", description="Rôle admin : support | admin")


class AdminPatch(BaseModel):
    name: str | None = Field(default=None, description="Nouveau nom")
    role: str | None = Field(default=None, description="Nouveau rôle")
    status: str | None = Field(default=None, description="Statut : active | inactive")


class CommissionRangeWrite(BaseModel):
    """Plage de commission PDR (montants saisis en USD, coupés en CDF via le taux plateforme)."""

    min_usd: float = Field(
        gt=0,
        description="X — montant minimum de l’opération (USD). Inclus.",
        examples=[1],
    )
    max_usd: float = Field(
        gt=0,
        description="Y — montant maximum de l’opération (USD). Inclus. Doit être > min_usd.",
        examples=[10],
    )
    cut_usd: float = Field(
        gt=0,
        description=(
            "Z — commission coupée dans le solde CDF du PDR (USD convertis au taux usd_cdf_rate). "
            "Le % affiché côté admin = cut_usd / max_usd."
        ),
        examples=[0.5],
    )
    transaction_type: str = Field(
        default="withdrawal",
        description="Type d’opération ciblé : withdrawal (retrait, défaut) ou deposit (dépôt).",
        examples=["withdrawal", "deposit"],
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"min_usd": 1, "max_usd": 10, "cut_usd": 0.5, "transaction_type": "withdrawal"},
                {"min_usd": 1, "max_usd": 50, "cut_usd": 0.3, "transaction_type": "deposit"},
            ]
        }
    }


class SettingsWrite(BaseModel):
    """Mise à jour partielle des paramètres globaux. Au moins une plage de commission est obligatoire."""

    pdr_min_balance_cdf: float | None = Field(
        default=None,
        ge=0,
        le=500_000_000,
        description=(
            "Seuil solde CDF minimum d’un PDR. En dessous : fermeture auto, "
            "invisible comme ouvert, impossible de rouvrir tant que le solde est insuffisant."
        ),
    )
    token_minutes: int | None = Field(default=None, ge=5, le=180, description="Validité historique du jeton (minutes).")
    usd_cdf_rate: float | None = Field(
        default=None,
        ge=100,
        le=20000,
        description="Taux indicatif 1 USD → CDF. Sert aussi à convertir les plages de commission.",
    )
    search_radius_m: int | None = Field(default=None, ge=100, le=20000, description="Rayon de recherche / scan de zone (mètres).")
    client_service_fee_usd: float | None = Field(
        default=None,
        ge=0,
        le=10000,
        description="Frais de services clients pour une opération en USD.",
    )
    client_service_fee_cdf: float | None = Field(
        default=None,
        ge=0,
        le=50_000_000,
        description="Frais de services clients pour une opération en CDF.",
    )
    vip_service_fee_usd: float | None = Field(
        default=None,
        ge=0,
        le=10000,
        description="Frais de services VIP convertis en USD.",
    )
    vip_service_fee_cdf: float | None = Field(
        default=None,
        ge=0,
        le=50_000_000,
        description="Frais de services VIP définis en CDF.",
    )
    vip_min_withdrawal_usd: float | None = Field(
        default=None,
        ge=1,
        le=1_000_000,
        description="Montant minimum d’un retrait VIP, en USD. Le minimum CDF est converti au taux.",
    )
    service_withdrawal_usd: bool | None = None
    service_withdrawal_cdf: bool | None = None
    service_deposit_usd: bool | None = None
    service_deposit_cdf: bool | None = None
    service_vip_withdrawal_usd: bool | None = None
    service_vip_withdrawal_cdf: bool | None = None
    service_vip_deposit_usd: bool | None = None
    service_vip_deposit_cdf: bool | None = None
    pdr_offer_seconds: int | None = Field(
        default=None,
        ge=5,
        le=120,
        description="Délai d’acceptation / refus d’une offre pending par le PDR (secondes).",
    )
    app_version: str | None = Field(default=None, description="Version mobile publiée (popup de mise à jour).")
    app_min_version: str | None = Field(default=None, description="Version minimale acceptée (mise à jour forcée).")
    app_download_url: str | None = Field(default=None, description="URL HTTPS de téléchargement de l’APK.")
    app_update_message: str | None = Field(default=None, description="Message affiché dans la popup de mise à jour.")
    commission_ranges: list[CommissionRangeWrite] | None = Field(
        default=None,
        min_length=1,
        description=(
            "Plages de commission PDR (au moins une). Pas de chevauchement : "
            "ex. 1–10 puis 9–15 est refusé ; 11–15 est accepté. "
            "Sur un retrait, le solde CDF du PDR est diminué de Z (converti) au PIN réussi, pas au scan « terminé »."
        ),
    )


class UserImportRow(BaseModel):
    name: str = Field(min_length=2)
    phone: str = Field(description="Numéro mobile RDC (9 chiffres nationaux ou +243…)")
    network: str | None = Field(default=None, description="orange | airtel | mpesa | afrimoney")
    status: str | None = "active"


class UserImportBody(BaseModel):
    users: list[UserImportRow] = Field(min_length=1)


class VipUserBody(BaseModel):
    user_id: int


class VipAssignBody(BaseModel):
    delivery_user_id: int | None = None


class VipFeesBody(BaseModel):
    vip_service_fee_cdf: float = Field(ge=0, le=50_000_000)


class VipMinWithdrawalBody(BaseModel):
    vip_min_withdrawal_usd: float = Field(ge=1, le=1_000_000)


class VipWithdrawalNumberBody(BaseModel):
    network: str = Field(description="orange | airtel | mpesa | afrimoney")
    phone: str
    account_name: str = Field(min_length=2, max_length=120)


class CarouselSlideWrite(BaseModel):
    audience: str = Field(description="user | pdr")
    title: str = Field(default="", max_length=160)
    body: str = Field(default="")
    image_data: str = Field(default="", description="URL https ou data URL (image).")
    sort_order: int = Field(default=0)
    is_active: bool = True


class CarouselSlidePatch(BaseModel):
    audience: str | None = None
    title: str | None = Field(default=None, max_length=160)
    body: str | None = None
    image_data: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None
