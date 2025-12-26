from google.cloud import firestore
from datetime import datetime

db = firestore.Client(project="qualitative-coder")


def create_run(project_id: str, dataset_id: str, params: dict):
    doc_ref = db.collection("runs").document()

    doc_ref.set({
        "project_id": project_id,
        "dataset_id": dataset_id,
        "params": params,
        "status": "pending",
        "created_at": firestore.SERVER_TIMESTAMP,
    })

    return doc_ref.id


def list_runs(project_id: str):
    return (
        db.collection("runs")
        .where("project_id", "==", project_id)
        .order_by("created_at", direction=firestore.Query.DESCENDING)
        .stream()
    )


def update_run_status(run_id: str, status: str, extra: dict | None = None):
    updates = {
        "status": status,
    }

    if extra:
        updates.update(extra)

    db.collection("runs").document(run_id).update(updates)
