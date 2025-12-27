from google.cloud import firestore


PROJECT_ID = "qualitative-coder"

db = firestore.Client(project=PROJECT_ID)


def get_user_projects(user_id: str):
    return (
        db.collection("projects")
        .where("user_id", "==", user_id)
        .stream()
    )


def count_user_projects(user_id: str) -> int:
    return sum(1 for _ in get_user_projects(user_id))


def create_project(user_id: str, name: str):
    doc_ref = db.collection("projects").document()

    doc_ref.set({
        "user_id": user_id,
        "name": name,
        "created_at": firestore.SERVER_TIMESTAMP,
    })

    return doc_ref.id


def get_project(project_id: str):
    doc = db.collection("projects").document(project_id).get()
    if not doc.exists:
        return None
    return doc.to_dict()


def delete_project(project_id: str):
    db.collection("projects").document(project_id).delete()


def get_project_doc(project_id: str):
    """Return the Firestore DocumentSnapshot for a project, or None if missing."""
    doc = db.collection("projects").document(project_id).get()
    if not doc.exists:
        return None
    return doc
