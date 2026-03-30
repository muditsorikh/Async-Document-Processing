import time
import random
from worker import celery_app
from database import SessionLocal
from models import Job, JobStatus

@celery_app.task(bind=True, max_retries=3)
def process_document_task(self, job_id: str):
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return

        job.status = JobStatus.PROCESSING
        db.commit()

        if random.random() < 0.5:
            raise Exception("Random processing failure")

        job.status = JobStatus.COMPLETED
        db.commit()

    except Exception as exc:
        db.rollback()
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=5)
        job = db.query(Job).filter(Job.id == job_id).first()
        if job:
            job.status = JobStatus.FAILED
            job.error_message = str(exc)
            db.commit()
    finally:
        db.close()