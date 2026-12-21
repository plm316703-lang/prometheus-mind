# 단원 내용이 진짜 Python에서 도는지 검사한다 (결정 0020, AI 작성: Claude)
# 실행기가 브라우저 안의 진짜 Python(Pyodide)이 되었으므로, 같은 Python인 CPython으로 확인한다.
# (예전에는 web/src/content/lesson.test.ts가 손으로 짠 해석기로 "지원 문법만 쓰는가"를 확인했다)
#
# 확인하는 것: 예시·시작 코드가 오류 없이 돌고, 모범 답안이 기대 출력을 내고, 힌트 속 코드 조각도 돈다.
# 비교 규칙은 화면(web/src/lesson/compare.ts)과 같다: 마지막 줄바꿈 "하나"만 떼고 그대로 비교

import ast
import json
import re
import subprocess
import sys
from pathlib import Path
import pytest

UNITS = Path(__file__).parent.parent / "content" / "python" / "units"

# 과제가 실제로 풀리는지 확인하려고 테스트에만 두는 모범 답안 (화면에는 나오지 않는다)
SOLUTIONS = {
    "variables": {
        "task": 'fruit = "사과"\ncount = 3\nprint("과일:", fruit)\nprint("개수:", count)\nprint("두 개를 더 사면:", count + 2)',
        "independent": 'city = "서울"\ntemp = 2\nprint("도시:", city)\nprint("아침 기온:", temp)\ntemp = temp + 5\nprint("오후 기온:", temp)',
    },
    "numbers-strings": {
        "task": 'price = "1500"\ncount = 3\nprint("가격: " + price + "원")\nprint("개수: " + str(count) + "개")\ntotal = int(price) * count\nprint("총액: " + str(total) + "원")',
        "independent": 'score = "85"\nbonus = 5\nprint("원래 점수: " + score + "점")\nprint("보너스: " + str(bonus) + "점")\nprint("최종 점수: " + str(int(score) + bonus) + "점")',
    },
    "operators": {
        "task": "students = 23\nteam = 4\nprint(\"조 수:\", students // team)\nprint(\"남는 학생:\", students % team)\nprint(\"조가 5개 이상인가:\", students // team >= 5)",
        "independent": "minutes = 125\nprint(\"시간:\", minutes // 60)\nprint(\"분:\", minutes % 60)\nprint(\"2시간보다 긴가:\", minutes > 120)",
    },
    "input": {
        "task": "name = input(\"이름: \")\nage = int(input(\"나이: \"))\nprint(\"안녕하세요, \" + name + \"님!\")\nprint(\"10년 뒤 나이:\", age + 10)",
        "independent": "name = input(\"이름: \")\nage = int(input(\"나이: \"))\nprint(name + \"님은 \" + str(age) + \"살, 개월로는 \" + str(age * 12) + \"개월이에요.\")",
    },
    "conditionals": {
        "task": "temp = 28\nprint(\"현재 기온:\", temp)\nif temp >= 30:\n    print(\"에어컨을 켜요\")\nelif temp >= 20:\n    print(\"창문을 열어요\")\nelse:\n    print(\"난방을 켜요\")",
        "independent": "age = 15\nprint(\"나이:\", age)\nif age < 8:\n    print(\"무료\")\nelif age < 20:\n    print(\"청소년 1000원\")\nelse:\n    print(\"성인 1500원\")",
    },
    "for-loops": {
        "task": "for i in range(1, 6):\n    print(3, \"x\", i, \"=\", 3 * i)",
        "independent": "total = 0\nfor n in range(1, 101):\n    total = total + n\nprint(\"1부터 100까지 합:\", total)",
    },
    "while-loops": {
        "task": "money = 0\nweek = 0\nwhile money < 10000:\n    week = week + 1\n    money = money + 3000\n    print(str(week) + \"주:\", money)\nprint(str(week) + \"주 걸렸어요\")",
        "independent": "n = 1\nwhile n <= 100:\n    print(n)\n    n = n * 2\nprint(\"100을 넘은 수:\", n)",
    },
    "lists": {
        "task": "scores = [80, 95, 70]\nscores.append(85)\nprint(\"점수 개수:\", len(scores))\nprint(\"첫 점수:\", scores[0])\nprint(\"마지막 점수:\", scores[-1])\ntotal = 0\nfor s in scores:\n    total = total + s\nprint(\"합계:\", total)\nprint(\"평균:\", total / len(scores))",
        "independent": "todo = [\"숙제\", \"청소\"]\ntodo.append(\"운동\")\nn = 0\nfor t in todo:\n    n = n + 1\n    print(str(n) + \". \" + t)\nprint(\"할 일 \" + str(len(todo)) + \"개\")",
    },
    "dicts": {
        "task": "prices = {\"커피\": 3000, \"라떼\": 3500}\nprices[\"케이크\"] = 5000\nprices[\"커피\"] = 3200\nprint(\"메뉴 수:\", len(prices))\nprint(\"커피:\", prices[\"커피\"])\nprint(\"주문 합계:\", prices[\"커피\"] + prices[\"케이크\"])",
        "independent": "words = {\"apple\": \"사과\", \"book\": \"책\"}\nwords[\"cat\"] = \"고양이\"\nfor w in words:\n    print(w + \" = \" + words[w])\nprint(\"dog가 있나요?\", \"dog\" in words)",
    },
    "functions": {
        "task": "def area(w, h):\n    return w * h\n\nprint(\"넓이:\", area(3, 4))\nprint(\"넓이:\", area(5, 6))\nprint(\"두 넓이의 합:\", area(3, 4) + area(5, 6))",
        "independent": "def to_f(c):\n    return c * 9 / 5 + 32\n\nprint(\"0도 → \" + str(to_f(0)))\nprint(\"100도 → \" + str(to_f(100)))\nprint(\"20도 → \" + str(to_f(20)))",
    },
}


