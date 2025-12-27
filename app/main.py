from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
import os

from app.auth import get_current_user
from app.firestore import (
    create_project,
    count_user_projects,
    get_user_projects,
)
from app.schemas import ProjectCreate, ProjectOut, RunCreate, RunOut, DatasetOut
from app.datasets import list_datasets, create_dataset, get_dataset
from app.runs import (
    create_run,
    list_runs,
    mark_run_running,
    get_run,
    mark_run_completed,
    mark_run_failed,
    update_run_artifacts
)

from app.storage import load_dataset_texts, upload_dataset_file
from app.train_bertopic import run_bertopic

security = HTTPBearer()

app = FastAPI(
    title="Qualitative Coder API",
    description="Backend API for qualitative coding"
)

# --- CORS ---
# Comma-separated list of allowed origins. Examples:
# - http://localhost:5173
# - https://your-frontend.vercel.app
# Set to "*" to allow all origins (not recommended if you use cookies; OK for Bearer-token auth).
raw_origins = os.getenv("CORS_ALLOW_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
allow_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

# If user explicitly sets '*', allow all.
if raw_origins.strip() == "*":
    allow_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def execute_run(run_id: str):
    """Background task: load dataset from GCS, run BERTopic, persist artifacts to Firestore."""
    try:
        mark_run_running(run_id)

        run = get_run(run_id)
        if not run:
            # Nothing to do; avoid crashing the worker.
            return

        dataset_path = run["params"]["dataset_path"]
        params = run.get("params", {})

        texts = load_dataset_texts(dataset_path)

        result = run_bertopic(texts, params)

        update_run_artifacts(run_id, {
            "topic_info": result["topic_info"],
            "assignments": result["assignments"],
        })

        mark_run_completed(run_id)

    except Exception as e:
        mark_run_failed(run_id, str(e))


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


@app.post("/projects/{project_id}/runs")
def create_run_endpoint(
        project_id: str,
        payload: RunCreate,
        background_tasks: BackgroundTasks,
        user=Depends(get_current_user),
):
    # 1. fetch dataset
    dataset = get_dataset(project_id, payload.dataset_id)

    if not dataset:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {payload.dataset_id}")

    # 2. create run (returns ONLY id)
    run_id = create_run(
        project_id=project_id,
        dataset_id=payload.dataset_id,
        params={
            **payload.params,
            "dataset_path": dataset["gcs_path"],
        },
    )

    # 3. launch async execution
    background_tasks.add_task(execute_run, run_id)

    # 4. return response
    return {
        "id": run_id,
        "dataset_id": payload.dataset_id,
        "status": "pending",
        "params": payload.params,
    }


@app.post("/projects/{project_id}/datasets")
def upload_dataset(
        project_id: str,
        file: UploadFile = File(...),
        user=Depends(get_current_user),
):
    contents = file.file.read()

    dataset_id, gcs_path = upload_dataset_file(
        project_id=project_id,
        filename=file.filename,
        data=contents,
    )

    create_dataset(
        project_id=project_id,
        user_id=user["user_id"],
        dataset_id=dataset_id,
        gcs_path=gcs_path,
    )

    return {
        "dataset_id": dataset_id,
        "gcs_path": gcs_path,
    }


@app.get("/projects/{project_id}/runs/{run_id}")
def get_run_endpoint(project_id: str, run_id: str, user=Depends(get_current_user)):
    doc = get_run(run_id)

    if not doc:
        raise HTTPException(status_code=404, detail="Run not found")

    # Ensure the run belongs to this project. (Runs are stored in a top-level collection.)
    if doc.get("project_id") != project_id:
        raise HTTPException(status_code=404, detail="Run not found")

    return {
        "id": run_id,
        **doc
    }
