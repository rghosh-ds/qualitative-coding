from pydantic import BaseModel
from typing import Optional, Dict


class ProjectCreate(BaseModel):
    name: str


class ProjectOut(BaseModel):
    id: str
    name: str


class DatasetOut(BaseModel):
    id: str
    name: Optional[str] = None
    gcs_path: str
    num_docs: Optional[int] = None


class RunCreate(BaseModel):
    dataset_id: str
    params: Dict


class RunOut(BaseModel):
    id: str
    dataset_id: str
    status: str
    params: Dict


class RunRetry(BaseModel):
    params_patch: Dict = {}
