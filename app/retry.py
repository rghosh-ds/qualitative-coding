from __future__ import annotations

from typing import Any

from google.cloud import firestore

from app.runs import db, get_run


def reset_run_for_retry(run_id: str, *, params_patch: dict[str, Any] | None = None) -> bool:
    """Reset an existing run document so it can be re-executed."""

    run = get_run(run_id)
    if not run:
        return False

    params = dict(run.get("params", {}) or {})
    if params_patch:
        params.update(params_patch)

    updates: dict[str, Any] = {
        "status": "pending",
        "params": params,
        "artifacts": firestore.DELETE_FIELD,
        "error": firestore.DELETE_FIELD,
        "error_code": firestore.DELETE_FIELD,
        "error_hint": firestore.DELETE_FIELD,
        "started_at": firestore.DELETE_FIELD,
        "finished_at": firestore.DELETE_FIELD,
    }

    db.collection("runs").document(run_id).update(updates)
    return True
