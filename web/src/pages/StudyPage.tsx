// 사례 학습 (/study): 기존 StudyView를 그대로 쓴다. 저장하면 홈으로 돌아가 "기록을 저장했습니다"를 보여 준다
import { useNavigate } from "react-router";
import { StudyView } from "../components/StudyView";

export function StudyPage() {
  const navigate = useNavigate();
  return (
    <div className="reading">
      <StudyView onSaved={(record) => navigate("/", { state: { savedId: record.id } })} onCancel={() => navigate("/")} />
    </div>
  );
}
