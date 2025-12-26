from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer
from app.auth import get_current_user
from app.firestore import (
    create_project,
    count_user_projects,
    get_user_projects,
)
from app.schemas import ProjectCreate, ProjectOut, RunCreate, RunOut
from app.datasets import list_datasets
from app.schemas import DatasetOut
from app.runs import create_run, list_runs
from fastapi import BackgroundTasks
from app.runs import (
    create_run,
    list_runs,
    mark_run_running,
    execute_run_fake,
)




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


@app.post("/projects/{project_id}/runs", response_model=RunOut)
def create_run_endpoint(
    project_id: str,
    payload: RunCreate,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    run_id = create_run(
        project_id=project_id,
        dataset_id=payload.dataset_id,
        params=payload.params,
    )

    # mark as running immediately
    mark_run_running(run_id)

    # execute in background
    background_tasks.add_task(execute_run_fake, run_id)

    return {
        "id": run_id,
        "dataset_id": payload.dataset_id,
        "status": "running",
        "params": payload.params,
    }


@app.get("/projects/{project_id}/runs", response_model=list[RunOut])
def get_project_runs(
    project_id: str,
    user=Depends(get_current_user),
):
    docs = list_runs(project_id)

    results = []
    for doc in docs:
        data = doc.to_dict()
        results.append({
            "id": doc.id,
            "dataset_id": data["dataset_id"],
            "status": data["status"],
            "params": data.get("params", {}),
        })

    return results

