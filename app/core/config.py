from dotenv import load_dotenv
import os

load_dotenv()


class Settings:

    APP_NAME = "Placement Copilot"
    VERSION = "1.0"
    DATABASE_URL = os.getenv("DATABASE_URL")

    def __init__(self):
        if not self.DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL environment variable is required "
                "(set it in .env). The app cannot start without a database."
            )


settings = Settings()