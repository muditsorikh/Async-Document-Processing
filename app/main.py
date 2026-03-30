import os
import shutil
import random
import string
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
import models, schemas, database, tasks

models.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="Async Doc Processor")

@app.post("/jobs", response_model=schemas.JobResponse)
def create_job(
    file_url: str = None, 
    file: UploadFile = File(None), 
    db: Session = Depends(database.get_db)
):
    if not file_url and not file:
        raise HTTPException(status_code=400, detail="Provide a file or a file URL")

    job_id = ''.join(random.choices(string.ascii_letters + string.digits, k=6))
    saved_file_path = file_url

    if file:
        try:
            upload_dir = "uploads"
            os.makedirs(upload_dir, exist_ok=True)
            saved_file_path = os.path.join(upload_dir, f"{job_id}_{file.filename}")
            with open(saved_file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"File storage failed: {str(e)}")
        finally:
            file.file.close()

    try:
        db_job = models.Job(
            id=job_id,
            file_path=saved_file_path,
            status=models.JobStatus.QUEUED
        )
        db.add(db_job)
        db.commit()
        db.refresh(db_job)
    except Exception as e:
        db.rollback()
        if file and os.path.exists(saved_file_path):
            os.remove(saved_file_path)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    try:
        tasks.process_document_task.delay(job_id)
    except Exception as e:
        db_job.status = models.JobStatus.FAILED
        db_job.error_message = f"Worker Queue Error: {str(e)}"
        db.commit()
        raise HTTPException(status_code=500, detail="Job recorded but worker queue is down.")
    
    return db_job

@app.get("/jobs", response_model=list[schemas.JobResponse])
def list_jobs(skip: int = 0, limit: int = 10, db: Session = Depends(database.get_db)):
    return db.query(models.Job).offset(skip).limit(limit).all()

@app.get("/jobs/{job_id}", response_model=schemas.JobResponse)
def get_job_status(job_id: str, db: Session = Depends(database.get_db)):
    job = db.query(models.Job).filter(models.Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.patch("/jobs/{job_id}/status", response_model=schemas.JobResponse)
def update_job_status(job_id: str, status: models.JobStatus, db: Session = Depends(database.get_db)):
    job = db.query(models.Job).filter(models.Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job.status = status
    db.commit()
    db.refresh(job)
    return job
