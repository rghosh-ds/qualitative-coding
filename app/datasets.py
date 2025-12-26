from google.cloud import firestore

db = firestore.Client(project="qualitative-coder")


def register_dataset(
    project_id: str,
    user_id: str,
    gcs_path: str,
    num_docs: int | None = None,
):
    doc_ref = db.collection("datasets").document()

    doc_ref.set({
        "project_id": project_id,
        "user_id": user_id,
        "gcs_path": gcs_path,
        "num_docs": num_docs,
        "created_at": firestore.SERVER_TIMESTAMP,
    })

    return doc_ref.id


def list_datasets(project_id: str, user_id: str):
    return (
        db.collection("datasets")
        .where("project_id", "==", project_id)
        .where("user_id", "==", user_id)
        .stream()
    )


def create_dataset(project_id: str, user_id: str, gcs_path: str):
    doc_ref = db.collection("datasets").document()

    doc_ref.set({
        "project_id": project_id,
        "user_id": user_id,
        "gcs_path": gcs_path,
    })

    return doc_ref.id
