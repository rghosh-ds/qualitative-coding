from google.cloud import firestore

PROJECT_ID = "qualitative-coder"

db = firestore.Client(project=PROJECT_ID)


def create_dataset(project_id: str, user_id: str, dataset_id: str, gcs_path: str, name: str | None = None):
    # Use dataset_id as the Firestore document id so later lookups by dataset_id work.
    doc_ref = (
        db.collection("projects")
        .document(project_id)
        .collection("datasets")
        .document(dataset_id)
    )

    doc_ref.set({
        "project_id": project_id,
        "user_id": user_id,
        "gcs_path": gcs_path,
        "name": name,
        "created_at": firestore.SERVER_TIMESTAMP,
    })

    return doc_ref.id


def get_dataset(project_id: str, dataset_id: str):
    doc = (
        db.collection("projects")
        .document(project_id)
        .collection("datasets")
        .document(dataset_id)
        .get()
    )

    if not doc.exists:
        return None

    return doc.to_dict()


def list_datasets(project_id: str, user_id: str | None = None):
    query = (
        db.collection("projects")
        .document(project_id)
        .collection("datasets")
    )

    if user_id is not None:
        query = query.where("user_id", "==", user_id)

    return query.stream()


def delete_dataset(project_id: str, dataset_id: str):
    db.collection("projects").document(project_id).collection("datasets").document(dataset_id).delete()
