from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Any, Dict
from models import JobStatus

class JobBase(BaseModel):
    file_path: Optional[str] = None

class JobCreate(JobBase):
    pass

class JobResponse(JobBase):
    id: str
    status: JobStatus
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True