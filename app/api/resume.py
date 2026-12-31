from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.database.session import SessionLocal

from app.repositories.resume_repository import ResumeRepository
from app.repositories.user_repository import UserRepository

from app.services.resume_service import ResumeService
from app.services.resume_parser_service import ResumeParserService
from app.services.ats_matching import ATSMatchingService
from app.schemas.resume import ResumeResponse

router = APIRouter(
    prefix="/resumes",
    tags=["Resume"],
)


# ---------------------------------------------------
# Get All Resumes
# ---------------------------------------------------

@router.get("/", response_model=list[ResumeResponse])
def get_all_resumes(
    db: Session = Depends(get_db),
):

    return ResumeRepository.get_all(db)


# ---------------------------------------------------
# Get Resume By ID
# ---------------------------------------------------

@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: int,
    db: Session = Depends(get_db),
):

    resume = ResumeRepository.get_by_id(
        db,
        resume_id,
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    return resume


# ---------------------------------------------------
# Delete Resume
# ---------------------------------------------------

@router.delete("/{resume_id}")
def delete_resume(
    resume_id: int,
    db: Session = Depends(get_db),
):

    resume = ResumeRepository.delete(
        db,
        resume_id,
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    ResumeService.delete_file(resume.file_path)

    return {
        "message": "Resume deleted successfully."
    }


# ---------------------------------------------------
# Upload Resume
# ---------------------------------------------------

def _recompute_ats(user_id: int) -> None:
    """Re-score every job after the response is sent (one LLM call per job)."""

    db = SessionLocal()

    try:
        ATSMatchingService.recompute_for_user(
            db=db,
            user_id=user_id,
        )
    finally:
        db.close()


# A plain `def` so FastAPI runs it in a worker thread. The LLM calls below
# block, and inside `async def` they would freeze every other request.
@router.post("/upload/{user_id}")
def upload_resume(
    user_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):

    if UserRepository.get(db, user_id) is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        filename, filepath = ResumeService.save_resume(file)

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e),
        )

    # Read the PDF before touching the database, so a bad file never
    # replaces a resume that already works.
    try:

        text = ResumeService.extract_text(filepath)

    except Exception as e:

        ResumeService.delete_file(filepath)

        raise HTTPException(
            status_code=400,
            detail=f"Could not read PDF content: {e}",
        )

    if len(text) < ResumeParserService.MIN_TEXT_LENGTH:

        ResumeService.delete_file(filepath)

        raise HTTPException(
            status_code=400,
            detail=(
                "This PDF has almost no readable text. "
                "Scanned or image-only resumes are not supported."
            ),
        )

    resume = ResumeRepository.get_by_user_id(
        db,
        user_id,
    )

    if resume:

        old_filepath = resume.file_path

        ResumeRepository.update_resume_file(
            db,
            user_id,
            filename,
            filepath,
        )

        ResumeService.delete_file(old_filepath)

    else:

        ResumeRepository.create(
            db,
            user_id,
            filename,
            filepath,
        )

    ResumeRepository.update_resume_text(
        db,
        user_id,
        text,
    )

    ResumeParserService.parse_resume(
        db=db,
        user_id=user_id,
        force=True,
    )

    background_tasks.add_task(_recompute_ats, user_id)

    return {
        "message": (
            "Resume uploaded and parsed. "
            "Job matches are being updated in the background."
        ),
        "resume": ResumeResponse.model_validate(
            ResumeRepository.get_by_user_id(db, user_id)
        ),
    }


# ---------------------------------------------------
# Extract Resume Text
# ---------------------------------------------------

@router.post("/extract/{user_id}")
def extract_resume_text(
    user_id: int,
    db: Session = Depends(get_db),
):

    resume = ResumeRepository.get_by_user_id(
        db,
        user_id,
    )

    if resume is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    if not resume.file_path:
        raise HTTPException(
            status_code=400,
            detail="Resume PDF not uploaded.",
        )

    text = ResumeService.extract_text(
        resume.file_path,
    )

    ResumeRepository.update_resume_text(
        db,
        user_id,
        text,
    )

    return {
        "message": "Resume text extracted successfully.",
        "characters": len(text),
    }


# ---------------------------------------------------
# Parse Resume
# ---------------------------------------------------

@router.post("/parse/{user_id}")
def parse_resume(
    user_id: int,
    force: bool = False,
    db: Session = Depends(get_db),
):

    return ResumeParserService.parse_resume(
        db=db,
        user_id=user_id,
        force=force,
    )


# ---------------------------------------------------
# Get Parsed Resume
# ---------------------------------------------------

@router.get("/parsed/{user_id}")
def get_parsed_resume(
    user_id: int,
    db: Session = Depends(get_db),
):

    parsed_resume = ResumeRepository.get_parsed_resume(
        db,
        user_id,
    )

    if parsed_resume is None:
        raise HTTPException(
            status_code=404,
            detail="Parsed resume not found.",
        )

    return parsed_resume