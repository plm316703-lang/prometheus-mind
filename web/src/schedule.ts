// 복습 예정일과 "밀림" 표시 (MVP 2장 "복습 일정")
// 주의: 예정일 계산 규칙의 원본은 prometheus_mind/learn.py의 review_due_dates다.
//   API가 차수별 예정일을 아직 주지 않아서(발표 전 Python은 바꾸지 않음, 0017) 화면에서 같은 규칙으로 다시 계산한다.
//   규칙이 두 곳에 있게 되므로, 발표 뒤 API가 예정일을 주게 되면 이 파일은 지운다.

// "2026-12-08T10:00:00+09:00" → "2026-12-08"
// learn.py와 같게 created_at에 적힌 시간대의 날짜를 쓴다 (UTC로 바꾸지 않는다)
export function dateOnly(isoText: string): string {
  return isoText.slice(0, 10);
}

// "YYYY-MM-DD"에 days일을 더한 날짜를 "YYYY-MM-DD"로 돌려준다
// Date.UTC로 계산해서 컴퓨터 시간대·서머타임과 관계없이 날짜만 더한다 (Python의 timedelta와 같은 역할)
export function addDays(ymd: string, days: number): string {
  const [year, month, day] = ymd.split("-").map(Number);
  const moved = new Date(Date.UTC(year, month - 1, day + days)); // 달·해가 바뀌는 것은 Date가 알아서 계산한다
  return moved.toISOString().slice(0, 10);
}

// 이 브라우저 컴퓨터의 오늘 날짜 "YYYY-MM-DD" (API 서버와 같은 컴퓨터에서 쓰는 로컬 앱이라 같은 날짜다)
export function localToday(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

// 첫 학습한 날 + day일 = 그 차수의 예정일
export function dueDate(createdAt: string, day: number): string {
  return addDays(dateOnly(createdAt), day);
}

// 예정일이 오늘보다 앞이면 "밀림" (오늘이 예정일이면 밀린 것이 아니다)
// "YYYY-MM-DD" 글자는 앞에서부터 비교하면 날짜 순서와 같다
export function isOverdue(createdAt: string, day: number, today: string): boolean {
  return dueDate(createdAt, day) < today;
}
