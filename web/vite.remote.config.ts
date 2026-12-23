// ./run.sh --remote가 쓰는 화면 서버(vite preview) 설정. 완성된 dist/만 보여 주고, 나머지(/api 프록시 등)는 기본 설정과 같다.
import { mergeConfig } from "vite";
import base from "./vite.config";

export default mergeConfig(base, {
  // Vite는 모르는 주소로 온 요청을 막는다. Tailscale이 넘겨주는 https://<맥 이름>.<내 네트워크>.ts.net 주소만 더 허용한다
  preview: { allowedHosts: [".ts.net"] },
});
