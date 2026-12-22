# 인증번호 판정 규칙 테스트 (0021 2항의 표, AI 작성: Claude)
# 판정 함수는 DB와 메일을 모르므로, 값만 넣고 돌아온 결과를 비교한다.

from datetime import datetime, timedelta, timezone

import pytest

from prometheus_mind.account_rules import evaluate_verification_code

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)  # 언제 돌려도 결과가 같도록 시각을 고정한다
SECOND = timedelta(seconds=1)


# 모든 조건을 통과하는 값에서 시작해, 테스트마다 필요한 값만 바꾼다
def judge(**changes):
    values = dict(
        code_matches=True, expires_at=NOW + timedelta(minutes=5), now=NOW,
        failed_attempts=0, max_attempts=5, used_at=None, revoked_at=None,
    )
    return evaluate_verification_code(**(values | changes))


def test_valid_code_is_verified():
    assert judge() == "VERIFIED"


# 만료 1초 전까지는 통과하고, 정각부터 만료다
@pytest.mark.parametrize(("expires_at", "expected"), [
    (NOW + SECOND, "VERIFIED"),
    (NOW, "EXPIRED"),
    (NOW - SECOND, "EXPIRED"),
])
def test_expiry_boundary(expires_at, expected):
    assert judge(expires_at=expires_at) == expected


# failed_attempts는 이번 시도를 세기 "전" 횟수다. 3이면 네 번째 실패, 4면 다섯 번째 실패
@pytest.mark.parametrize(("failed_attempts", "expected"), [
    (0, "INVALID"),
    (3, "INVALID"),
    (4, "LOCKED"),
])
def test_wrong_code_locks_on_fifth_failure(failed_attempts, expected):
    assert judge(code_matches=False, failed_attempts=failed_attempts) == expected


# 네 번 틀렸어도 다섯 번째에 맞히면 통과하지만, 이미 다섯 번 틀렸으면 맞는 번호도 거부한다
@pytest.mark.parametrize(("failed_attempts", "expected"), [(4, "VERIFIED"), (5, "LOCKED")])
def test_correct_code_after_failures(failed_attempts, expected):
    assert judge(failed_attempts=failed_attempts) == expected


# 여러 조건에 동시에 걸리면 표에서 앞에 있는 결과가 나온다: 사용함 → 무효 → 잠김 → 만료 → 번호 틀림
@pytest.mark.parametrize(("cleared", "expected"), [
    ({}, "ALREADY_USED"),
    (dict(used_at=None), "REVOKED"),
    (dict(used_at=None, revoked_at=None), "LOCKED"),
    (dict(used_at=None, revoked_at=None, failed_attempts=0), "EXPIRED"),
    (dict(used_at=None, revoked_at=None, failed_attempts=0, expires_at=NOW + SECOND), "INVALID"),
])
def test_first_matching_rule_wins(cleared, expected):
    everything_wrong = dict(
        code_matches=False, expires_at=NOW, failed_attempts=5,
        used_at=NOW - SECOND, revoked_at=NOW - SECOND,
    )
    assert judge(**(everything_wrong | cleared)) == expected
