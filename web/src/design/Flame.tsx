// 불꽃 표시: PROMETHEUS 로고와 "성공" 순간에만 쓰는 작은 SVG 불꽃 (직접 그린 원본 도형)
// 움직임 줄이기가 켜져 있으면 흔들림 애니메이션을 붙이지 않는다 (data-animated로 테스트에서도 확인)
import { useId } from "react";
import { useReducedMotion } from "./theme";

interface Props {
  size?: number; // 픽셀
  animate?: boolean; // 흔들림을 원할 때만 true (로고는 가만히 둔다)
  label?: string; // 화면 읽기 프로그램용 설명. 없으면 꾸밈으로 보고 숨긴다
}

export function Flame({ size = 24, animate = false, label }: Props) {
  const reduced = useReducedMotion();
  const gradientId = useId(); // 같은 화면에 불꽃이 여러 개여도 그라디언트 id가 겹치지 않게
  const animated = animate && !reduced;
  return (
    <svg
      className={animated ? "flame flame--animated" : "flame"}
      data-animated={animated ? "true" : "false"}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="1" x2="0.6" y2="0">
          <stop offset="0%" stopColor="#b42318" />
          <stop offset="45%" stopColor="#e8590c" />
          <stop offset="80%" stopColor="#ff7a18" />
          <stop offset="100%" stopColor="#ffb347" />
        </linearGradient>
      </defs>
      {/* 바깥 불꽃: 아래가 둥글고 위가 뾰족한 물방울 모양 */}
      <path
        d="M12 1.8c.6 3.3 2.6 5.2 4.4 7.2 1.6 1.8 2.8 3.7 2.8 6.2A7.2 7.2 0 0 1 12 22.4a7.2 7.2 0 0 1-7.2-7.2c0-2.6 1.3-4.6 2.9-6.1.2 1.6.9 2.8 2 3.4-.4-4 .4-7.3 2.3-10.7Z"
        fill={`url(#${gradientId})`}
      />
      {/* 안쪽 밝은 심지 */}
      <path d="M12 12.4c1.9 1.7 3 3.1 3 4.9a3 3 0 0 1-6 0c0-1.7 1.2-3.2 3-4.9Z" fill="#ffe0b3" opacity="0.9" />
    </svg>
  );
}
