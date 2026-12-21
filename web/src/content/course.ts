// 과정 목차: Python 기초 단원 01~11
// 열린 단원은 lessonId가 있는 것뿐이고, 나머지는 "준비 중"으로 잠가 둔다.
// 01(변수)과 02(출력)는 한 단원 "변수와 출력"으로 합쳤다 (0018).

import course from "../../../content/python/course.json";

export interface CourseUnit {
  numbers: string; // 목차 번호 표시 (예: "01–02")
  title: string;
  summary: string; // 한 줄 소개
  lessonId: string | null; // 열린 단원이면 content/python/units/{lessonId}.json, 잠긴 단원이면 null
}

// 목차는 content/python/course.json 한 곳에 있다 (서버가 "등록된 단원"을 알 때도 같은 파일을 읽는다, 0020)
export const PYTHON_COURSE: CourseUnit[] = course;

// 처음 시작하는 단원 (목차에서 처음 열린 단원 = 01–02 변수와 출력)
export const FIRST_OPEN_UNIT = PYTHON_COURSE.find((unit) => unit.lessonId !== null)!;
