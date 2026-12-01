#!/usr/bin/env python3
"""Exporte Postgres/SQLite → Firestore (préparation cutover production).

Usage (depuis ``backend/``) ::

    set DB_BACKEND=firestore
    set GCP_PROJECT=votre-projet
    set GOOGLE_APPLICATION_CREDENTIALS=C:\\path\\service-account.json
    set DATABASE_URL=postgresql://...
    python scripts/migrate_to_firestore.py

Le script lit via SQLAlchemy puis écrit dans Firestore en conservant les IDs.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONPATH", str(ROOT))

from shared.db import SessionLocal, init_database  # noqa: E402
from shared.firebase_app import db_backend, get_firestore_client  # noqa: E402
from shared.firestore_store import COLLECTIONS, ensure_meta, set_counter, upsert_doc  # noqa: E402
from shared import models  # noqa: E402, F401


TABLE_MAP = {
    "users": models.User,
    "phone_numbers": models.PhoneNumber,
    "otp_challenges": models.OtpChallenge,
    "pdrs": models.Pdr,
    "ratings": models.Rating,
    "operations": models.Operation,
    "timeline_events": models.TimelineEvent,
    "notifications": models.Notification,
    "admins": models.AdminUser,
}


def _row_to_dict(row) -> dict:
    data = {}
    for col in row.__table__.columns:
        data[col.name] = getattr(row, col.name)
    return data


def migrate() -> None:
    if db_backend() != "firestore":
        raise SystemExit("Définis DB_BACKEND=firestore avant de lancer la migration.")
    init_database(seed=False)
    ensure_meta()
    get_firestore_client()  # force init
    db = SessionLocal()
    try:
        # Settings (clé string)
        for row in db.query(models.Setting).all():
            upsert_doc("settings", row.key, {"key": row.key, "value": row.value})
        print(f"settings: {db.query(models.Setting).count()} docs")

        for collection, model in TABLE_MAP.items():
            rows = db.query(model).all()
            max_id = 0
            for row in rows:
                payload = _row_to_dict(row)
                doc_id = payload.get("id")
                if doc_id is None:
                    continue
                upsert_doc(collection, int(doc_id), payload)
                max_id = max(max_id, int(doc_id))
            set_counter(collection, max_id)
            print(f"{collection}: {len(rows)} docs (counter={max_id})")
    finally:
        db.close()
    print("Migration terminée. Vérifie la console Firebase → Firestore.")


if __name__ == "__main__":
    migrate()
