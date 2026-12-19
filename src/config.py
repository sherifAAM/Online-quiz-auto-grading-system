import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///oqas.db")  # MySQL: mysql+pymysql://user:pw@host/oqas
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)  # FR-02 inactivity expiry
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    GRACE_SECONDS = 10
    SCHEDULER_ENABLED = os.environ.get("SCHEDULER_ENABLED", "1") == "1"
    MAX_FAILED = 5
    LOCK_MINUTES = 15
