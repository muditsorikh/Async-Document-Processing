import time
import random
import asyncio
from sqlalchemy import select
from worker import celery_app
from database import SessionLocal
from models import Job, JobStatus

async def _process_document_async(job_id: str):
    async with SessionLocal() as db:
        result = await db.execute(select(Job).filter(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            return

        job.status = JobStatus.PROCESSING
        await db.commit()
        await asyncio.sleep(random.randint(1, 3))

        if random.random() < 0.5:
            raise Exception("Random processing failure")

        job.status = JobStatus.COMPLETED
        await db.commit()

async def _mark_job_as_failed_async(job_id: str, error_message: str):
    async with SessionLocal() as db:
        result = await db.execute(select(Job).filter(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = JobStatus.FAILED
            job.error_message = error_message
            await db.commit()

@celery_app.task(bind=True, max_retries=3)
def process_document_task(self, job_id: str):
    try:
        asyncio.run(_process_document_async(job_id))
    except Exception as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=5)
        
        asyncio.run(_mark_job_as_failed_async(job_id, str(exc)))