from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.security import HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
import os

from app.auth import get_current_user
from app.firestore import (
    create_project,
    count_user_projects,
    get_user_projects,
    get_project,
    delete_project,
    get_project_doc,
)
from app.schemas import ProjectCreate, ProjectOut, RunCreate, RunOut, DatasetOut, RunRetry
from app.datasets import list_datasets, create_dataset, get_dataset, delete_dataset
from app.runs import (
    create_run,
    list_runs,
    mark_run_running,
    get_run,
    mark_run_completed,
    mark_run_failed,
    update_run_artifacts,
    delete_run,
)
from app.retry import reset_run_for_retry

from app.storage import load_dataset_texts, upload_dataset_file, delete_gcs_blob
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

        # Persist the full artifacts dict returned by the trainer.
        # (Older code persisted only a subset; keep this to support schema upgrades.)
        update_run_artifacts(run_id, result)

        mark_run_completed(run_id)

    except Exception as e:
        msg = str(e)

        # If the embedding model failed to load, store a structured hint for the UI.
        if "Failed to load embedding model" in msg:
            mark_run_failed(
                run_id,
                msg,
                code="EMBEDDING_MODEL_LOAD_FAILED",
                hint="Try a smaller embedding model like 'all-MiniLM-L6-v2'. If you're on Cloud Run, increase RAM/CPU for larger models.",
            )
            return

        mark_run_failed(run_id, msg)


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
            "name": data.get("name"),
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
        name=file.filename,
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


@app.delete("/projects/{project_id}")
def delete_project_endpoint(project_id: str, user=Depends(get_current_user)):
    """Delete a project and its nested datasets. (Runs are stored top-level and are also deleted.)"""
    user_id = user["user_id"]

    project = get_project(project_id)
    if not project or project.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Project not found")

    # Delete datasets (Firestore + GCS file)
    for ds_doc in list_datasets(project_id, user_id=user_id):
        ds = ds_doc.to_dict() or {}
        gcs_path = ds.get("gcs_path")
        if gcs_path:
            try:
                delete_gcs_blob(gcs_path)
            except Exception:
                # Best-effort cleanup; keep deleting Firestore docs.
                pass
        delete_dataset(project_id, ds_doc.id)

    # Delete runs belonging to this project
    for run_doc in list_runs(project_id):
        delete_run(run_doc.id)

    delete_project(project_id)

    return {"deleted": True, "project_id": project_id}


@app.delete("/projects/{project_id}/datasets/{dataset_id}")
def delete_dataset_endpoint(project_id: str, dataset_id: str, user=Depends(get_current_user)):
    """Delete a dataset document and its GCS file."""
    user_id = user["user_id"]

    ds = get_dataset(project_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail=f"Dataset not found: dataset_id={dataset_id} project_id={project_id}")

    if ds.get("user_id") != user_id:
        # Avoid leaking existence across users/projects.
        raise HTTPException(status_code=404, detail="Dataset not found")

    gcs_path = ds.get("gcs_path")
    if gcs_path:
        try:
            delete_gcs_blob(gcs_path)
        except Exception:
            pass

    delete_dataset(project_id, dataset_id)

    return {"deleted": True, "dataset_id": dataset_id}


@app.delete("/projects/{project_id}/runs/{run_id}")
def delete_run_endpoint(project_id: str, run_id: str, user=Depends(get_current_user)):
    """Delete a run by id (only if it belongs to the project and user owns the project)."""
    user_id = user["user_id"]

    project = get_project(project_id)
    if not project or project.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Project not found")

    run = get_run(run_id)
    if not run or run.get("project_id") != project_id:
        raise HTTPException(status_code=404, detail="Run not found")

    delete_run(run_id)

    return {"deleted": True, "run_id": run_id}


@app.get("/projects/{project_id}", response_model=ProjectOut)
def get_project_endpoint(project_id: str, user=Depends(get_current_user)):
    user_id = user["user_id"]

    doc = get_project_doc(project_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Project not found")

    data = doc.to_dict() or {}
    if data.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Project not found")

    return {
        "id": doc.id,
        "name": data.get("name"),
    }


@app.post("/projects/{project_id}/runs/{run_id}/retry")
def retry_run_endpoint(
    project_id: str,
    run_id: str,
    payload: RunRetry,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    # Ensure user owns project
    user_id = user["user_id"]
    project = get_project(project_id)
    if not project or project.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Project not found")

    run_doc = get_run(run_id)
    if not run_doc or run_doc.get("project_id") != project_id:
        raise HTTPException(status_code=404, detail="Run not found")

    ok = reset_run_for_retry(run_id, params_patch=payload.params_patch or {})
    if not ok:
        raise HTTPException(status_code=404, detail="Run not found")

    background_tasks.add_task(execute_run, run_id)

    return {"id": run_id, "status": "pending"}
