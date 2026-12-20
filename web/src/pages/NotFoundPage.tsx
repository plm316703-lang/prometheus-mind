// 없는 주소일 때
import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <div className="reading">
      <h1 className="page-title">찾을 수 없는 화면입니다</h1>
      <Link to="/">홈으로</Link>
    </div>
  );
}
