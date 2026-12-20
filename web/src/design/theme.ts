// 테마(밝게/어둡게)와 "움직임 줄이기" 설정을 다루는 React 훅
// - 테마: system(운영체제 따름) → light → dark 순서로 바꾼다. 고른 값은 <html data-theme>에 적고 브라우저에 기억한다
// - 움직임 줄이기: 운영체제의 prefers-reduced-motion을 읽는다. 켜져 있으면 불꽃·불씨 애니메이션을 그리지 않는다
import { useCallback, useEffect, useState } from "react";

export type ThemeChoice = "system" | "light" | "dark";

const THEME_KEY = "prometheus-theme"; // 화면 설정만 저장한다 (학습 기록 아님)
const ORDER: ThemeChoice[] = ["system", "light", "dark"];

export const THEME_LABELS: Record<ThemeChoice, string> = {
  system: "시스템 설정",
  light: "밝게",
  dark: "어둡게",
};

function readStoredTheme(): ThemeChoice {
  try {
    const value = localStorage.getItem(THEME_KEY);
    return value === "light" || value === "dark" ? value : "system";
  } catch {
    return "system"; // 저장소를 쓸 수 없는 환경(사생활 보호 모드 등)
  }
}

// <html>에 data-theme를 붙이거나 뗀다. system이면 떼서 CSS가 운영체제 설정을 따르게 한다
function applyTheme(choice: ThemeChoice) {
  const root = document.documentElement;
  if (choice === "system") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", choice);
}

export function useTheme() {
  const [theme, setTheme] = useState<ThemeChoice>(readStoredTheme);

  useEffect(() => {
    applyTheme(theme);
    try {
      if (theme === "system") localStorage.removeItem(THEME_KEY);
      else localStorage.setItem(THEME_KEY, theme);
    } catch {
      // 저장하지 못해도 이번 화면에서는 적용된다
    }
  }, [theme]);

  // 다음 테마로 넘긴다: system → light → dark → system
  const cycle = useCallback(() => {
    setTheme((current) => ORDER[(ORDER.indexOf(current) + 1) % ORDER.length]);
  }, []);

  return { theme, cycle };
}

const REDUCED_QUERY = "(prefers-reduced-motion: reduce)";

// 지금 움직임 줄이기가 켜져 있는가 (matchMedia가 없는 환경에서는 false)
function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia(REDUCED_QUERY).matches
    : false;
}

// 움직임 줄이기 설정을 읽고, 설정이 바뀌면 다시 그린다
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(prefersReducedMotion);

  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia(REDUCED_QUERY);
    const onChange = () => setReduced(query.matches);
    query.addEventListener?.("change", onChange);
    return () => query.removeEventListener?.("change", onChange);
  }, []);

  return reduced;
}
