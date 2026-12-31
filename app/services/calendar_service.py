from datetime import timedelta

from googleapiclient.discovery import build

from app.auth.google_calendar import get_calendar_credentials
from app.models.job import Job
from app.services.deadlines import parse_deadline


class CalendarService:

    def __init__(self):
        credentials = get_calendar_credentials()

        self.service = build(
            "calendar",
            "v3",
            credentials=credentials,
        )

        self.calendar_id = "primary"

    @staticmethod
    def _event_body(job: Job) -> dict:

        deadline = parse_deadline(job.application_deadline, job.created_at)

        # A one-hour block at 9 am on the day, or earlier if the deadline is
        end_time = min(
            deadline.replace(hour=10, minute=0, second=0, microsecond=0),
            deadline,
        )
        start_time = end_time - timedelta(hours=1)

        lines = [
            ("Deadline", job.application_deadline),
            ("Company", job.company),
            ("Role", job.role),
            ("Job Type", job.job_type),
            ("CTC", job.ctc),
            ("Stipend", job.stipend),
            ("Minimum CGPA", job.minimum_cgpa),
            ("Batch", job.batch),
            ("Skills Required", ", ".join(job.skills_required or [])),
            ("Apply", job.apply_url),
        ]

        return {
            "summary": (
                f"📌 Apply: {job.role or 'Job'} @ {job.company or 'Unknown'}"
            ),
            "location": job.location or "",
            "description": "\n".join(
                f"{label}: {value}" for label, value in lines if value
            ),
            "start": {
                "dateTime": start_time.isoformat(),
                "timeZone": "Asia/Kolkata",
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": "Asia/Kolkata",
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    # 7 days, 2 days, 1 day and 2 hours before
                    {"method": "popup", "minutes": minutes}
                    for minutes in (10080, 2880, 1440, 120)
                ],
            },
        }

    def create_event(self, job: Job) -> dict:

        event = self._event_body(job)

        created_event = (
            self.service.events()
            .insert(
                calendarId=self.calendar_id,
                body=event,
            )
            .execute()
        )

        return created_event

    def get_event(self, event_id: str) -> dict:

        return (
            self.service.events()
            .get(
                calendarId=self.calendar_id,
                eventId=event_id,
            )
            .execute()
        )

    def update_event(
        self,
        event_id: str,
        job: Job,
    ) -> dict:

        event = self.get_event(event_id)

        event.update(self._event_body(job))

        updated = (
            self.service.events()
            .update(
                calendarId=self.calendar_id,
                eventId=event_id,
                body=event,
            )
            .execute()
        )

        return updated

    def delete_event(self, event_id: str) -> bool:

        (
            self.service.events()
            .delete(
                calendarId=self.calendar_id,
                eventId=event_id,
            )
            .execute()
        )

        return True