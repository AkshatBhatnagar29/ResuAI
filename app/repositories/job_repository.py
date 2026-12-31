from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.job import Job


class JobRepository:

    @staticmethod
    def update(
        db: Session,
        job: Job,
        job_data: dict,
    ):
        for field, value in job_data.items():
            setattr(job, field, value)

        db.commit()
        db.refresh(job)

        return job

    @staticmethod
    def create(
        db: Session,
        job_data: dict,
        email_id: int,
    ):
        job = Job(
            email_id=email_id,
            **job_data,
        )

        try:
            db.add(job)
            db.commit()
            db.refresh(job)
        except IntegrityError:
            # email_id has a UNIQUE constraint; a concurrent run may have
            # already inserted this job. Reuse the existing row.
            db.rollback()
            existing = JobRepository.get_by_email(db, email_id)
            if existing is not None:
                return existing
            raise

        return job

    @staticmethod
    def get_by_email(
        db: Session,
        email_id: int,
    ):
        return (
            db.query(Job)
            .filter(Job.email_id == email_id)
            .first()
        )

    @staticmethod
    def get_all(db: Session):
        return (
            db.query(Job)
            .order_by(Job.created_at.desc())
            .all()
        )

    @staticmethod
    def get_by_id(
        db: Session,
        job_id: int,
    ):
        return (
            db.query(Job)
            .filter(Job.id == job_id)
            .first()
        )

    @staticmethod
    def get_latest(
        db: Session,
        limit: int = 10,
    ):
        return (
            db.query(Job)
            .order_by(Job.created_at.desc())
            .limit(limit)
            .all()
        )

    @staticmethod
    def get_by_company(
        db: Session,
        company: str,
    ):
        return (
            db.query(Job)
            .filter(Job.company.ilike(f"%{company}%"))
            .all()
        )

    @staticmethod
    def search(
        db: Session,
        company: str | None = None,
        role: str | None = None,
        batch: str | None = None,
    ):
        query = db.query(Job)

        if company:
            query = query.filter(Job.company.ilike(f"%{company}%"))

        if role:
            query = query.filter(Job.role.ilike(f"%{role}%"))

        if batch:
            query = query.filter(Job.batch.ilike(f"%{batch}%"))

        return query.all()

    @staticmethod
    def mark_calendar_synced(
        db: Session,
        job: Job,
        event_id: str,
    ):
        job.calendar_event_id = event_id
        job.calendar_synced = True

        db.commit()
        db.refresh(job)

        return job

    @staticmethod
    def clear_calendar_sync(
        db: Session,
        job: Job,
    ):
        job.calendar_event_id = None
        job.calendar_synced = False

        db.commit()
        db.refresh(job)

        return job