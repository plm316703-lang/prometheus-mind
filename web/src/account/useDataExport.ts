// ② 상태 관리 계층: 내 데이터 내려받기가 지금 어떤 상태인지 기억한다 (AI 작성: Claude)
import { useState } from "react";
import { exportMyData } from "./accountApi";
import { useRequestError } from "./useRequestError";

export function useDataExport() {
  const { error, setError, handleError } = useRequestError();
  const [busy, setBusy] = useState(false);
  const [savedName, setSavedName] = useState(""); // 방금 내려받은 파일 이름. 없으면 빈 글자

  async function download() {
    setError("");
    setSavedName("");
    setBusy(true);
    try {
      const { blob, name } = await exportMyData();
      saveFile(blob, name);
      setSavedName(name);
    } catch (err) {
      handleError(err);
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, savedName, download };
}

// 받은 내용을 브라우저의 내려받기 폴더에 저장한다
// 서버 주소로 바로 이동하지 않는 이유: 로그인이 끝났을 때 오류 글자만 있는 화면으로 넘어가지 않게 하려고
function saveFile(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob); // 브라우저 안에서만 쓰는 임시 주소
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url); // 다 썼으니 임시 주소를 지운다
}
