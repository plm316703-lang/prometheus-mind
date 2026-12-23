// 내 데이터 구역: 계정 정보를 파일로 내려받는다 (0019 7항, AI 작성: Claude)
import { useDataExport } from "../useDataExport";

export function DataExport() {
  const { busy, error, savedName, download } = useDataExport();
  return (
    <section aria-labelledby="export-title">
      <h2 id="export-title">내 데이터</h2>
      <p className="muted">계정 정보, 로그인 방법, 로그인한 기기 목록을 JSON 파일로 내려받습니다. 비밀번호는 들어가지 않습니다.</p>
      <p className="muted">내 학습 기록과 실습 기록도 포함됩니다. 공용 기기에서는 내려받은 파일을 따로 관리해 주세요.</p>
      <button type="button" disabled={busy} onClick={() => void download()}>
        {busy ? "처리 중…" : "내 데이터 내려받기"}
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <p className="account-notice" role="status">
        {savedName && `${savedName} 파일을 내려받았습니다.`}
      </p>
    </section>
  );
}
