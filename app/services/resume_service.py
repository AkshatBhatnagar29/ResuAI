from pathlib import Path
import uuid
from fastapi import UploadFile
import pymupdf

UPLOAD_DIR = Path("app/uploads/resumes")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


class ResumeService:

    @staticmethod
    def save_resume(file: UploadFile):

        extension = Path(file.filename or "").suffix.lower()

        if extension != ".pdf":
            raise ValueError("Only PDF files are allowed.")

        content = file.file.read()

        if not content:
            raise ValueError("Empty file.")

        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("File too large. Max size is 5MB.")

        if not content.startswith(b"%PDF"):
            raise ValueError("Invalid PDF file.")

        # Stored under a random name on disk; the original name is what
        # people see.
        filepath = UPLOAD_DIR / f"{uuid.uuid4()}{extension}"

        with open(filepath, "wb") as buffer:
            buffer.write(content)

        return Path(file.filename).name, str(filepath)

    @staticmethod
    def delete_file(filepath: str | None) -> None:

        if filepath:
            Path(filepath).unlink(missing_ok=True)

    @staticmethod
    def extract_text(filepath: str):

        doc = pymupdf.open(filepath)

        text = ""

        for page in doc:
            text += page.get_text()

        doc.close()

        # PostgreSQL text columns reject NUL characters.
        return text.replace("\x00", "").strip()
    