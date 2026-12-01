"""Initialisation Firebase Admin (Firestore) pour la production GCP.

Variables d’environnement :
- ``DB_BACKEND=firestore`` pour activer Firestore comme base principale
- ``GCP_PROJECT`` / ``GOOGLE_CLOUD_PROJECT`` : ID projet GCP
- ``GOOGLE_APPLICATION_CREDENTIALS`` : chemin JSON compte de service (local)
  Sur Cloud Run, les credentials ADC sont injectés automatiquement.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any


def db_backend() -> str:
    raw = (os.environ.get("DB_BACKEND") or "postgres").strip().lower()
    if raw in {"firestore", "firebase"}:
        return "firestore"
    if raw in {"sqlite", "local"}:
        return "sqlite"
    return "postgres"


def firebase_configured() -> bool:
    return bool(
        os.environ.get("GCP_PROJECT")
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("FIREBASE_PROJECT_ID")
        or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    )


@lru_cache(maxsize=1)
def get_firebase_app():
    """Retourne l’app Firebase Admin (singleton)."""
    import firebase_admin
    from firebase_admin import credentials

    if firebase_admin._apps:
        return firebase_admin.get_app()

    project_id = (
        os.environ.get("FIREBASE_PROJECT_ID")
        or os.environ.get("GCP_PROJECT")
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or None
    )
    cred_path = (os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or "").strip()
    options: dict[str, Any] = {}
    if project_id:
        options["projectId"] = project_id

    if cred_path and os.path.isfile(cred_path):
        cred = credentials.Certificate(cred_path)
        return firebase_admin.initialize_app(cred, options or None)

    # Cloud Run / GCE : Application Default Credentials
    return firebase_admin.initialize_app(options=options or None)


@lru_cache(maxsize=1)
def get_firestore_client():
    """Client Firestore (base « (default) »)."""
    from firebase_admin import firestore

    get_firebase_app()
    return firestore.client()


def firebase_status() -> dict[str, Any]:
    backend = db_backend()
    if backend != "firestore":
        return {
            "backend": backend,
            "firebase": False,
            "configured": firebase_configured(),
        }
    try:
        client = get_firestore_client()
        # Ping léger : lecture d’un doc système (créé au seed si besoin).
        client.collection("_meta").document("health").get()
        return {
            "backend": "firestore",
            "firebase": True,
            "configured": True,
            "connected": True,
        }
    except Exception as exc:  # noqa: BLE001 — statut santé uniquement
        return {
            "backend": "firestore",
            "firebase": True,
            "configured": firebase_configured(),
            "connected": False,
            "error": str(exc)[:200],
        }
