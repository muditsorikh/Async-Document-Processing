import os
import random
import string
import aiofiles
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import models, schemas, database, tasks

app = FastAPI(title="Async Doc Processor")

@app.on_event("startup")
async def startup_event():
    async with database.engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)

@app.post("/jobs", response_model=schemas.JobResponse)
async def create_job(
    file_url: str = None, 
    file: UploadFile = File(None), 
    db: AsyncSession = Depends(database.get_db)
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
            async with aiofiles.open(saved_file_path, "wb") as buffer:
                while content := await file.read(1024 * 1024):  # Read in 1MB chunks
                    await buffer.write(content)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"File storage failed: {str(e)}")
        finally:
            await file.close()

    try:
        db_job = models.Job(
            id=job_id,
            file_path=saved_file_path,
            status=models.JobStatus.QUEUED
        )
        db.add(db_job)
        await db.commit()
        await db.refresh(db_job)
    except Exception as e:
        await db.rollback()
        if file and os.path.exists(saved_file_path):
            os.remove(saved_file_path)
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    try:
        tasks.process_document_task.delay(job_id)
    except Exception as e:
        db_job.status = models.JobStatus.FAILED
        db_job.error_message = f"Worker Queue Error: {str(e)}"
        await db.commit()
        raise HTTPException(status_code=500, detail="Job recorded but worker queue is down.")
    
    return db_job

@app.get("/jobs", response_model=list[schemas.JobResponse])
async def list_jobs(skip: int = 0, limit: int = 10, db: AsyncSession = Depends(database.get_db)):
    result = await db.execute(select(models.Job).offset(skip).limit(limit))
    return result.scalars().all()

@app.get("/jobs/{job_id}", response_model=schemas.JobResponse)
async def get_job_status(job_id: str, db: AsyncSession = Depends(database.get_db)):
    result = await db.execute(select(models.Job).filter(models.Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.patch("/jobs/{job_id}/status", response_model=schemas.JobResponse)
async def update_job_status(job_id: str, status: models.JobStatus, db: AsyncSession = Depends(database.get_db)):
    result = await db.execute(select(models.Job).filter(models.Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job.status = status
    await db.commit()
    await db.refresh(job)
    return job
