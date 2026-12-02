from pathlib import Path
import uuid
from fastapi import UploadFile
import fitz

UPLOAD_DIR = Path("app/uploads/resumes")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


class ResumeService:

    @staticmethod
    async def save_resume(file: UploadFile):

        extension = Path(file.filename).suffix.lower()

        if extension != ".pdf":
            raise ValueError("Only PDF files are allowed.")

        content = await file.read()

        if not content:
            raise ValueError("Empty file.")

        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("File too large. Max size is 5MB.")

        if not content.startswith(b"%PDF"):
            raise ValueError("Invalid PDF file.")

        filename = f"{uuid.uuid4()}{extension}"

        filepath = UPLOAD_DIR / filename

        with open(filepath, "wb") as buffer:
            buffer.write(content)

        return filename, str(filepath)
    @staticmethod
    def extract_text(filepath: str):

        doc = fitz.open(filepath)

        text = ""

        for page in doc:
            text += page.get_text()

        doc.close()

        return text.strip()
    