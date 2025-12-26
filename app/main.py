from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer
from app.auth import get_current_user
from app.firestore import (
    create_project,
    count_user_projects,
    get_user_projects,
)
from app.schemas import ProjectCreate, ProjectOut
from app.datasets import list_datasets
from app.schemas import DatasetOut


security = HTTPBearer()

app = FastAPI(
    title="Qualitative Coder API",
    description="Backend API for qualitative coding"
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/me", dependencies=[Depends(security)])
def me(user=Depends(get_current_user)):
    return user


@app.post("/projects", response_model=ProjectOut)
def create_project_endpoint(
    payload: ProjectCreate,
    user=Depends(get_current_user),
):
    user_id = user["user_id"]

    if count_user_projects(user_id) >= 3:
        raise HTTPException(
            status_code=403,
            detail="Project limit reached (max 3)",
        )

    project_id = create_project(user_id, payload.name)

    return {
        "id": project_id,
        "name": payload.name,
    }


@app.get("/projects", response_model=list[ProjectOut])
def list_projects(user=Depends(get_current_user)):
    user_id = user["user_id"]

    projects = []
    for doc in get_user_projects(user_id):
        data = doc.to_dict()
        projects.append({
            "id": doc.id,
            "name": data["name"],
        })

    return projects


@app.get(
    "/projects/{project_id}/datasets",
    response_model=list[DatasetOut],
)
def get_project_datasets(
    project_id: str,
    user=Depends(get_current_user),
):
    user_id = user["user_id"]

    docs = list_datasets(project_id, user_id)

    results = []
    for doc in docs:
        data = doc.to_dict()
        results.append({
            "id": doc.id,
            "gcs_path": data.get("gcs_path"),
            "num_docs": data.get("num_docs"),
        })

    return results
