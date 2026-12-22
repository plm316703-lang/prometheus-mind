// 브라우저가 스스로 밝히는 이름표(user agent)를 "Windows · Chrome"처럼 짧게 바꾼다 (AI 작성: Claude)
// 이름표는 브라우저가 마음대로 적을 수 있는 글이라, 알아보기 위한 참고로만 쓴다

// 위에서부터 먼저 맞는 것을 고른다. 순서가 중요하다:
//   Edge·Whale 등의 이름표에는 "Chrome"도 들어 있고, Chrome 이름표에는 "Safari"도 들어 있다
const BROWSERS: [RegExp, string][] = [
  [/Edg(e|A|iOS)?\//, "Edge"],
  [/Whale\//, "Whale"],
  [/SamsungBrowser\//, "삼성 인터넷"],
  [/OPR\//, "Opera"],
  [/Firefox\/|FxiOS\//, "Firefox"],
  [/Chrome\/|CriOS\//, "Chrome"],
  [/Safari\//, "Safari"],
];
// iPhone·iPad 이름표에는 "Mac OS X"도, Android 이름표에는 "Linux"도 들어 있어서 먼저 확인한다
const SYSTEMS: [RegExp, string][] = [
  [/iPhone/, "iPhone"],
  [/iPad/, "iPad"],
  [/Android/, "Android"],
  [/Windows/, "Windows"],
  [/Mac OS X/, "Mac"],
  [/Linux/, "Linux"],
];

export function deviceName(userAgent: string | null): string {
  if (!userAgent) return "알 수 없는 기기";
  const find = (list: [RegExp, string][]) => list.find(([pattern]) => pattern.test(userAgent))?.[1];
  return [find(SYSTEMS), find(BROWSERS)].filter(Boolean).join(" · ") || "알 수 없는 기기";
}
