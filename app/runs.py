from google.cloud import firestore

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
        .stream()
    )


def get_run(run_id: str):
    doc = db.collection("runs").document(run_id).get()
    return doc.to_dict()


def mark_run_failed(run_id: str, error: str, *, code: str | None = None, hint: str | None = None):
    payload = {
        "status": "failed",
        "error": error,
    }
    if code:
        payload["error_code"] = code
    if hint:
        payload["error_hint"] = hint

    db.collection("runs").document(run_id).update(payload)


def update_run_artifacts(run_id: str, artifacts: dict):
    db.collection("runs").document(run_id).update({
        "artifacts": artifacts
    })


def update_run_status(run_id: str, status: str, extra: dict | None = None):
    updates = {
        "status": status,
    }

    if extra:
        updates.update(extra)

    db.collection("runs").document(run_id).update(updates)


def mark_run_running(run_id: str):
    db.collection("runs").document(run_id).update({
        "status": "running",
        "started_at": firestore.SERVER_TIMESTAMP,
    })


def mark_run_completed(run_id: str):
    db.collection("runs").document(run_id).update({
        "status": "completed",
        "finished_at": firestore.SERVER_TIMESTAMP,
    })


import time


def execute_run_fake(run_id: str):
    # pretend work
    time.sleep(2)

    mark_run_completed(run_id)


def delete_run(run_id: str):
    db.collection("runs").document(run_id).delete()
