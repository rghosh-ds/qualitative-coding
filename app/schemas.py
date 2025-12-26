from pydantic import BaseModel
from typing import Optional


class ProjectCreate(BaseModel):
    name: str


class ProjectOut(BaseModel):
    id: str
    name: str


class DatasetOut(BaseModel):
    id: str
    gcs_path: str
    num_docs: Optional[int] = None
