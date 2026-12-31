from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.llm_types import StrList


class Job(BaseModel):
    # Models often answer 7.5 rather than "7.5".
    model_config = ConfigDict(coerce_numbers_to_str=True)

    company: Optional[str] = None

    role: Optional[str] = None

    job_type: Optional[str] = None

    location: Optional[str] = None

    ctc: Optional[str] = None

    stipend: Optional[str] = None

    eligible_branches: StrList = Field(default_factory=list)

    minimum_cgpa: Optional[str] = None

    batch: Optional[str] = None

    application_deadline: Optional[str] = None

    selection_process: StrList = Field(default_factory=list)

    job_description: Optional[str] = None

    skills_required: StrList = Field(default_factory=list)

    apply_url: Optional[str] = None