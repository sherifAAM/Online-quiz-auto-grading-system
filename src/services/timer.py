from datetime import timedelta
from models import now

def deadline(start, limit_min, closes_at):
    return min(start + timedelta(minutes=limit_min), closes_at)

def remaining(attempt):
    return max(0, int((attempt.expires_at - now()).total_seconds()))

def expired(attempt, grace):  # past deadline plus grace (FR-14)
    return now() > attempt.expires_at + timedelta(seconds=grace)

def past_deadline(attempt):
    return now() >= attempt.expires_at
