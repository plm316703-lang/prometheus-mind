# 나중에 공부할 내용: 계정별 학습 기록

Claude가 작성한 코드에서 개발자가 시연 뒤에 직접 해 볼 내용이다 (0024 8항). 한 번에 하나씩 한다.
돌리기 전에 예상 결과를 먼저 적는다.

## 1. 내 기록만 읽기

- [ ] [record_store.py](../../prometheus_mind/record_store.py)의 `_mine()`에서 `where`를 지우면 어떤 테스트가 실패할까?
  예상을 적고 `uv run pytest tests/test_account_records.py`로 확인한 뒤 되돌린다.
- [ ] 중복 금지를 id 하나가 아니라 `user_id`와 id의 묶음으로 건 이유를 자기 말로 쓴다.

## 2. 덮어쓰기 막기

- [ ] 두 기기가 수정 번호 3인 기록을 함께 읽고 저장한다. `update_record()`에서 일어나는 일을 순서대로 적는다.
- [ ] 바뀐 줄이 0개일 때 왜 기록을 한 번 더 찾아볼까?

## 3. 다시 써 보기

- [ ] 다른 날 빈 파일에서 `load_records`, `save_record`, `update_record`를 AI 없이 다시 쓴다.
  테스트를 통과하면 [learned-patterns.md](learned-patterns.md)에 적는다.
- [ ] 거부 테스트를 하나 직접 쓴다. 예: 남의 기록에 복습 결과를 붙이려고 하면 어떻게 될까?
