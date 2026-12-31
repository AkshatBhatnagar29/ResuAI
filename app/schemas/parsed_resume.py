from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.llm_types import NoneToList, StrList, StrOrEmpty


class _LLMModel(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)


class Education(_LLMModel):

    degree: StrOrEmpty = Field(
        description="Degree earned by the candidate"
    )

    institution: StrOrEmpty = Field(
        description="College or University name"
    )

    cgpa: Optional[str] = Field(
        default=None,
        description="CGPA or percentage"
    )

    start_year: Optional[str] = None

    end_year: Optional[str] = None


class Experience(_LLMModel):

    company: StrOrEmpty

    role: StrOrEmpty

    duration: Optional[str] = None

    description: Optional[str] = None


class Project(_LLMModel):

    title: StrOrEmpty

    description: Optional[str] = None

    technologies: StrList = []


class ParsedResume(_LLMModel):

    name: StrOrEmpty

    email: StrOrEmpty

    phone: StrOrEmpty

    linkedin: Optional[str] = None

    github: Optional[str] = None

    portfolio: Optional[str] = None

    location: Optional[str] = None

    summary: Optional[str] = None

    skills: StrList = []

    education: Annotated[list[Education], NoneToList] = []

    experience: Annotated[list[Experience], NoneToList] = []

    projects: Annotated[list[Project], NoneToList] = []

    certifications: StrList = []

    achievements: StrList = []

    languages: StrList = []