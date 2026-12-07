import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://biblioteca:biblioteca@localhost:5432/biblioteca",
)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
SESSION_SECRET = os.getenv("SESSION_SECRET", "development-only-change-me")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
MAX_ACTIVE_LOANS = int(os.getenv("MAX_ACTIVE_LOANS", "3"))
LATE_FEE_PER_DAY = int(os.getenv("LATE_FEE_PER_DAY", "10"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

if MAX_ACTIVE_LOANS < 1:
    raise ValueError("MAX_ACTIVE_LOANS must be at least 1")
if LATE_FEE_PER_DAY < 0:
    raise ValueError("LATE_FEE_PER_DAY cannot be negative")
