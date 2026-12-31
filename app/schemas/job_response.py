from datetime import datetime

from pydantic import BaseModel, ConfigDict, computed_field

from app.schemas.llm_types import StrList
from app.services.deadlines import parse_deadline


class JobResponse(BaseModel):

    id: int

    company: str | None

    role: str | None

    job_type: str | None

    location: str | None

    ctc: str | None

    stipend: str | None

    eligible_branches: StrList

    minimum_cgpa: str | None

    batch: str | None

    application_deadline: str | None

    selection_process: StrList

    job_description: str | None

    skills_required: StrList

    apply_url: str | None

    calendar_event_id: str | None = None
    calendar_synced: bool | None = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def deadline_at(self) -> datetime | None:
        """The deadline as a date the UI can sort by, when it has one."""

        try:
            return parse_deadline(self.application_deadline, self.created_at)
        except ValueError:
            return None
