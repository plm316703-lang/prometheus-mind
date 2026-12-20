// 과정 목차: Python 기초 단원 01~11
// 화면에만 쓰는 목록이다 (서버 계약 아님). 열린 단원은 lessonId가 있는 것뿐이고, 나머지는 "준비 중"으로 잠가 둔다.
// 01(변수)과 02(출력)는 한 단원 "변수와 출력"으로 합쳤다 (0018).

export interface CourseUnit {
  numbers: string; // 목차 번호 표시 (예: "01–02")
  title: string;
  summary: string; // 한 줄 소개
  lessonId: string | null; // 열린 단원이면 content/python/units/{lessonId}.json, 잠긴 단원이면 null
}

export const PYTHON_COURSE: CourseUnit[] = [
  { numbers: "01–02", title: "변수와 출력", summary: "값에 이름을 붙이고 화면에 보여 주기", lessonId: "variables" },
  { numbers: "03", title: "숫자와 문자열", summary: "값의 종류와 서로 바꾸기", lessonId: null },
  { numbers: "04", title: "연산자", summary: "계산하고 비교하기", lessonId: null },
  { numbers: "05", title: "입력 받기", summary: "사용자에게 값을 받아 쓰기", lessonId: null },
  { numbers: "06", title: "조건문", summary: "상황에 따라 다른 일을 하기", lessonId: null },
  { numbers: "07", title: "for 반복문", summary: "정해진 만큼 되풀이하기", lessonId: null },
  { numbers: "08", title: "while 반복문", summary: "조건이 맞는 동안 되풀이하기", lessonId: null },
  { numbers: "09", title: "리스트", summary: "여러 값을 순서대로 모으기", lessonId: null },
  { numbers: "10", title: "딕셔너리", summary: "이름표로 값을 찾기", lessonId: null },
  { numbers: "11", title: "함수", summary: "되풀이하는 코드에 이름 붙이기", lessonId: null },
];

// 처음 시작하거나 이어서 할 단원 (지금은 열린 단원이 하나뿐이다)
export const FIRST_OPEN_UNIT = PYTHON_COURSE.find((unit) => unit.lessonId !== null)!;