# 브라우저 실행기와 똑같은 input() 바꿔치기 (한 파일을 둘이 같이 쓴다, 0020)
INPUT_SHIM = (Path(__file__).parent.parent / "web/src/runner/input_shim.py").read_text(encoding="utf-8")


def run_python(code, inputs=None, check=True):
    # inputs: 단원의 미리 정한 입력값. 빈 목록·None이면 input()은 안내 오류 (브라우저와 같다)
    code = f"{INPUT_SHIM}\n_prometheus_set_inputs({(inputs or None)!r})\n{code}"
    # 새 Python 프로세스에서 실행: 테스트끼리 변수가 섞이지 않고, 끝나지 않는 코드는 5초 뒤 멈춘다
    # -I: 환경 변수·사용자 설정에 휘둘리지 않는 격리 모드
    # -X utf8: 출력을 반드시 UTF-8로. 한국어 Windows는 파이프로 내보낼 때 기본이 cp949라서 한글이 깨진다 (2026-12-21 학원 PC)
    #          (-I 모드는 PYTHONIOENCODING 같은 환경 변수를 무시하므로 옵션으로 직접 준다)
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=5)
    if not check:
        return done
    assert done.returncode == 0, f"오류가 났습니다:\n{done.stderr}\n---\n{code}"
    return done.stdout


def without_final_newline(text):
    return text[:-1] if text.endswith("\n") else text


