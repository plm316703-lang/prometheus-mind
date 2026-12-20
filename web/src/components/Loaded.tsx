// 불러오는 중 / 오류 / 빈 목록 / 내용 네 가지 상태를 한 가지 방식으로 그려 주는 컴포넌트
import type { ReactNode } from "react";
import type { Loadable } from "../api";

interface Props<T> {
  state: Loadable<T>;
  isEmpty?: (data: T) => boolean; // 데이터가 "비어 있음"인지 판단하는 함수 (없으면 비어 있지 않은 것으로 본다)
  empty?: ReactNode; // 비어 있을 때 보여 줄 안내
  children: (data: T) => ReactNode; // 데이터가 있을 때 그릴 내용
}

export function Loaded<T>({ state, isEmpty, empty, children }: Props<T>) {
  if (state.status === "loading") return <p className="muted">불러오는 중…</p>;
  if (state.status === "error")
    return (
      <p className="error" role="alert">
        {state.message}
      </p>
    );
  if (isEmpty?.(state.data)) return <p className="muted">{empty}</p>;
  return <>{children(state.data)}</>;
}
