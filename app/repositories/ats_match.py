from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ats_match import ATSMatch
from app.schemas.ats_match import ATSMatchResult


class ATSMatchRepository:

    @staticmethod
    def create_match(
        db: Session,
        resume_id: int,
        job_id: int,
        result: ATSMatchResult,
    ) -> ATSMatch:

        ats_match = ATSMatch(
            resume_id=resume_id,
            job_id=job_id,

            overall_score=result.overall_score,
            skill_score=result.skill_score,
            experience_score=result.experience_score,
            education_score=result.education_score,
            keyword_score=result.keyword_score,
            certification_score=result.certification_score,

            matched_skills=result.matched_skills,
            missing_skills=result.missing_skills,

            suggestions=result.suggestions,

            analysis=result.analysis,
        )

        db.add(ats_match)
        db.commit()
        db.refresh(ats_match)

        return ats_match

    @staticmethod
    def get_by_id(
        db: Session,
        match_id: int,
    ) -> ATSMatch | None:

        return (
            db.query(ATSMatch)
            .filter(ATSMatch.id == match_id)
            .first()
        )

    @staticmethod
    def upsert_match(
        db: Session,
        resume_id: int,
        job_id: int,
        result: ATSMatchResult,
    ) -> ATSMatch:

        ats_match = (
            db.query(ATSMatch)
            .filter(
                ATSMatch.resume_id == resume_id,
                ATSMatch.job_id == job_id,
            )
            .first()
        )

        def _apply(match: ATSMatch) -> None:
            match.overall_score = result.overall_score
            match.skill_score = result.skill_score
            match.experience_score = result.experience_score
            match.education_score = result.education_score
            match.keyword_score = result.keyword_score
            match.certification_score = result.certification_score
            match.matched_skills = result.matched_skills
            match.missing_skills = result.missing_skills
            match.suggestions = result.suggestions
            match.analysis = result.analysis

        if ats_match is None:
            ats_match = ATSMatch(
                resume_id=resume_id,
                job_id=job_id,
            )
            db.add(ats_match)

        _apply(ats_match)

        try:
            db.commit()
        except IntegrityError:
            # The (resume_id, job_id) unique constraint can be hit by a
            # concurrent recompute; reload and apply onto the existing row.
            db.rollback()
            ats_match = (
                db.query(ATSMatch)
                .filter(
                    ATSMatch.resume_id == resume_id,
                    ATSMatch.job_id == job_id,
                )
                .first()
            )
            if ats_match is None:
                raise
            _apply(ats_match)
            db.commit()

        db.refresh(ats_match)

        return ats_match

    @staticmethod
    def get_all_for_resume(
        db: Session,
        resume_id: int,
    ) -> list[ATSMatch]:

        return (
            db.query(ATSMatch)
            .filter(ATSMatch.resume_id == resume_id)
            .all()
        )

    @staticmethod
    def get_all_for_job(
        db: Session,
        job_id: int,
    ) -> list[ATSMatch]:

        return (
            db.query(ATSMatch)
            .filter(ATSMatch.job_id == job_id)
            .all()
        )

    @staticmethod
    def delete(
        db: Session,
        match_id: int,
    ) -> bool:

        ats_match = (
            db.query(ATSMatch)
            .filter(ATSMatch.id == match_id)
            .first()
        )

        if not ats_match:
            return False

        db.delete(ats_match)
        db.commit()

        return True