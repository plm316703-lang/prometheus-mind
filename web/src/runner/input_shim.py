# ============================================================
# input() 바꿔치기 (결정 0020, AI 작성: Claude)
#
# 브라우저 실행기에는 키보드로 값을 칠 곳이 없다. 그래서 코딩 시험 채점기처럼
# "단원에서 미리 정한 입력값"을 input()이 차례로 받아 오게 한다.
#
# 이 파일 하나를 두 곳이 똑같이 쓴다 → 둘의 동작이 어긋나지 않는다
#   - 브라우저: python-worker.js가 Pyodide를 켠 뒤 한 번 실행
#   - 테스트: tests/test_lesson_content.py가 단원 코드 앞에 붙여 CPython으로 실행
#
# 화면에는 터미널에서 직접 친 것처럼 보이게 한다:  이름: 민혁⏎
# ============================================================
import builtins

_inputs = None  # None = 이 단원에는 미리 정한 입력이 없다 (input()을 쓰면 안내 오류)


def _prometheus_set_inputs(values):
    """실행마다 부른다. values: 글자 목록 또는 None"""
    global _inputs
    _inputs = None if values is None else [str(v) for v in values]


def _prometheus_input(prompt=""):
    if _inputs is None:
        raise RuntimeError("이 단원에는 미리 정한 입력값이 없어요. 값을 변수에 직접 넣어 보세요.")
    print(prompt, end="")  # 질문 문구 먼저 (진짜 input()과 같다)
    if not _inputs:
        raise EOFError("미리 정한 입력값을 모두 썼어요. input()을 입력값 개수보다 많이 부르지 않았는지 확인해 보세요.")
    value = _inputs.pop(0)
    print(value)  # 사람이 친 것처럼 값과 줄바꿈을 보여 준다
    return value


builtins.input = _prometheus_input
