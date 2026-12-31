from app.services.groq import GroqService


class ServiceContainer:

    groq_service: GroqService | None = None

    @classmethod
    def initialize(cls):

        if cls.groq_service is None:
            cls.groq_service = GroqService()

    @classmethod
    def groq(cls) -> GroqService:

        # Created on demand, so scripts such as backfill_blank_jobs.py work
        # without starting the web app.
        cls.initialize()

        return cls.groq_service