def load(unit_id):
    return json.loads((UNITS / f"{unit_id}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("unit_id", sorted(SOLUTIONS))
def test_example_and_starter_code_run(unit_id):
    lesson = load(unit_id)
    run_python(lesson["example"], lesson["inputs"])
    run_python(lesson["starter_code"], lesson["inputs"])


@pytest.mark.parametrize("unit_id", sorted(SOLUTIONS))
def test_solutions_give_expected_output(unit_id):
    lesson = load(unit_id)
    assert without_final_newline(run_python(SOLUTIONS[unit_id]["task"], lesson["inputs"])) == lesson["expected_output"]
    assert without_final_newline(run_python(SOLUTIONS[unit_id]["independent"], lesson["inputs"])) == lesson["independent_expected_output"]


def test_variables_example_output():
    assert run_python(load("variables")["example"]) == "하늘\n나이: 20\n내년 나이: 21\n"


def test_variables_hint_snippets_run():
    # 힌트 속 "예: 코드" 조각도 실제로 돌아야 한다 (앞에 필요한 변수를 준비해 두고 실행)
    setup = 'fruit = "사과"\ncount = 3\n'
    snippets = [m.group(1) for hint in load("variables")["hints"] if (m := re.search(r"예: (.+)$", hint))]
    assert snippets
    for snippet in snippets:
        run_python(setup + snippet)


def test_every_unit_file_has_solutions():
    # 새 단원을 넣었는데 모범 답안을 안 넣으면 여기서 알린다
    assert {p.stem for p in UNITS.glob("*.json")} == set(SOLUTIONS)


def test_child_python_speaks_utf8():
    # 위 run_python이 어느 OS에서든 한글을 UTF-8로 주고받는지 (Linux CI에서는 원래 UTF-8이라 이 테스트로 규칙을 고정한다)
    assert run_python("import sys; print(sys.stdout.encoding)").strip().lower().replace("-", "") == "utf8"
    assert run_python('print("하늘")') == "하늘\n"


# ---- 단원 코드가 concepts에 적은 개념만 쓰는가 (결정 0020) ----
# 예: concepts에 "loops"가 없는 단원의 예시·정답에 for가 나오면, 아직 안 배운 것을 쓴 것이다

def used_concepts(code):
    found = set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, (ast.For, ast.While, ast.comprehension)):
            found.add("loops")
        elif isinstance(node, (ast.If, ast.IfExp)):
            found.add("conditionals")
        elif isinstance(node, (ast.Compare, ast.BoolOp)) or (isinstance(node, ast.Constant) and isinstance(node.value, bool)):
            found.add("booleans")
        elif isinstance(node, (ast.FunctionDef, ast.Lambda, ast.Return)):
            found.add("functions")
        elif isinstance(node, (ast.List, ast.ListComp)):
            found.add("lists")
        elif isinstance(node, (ast.Dict, ast.DictComp)):
            found.add("dicts")
        elif isinstance(node, (ast.Assign, ast.AugAssign)):
            found.add("variables")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "print":
                found.add("print")
            elif node.func.id == "input":
                found.add("input")
            elif node.func.id in {"str", "int", "float", "len"}:
                found.add("conversion")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add("strings")
        elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            found.add("numbers")
    return found


def test_used_concepts_detects_constructs():
    assert used_concepts('for i in range(3):\n    print(i)') == {"loops", "print", "numbers"}
    assert used_concepts('x = int("3")') >= {"variables", "conversion", "strings"}
    assert "input" in used_concepts('name = input()')


@pytest.mark.parametrize("unit_id", sorted(SOLUTIONS))
def test_unit_code_uses_only_declared_concepts(unit_id):
    lesson = load(unit_id)
    declared = set(lesson["concepts"])
    codes = [lesson["example"], lesson["starter_code"], SOLUTIONS[unit_id]["task"], SOLUTIONS[unit_id]["independent"]]
    for code in codes:
        extra = used_concepts(code) - declared
        assert not extra, f"concepts에 없는 개념을 씁니다: {sorted(extra)}\n---\n{code}"


# ---- 목차(course.json)와 단원 파일이 서로 맞는가 (0020) ----
COURSE = json.loads((Path(__file__).parent.parent / "content/python/course.json").read_text(encoding="utf-8"))


def test_course_and_unit_files_match():
    # 목차에서 연 단원마다 파일이 있고, 목차에 없는 단원 파일은 없다 (열어 놓고 파일을 빠뜨리거나, 파일만 두고 잊는 실수 방지)
    opened = {unit["lessonId"] for unit in COURSE if unit["lessonId"]}
    assert opened == {p.stem for p in UNITS.glob("*.json")}


def test_every_opened_unit_is_served_by_api():
    from fastapi.testclient import TestClient
    from prometheus_mind.api import app
    client = TestClient(app)
    for unit in COURSE:
        if unit["lessonId"]:
            response = client.get(f"/api/lessons/{unit['lessonId']}")
            assert response.status_code == 200, unit
            assert response.json()["id"] == unit["lessonId"]
    assert client.get("/api/lessons/no-such-unit").status_code == 404  # 목차에 없는 단원
    assert client.get("/api/lessons/..%2Fcourse").status_code in (404, 422)  # 경로 장난


# ---- input() 바꿔치기 (input_shim.py, 0020) ----
def test_input_reads_prepared_values_like_a_terminal():
    code = 'name = input("이름: ")\nage = int(input("나이: "))\nprint(name, "님은 내년에", age + 1, "살")'
    # 터미널에서 직접 친 것처럼: 질문 + 값 + 줄바꿈
    assert run_python(code, ["민혁", "20"]) == "이름: 민혁\n나이: 20\n민혁 님은 내년에 21 살\n"


def test_input_without_prepared_values_explains():
    done = run_python('input("이름: ")', [], check=False)
    assert done.returncode != 0 and "미리 정한 입력값이 없어요" in done.stderr


def test_input_used_too_many_times_explains():
    done = run_python('input()\ninput()', ["하나"], check=False)
    assert done.returncode != 0 and "EOFError" in done.stderr and "모두 썼어요" in done.stderr


def test_units_with_input_concept_have_inputs():
    # input 개념을 쓰는 단원은 입력값이 있어야 하고, 안 쓰는 단원은 입력값이 없어야 한다 (빠뜨림·남김 방지)
    for unit_id in SOLUTIONS:
        lesson = load(unit_id)
        assert ("input" in lesson["concepts"]) == bool(lesson["inputs"]), unit_id


# ---- 03 숫자와 문자열 ----
def test_numbers_strings_example_output():
    assert run_python(load("numbers-strings")["example"]) == "34\n7\n나이: 20살\n"


def test_numbers_strings_hint_snippets_run():
    setup = 'price = "1500"\ncount = 3\n'
    snippets = [m.group(1) for hint in load("numbers-strings")["hints"] if (m := re.search(r"예: (.+)$", hint))]
    assert len(snippets) == 3
    for snippet in snippets:
        run_python(setup + snippet)


def test_numbers_strings_mixing_types_really_fails():
    # 설명에 쓴 "섞으면 TypeError"가 사실인지 (학생 질문의 답이 되는 부분)
    done = run_python('print("나이: " + 20)', check=False)
    assert done.returncode != 0 and "TypeError" in done.stderr


# ---- 모든 단원의 힌트 속 "예: 코드"가 문법에 맞는가 ----
# (변수 준비가 단원마다 달라서 실행까지는 하지 않고, Python 문법으로 읽히는지만 본다)
@pytest.mark.parametrize("unit_id", sorted(SOLUTIONS))
def test_hint_snippets_are_valid_python(unit_id):
    for hint in load(unit_id)["hints"]:
        m = re.search(r"예: (.+)$", hint)
        if m:
            snippet = m.group(1)
            # "for ...:", "if ...:", "def ...:"처럼 콜론으로 끝나는 첫 줄은 몸통(pass)을 붙여서 읽는다
            if snippet.startswith(("elif", "else")):  # elif·else는 앞에 if가 있어야 읽힌다
                snippet = "if True:\n    pass\n" + snippet
            ast.parse(snippet + "\n    pass" if snippet.rstrip().endswith(":") else snippet)


# ---- 목차 순서대로 단원이 쌓이는가: 앞 단원에서 안 배운 개념을 쓰지 않는다 (문법 사다리, 0020) ----
def test_units_follow_the_ladder():
    taught = set()
    for unit in COURSE:
        if not unit["lessonId"]:
            continue
        concepts = set(load(unit["lessonId"])["concepts"])
        new = concepts - taught
        # 단원마다 새 개념은 많아야 2개 (한 번에 너무 많이 가르치지 않게)
        assert len(new) <= 2 or not taught, f'{unit["numbers"]} {unit["title"]}: 새 개념이 너무 많습니다 {sorted(new)}'
        taught |= concepts
