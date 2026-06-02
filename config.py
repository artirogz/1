import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    BOT_TOKEN: str = field(default_factory=lambda: os.environ["BOT_TOKEN"])
    ANTHROPIC_API_KEY: str = field(default_factory=lambda: os.environ["ANTHROPIC_API_KEY"])
    DATABASE_URL: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/content_planner.db")
    )
    REMINDER_CHECK_INTERVAL_MINUTES: int = 30
    OVERDUE_REMINDER_COOLDOWN_HOURS: int = 3
    UPCOMING_REMINDER_WINDOW_HOURS: int = 24


config = Config()
