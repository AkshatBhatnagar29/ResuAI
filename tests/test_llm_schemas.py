from app.schemas.job import Job
from app.schemas.parsed_resume import ParsedResume


def test_job_accepts_the_nulls_and_numbers_the_prompt_allows():
    job = Job.model_validate(
        {"company": "Adobe", "minimum_cgpa": 7.5, "batch": 2027, "skills_required": None}
    )
    assert (job.minimum_cgpa, job.batch, job.skills_required) == ("7.5", "2027", [])


def test_resume_without_a_phone_number_still_parses():
    resume = ParsedResume.model_validate(
        {"name": "Riya", "email": "r@example.edu", "phone": None, "projects": None,
         "education": [{"degree": "BE", "institution": None, "end_year": 2027}]}
    )
    assert resume.phone == "" and resume.projects == []
    assert resume.education[0].end_year == "2027"
