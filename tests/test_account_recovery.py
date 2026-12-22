"""복구 판정의 우선순위와 유예 기간 경계 (0021)."""
from datetime import datetime, timedelta, timezone

import pytest

from prometheus_mind.account_rules import evaluate_account_recovery

START = datetime(2026, 12, 22, 12, tzinfo=timezone(timedelta(hours=9)))
GRACE = timedelta(days=7)
END = (START + GRACE).astimezone(timezone.utc)


@pytest.mark.parametrize("requested,now,active,expected", [
    (None, END, False, "SUSPENDED"),
    (START, END, False, "SUSPENDED"),
    (None, END, True, "NOT_REQUESTED"),
    (START, END - timedelta(microseconds=1), True, "RECOVERABLE"),
    (START, END, True, "EXPIRED"),
    (START, END + timedelta(microseconds=1), True, "EXPIRED"),
])
def test_recovery_priority_and_deadline(requested, now, active, expected):
    assert evaluate_account_recovery(requested, now, GRACE, active) == expected


def test_uses_supplied_grace_period():
    assert evaluate_account_recovery(START, START + timedelta(hours=1), timedelta(hours=1), True) == "EXPIRED"
