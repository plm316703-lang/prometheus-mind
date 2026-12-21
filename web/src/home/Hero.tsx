import type { ReactNode } from "react";
import { Link } from "react-router";
import { FIRST_OPEN_UNIT } from "../content/course";
import { useReducedMotion } from "../design/theme";
import { Galaxy } from "./Galaxy";
import { Evidence } from "./Evidence";

const project = "https://github.com/plm316703-lang/prometheus-mind";

export function Hero({ notice }: { notice?: ReactNode }) {
  const reduced = useReducedMotion();
  return (
    <div className="landing">
      <div className="journey">
        <Galaxy reduced={reduced} />
        <div className="hero">
          <h1>함께 배우고, <br />스스로 해내는 힘.</h1>
          <p>AI와 함께 익힌 코드를 혼자서도 쓸 수 있도록.</p>
          <Link to={`/learn/${FIRST_OPEN_UNIT.lessonId}`} className="hero__start">
            파이썬 시작하기 <span aria-hidden="true">→</span>
          </Link>
          {notice}
        </div>
        <div className="vision">
          <h2>누군가의 실패가,<br />다음 사람의 시작이 됩니다.</h2>
          <p>우리는 배움을 기록하고, 연결하고, 이어갑니다.</p>
        </div>
      </div>
      <Evidence />
      <div className="future">
        <p>앞으로의 계획</p>
        <h2>우리가 만들어갈 미래</h2>
        <svg viewBox="0 0 900 180" aria-hidden="true">
          {/* 두 곡선 모두 세 원자의 중심을 지난다. 빛은 왼쪽부터 한 번에 한 궤도를 따라간다. */}
          {[
            "M0 116 Q75 98 150 104 T450 70 T750 104 Q825 107 900 84",
            "M0 132 Q75 118 150 104 Q295 62 450 70 T750 104 Q825 122 900 110",
          ].map((d, i) => (
            <g key={d} className="future__stream" style={{ animationDelay: i ? "-6s" : "0s" }}>
              <path d={d} />
              <path d={d} pathLength="900" className="future__trail" />
              <path d={d} pathLength="900" className="future__spark" />
            </g>
          ))}
          {[150, 450, 750].map((x, i) => (
            <g key={x} transform={`translate(${x} ${i === 1 ? 70 : 104})`}>
              <circle r="49" strokeDasharray="1 5" />
              <ellipse rx="71" ry="20" transform={`rotate(${i * 50 - 24})`} />
              <circle r="24" />
              <circle cx="-24" r="2.5" fill="currentColor" />
              <path className="future__light" style={{ animationDelay: `${i * 2 - 5}s` }} d="M0 -18 Q2 -2 15 0 Q2 2 0 18 Q-2 2 -15 0 Q-2 -2 0 -18" />
            </g>
          ))}
        </svg>
        <ul>
          <li><strong>지식 보관소</strong>앞선 시도와 실패를 남깁니다.</li>
          <li><strong>연구 탐색</strong>배운 개념의 근거를 찾습니다.</li>
          <li><strong>지식 우주</strong>서로 이어지는 개념을 한눈에 봅니다.</li>
        </ul>
      </div>
      <ProjectFooter />
    </div>
  );
}

const footerGroups = [
  {
    title: "프로젝트",
    links: [
      ["프로젝트 소개", "/blob/main/README.ko.md"],
      ["프로젝트 헌장", "/blob/main/CHARTER.md"],
      ["우리의 철학", "/blob/main/docs/decisions/0003-vision-and-direction-sync.md"],
      ["라이선스", "/blob/main/LICENSE"],
    ],
  },
  {
    title: "개발",
    links: [
      ["개발 로드맵", "/blob/main/README.ko.md#앞으로의-방향"],
      ["결정 기록", "/tree/main/docs/decisions"],
      ["업데이트 내역", "/commits/main/"],
      ["기술 문서", "/blob/main/docs/MVP.md"],
    ],
  },
  {
    title: "참여",
    links: [
      ["GitHub", ""],
      ["기여하기", "/blob/main/CONTRIBUTING.md"],
      ["오류 제보", "/issues/new?title=" + encodeURIComponent("[오류] ")],
      ["아이디어 제안", "/issues/new?title=" + encodeURIComponent("[제안] ")],
    ],
  },
] as const;

function ProjectFooter() {
  return (
    <footer className="landing__footer">
      <div className="footer__inner">
        <div className="footer__brand">
          <strong>PROMETHEUS</strong>
          <p>지식이 사라지지 않는 세상을 위해.</p>
          <span lang="en">An open-source project for humanity.</span>
        </div>
        <nav aria-label="GitHub 프로젝트 자료">
          {footerGroups.map(({ title, links }) => (
            <div key={title}>
              <h3>{title}</h3>
              {links.map(([label, path]) => (
                <a key={label} href={project + path} target="_blank" rel="noopener noreferrer">
                  {label}
                </a>
              ))}
            </div>
          ))}
        </nav>
      </div>
    </footer>
  );
}
