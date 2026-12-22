from datetime import datetime, timedelta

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


def evaluate_account_recovery(
    deletion_requested_at: datetime | None,
    now: datetime,
    grace_period: timedelta,
    is_active: bool,
) -> str:
    """정지 여부를 먼저 확인하고, 유예 기간이 끝나는 순간부터 복구를 막는다."""
    if not is_active:
        return "SUSPENDED"
    if deletion_requested_at is None:
        return "NOT_REQUESTED"
    if now >= deletion_requested_at + grace_period:
        return "EXPIRED"
    return "RECOVERABLE"
