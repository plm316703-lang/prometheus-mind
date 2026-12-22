from datetime import datetime

def evaluate_verification_code(code_matches: bool, expires_at: datetime, now: datetime, failed_attempts: int, max_attempts: int, used_at: datetime | None, revoked_at: datetime | None) -> str:
    if used_at is not None:
        return "ALREADY_USED"
    if revoked_at is not None:
        return "REVOKED"
    if failed_attempts >= max_attempts:
        return "LOCKED"
    if now >= expires_at:
        return "EXPIRED"
    if not code_matches:
        if failed_attempts + 1 >= max_attempts:
            return "LOCKED"
        return "INVALID"
    return "VERIFIED"
