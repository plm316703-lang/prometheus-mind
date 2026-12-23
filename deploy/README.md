# 배포 방법

처음 한 번: `deploy/env.example`을 저장소 맨 위에 `.env.production`으로 복사하고 값을 채운다.

```bash
docker compose -f deploy/compose.yml --env-file .env.production up -d --build
```

- 이 서버 안의 MySQL을 쓸 때는 `docker compose` 바로 뒤에 `--profile local-db`를 붙인다. RDS를 쓰면 붙이지 않는다.
- **업데이트:** DB를 백업하고, 새 코드를 받은 뒤 같은 명령을 다시 실행한다. 기록은 DB에 있어 그대로 남는다.
- **상태:** 같은 명령에서 `up -d --build`를 `ps`나 `logs api`로 바꾼다.
- **메일 확인:** `up -d --build` 대신 `exec api python -m prometheus_mind.maintenance test-mail 받을주소`를 붙인다.
- **끄기:** `down`으로 바꾼다. **`-v`를 붙이면 DB까지 지워지므로 붙이지 않는다.**
- api는 하나만 켠다. 공개 전에 남은 일은 [0025](../docs/decisions/0025-security-before-public.md)에 있다.
