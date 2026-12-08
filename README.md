# InBody RPG — 체성분 추세 기반 피트니스 RPG

> **단일 측정값이 아닌 21일 이동평균 추세로 싸우고, 후퇴를 즉시 벌칙으로 연결하지 않는 건강 관리 RPG**

---

## 핵심 아이디어와 철학

- **추세 기반 전투**: 수분·식사·측정 시간대에 따른 일시적 변동에 흔들리지 않도록 최근 21일 이동평균으로 보스 데미지와 반격을 판정합니다.
- **즉시 벌칙 금지**: 단일 측정 후퇴나 첫 번째 추세 후퇴는 경고만 발생하며 피해가 없습니다.
- **성실함의 독립 보상**: 운동·식단·수면(3 중 2 이상) 기록은 체성분 결과와 무관하게 연속 성실일(보호막·칭호)로 보상됩니다.
- **탈진과 회복**: 체력이 0이 되면 반격을 중단하고, 가벼운 회복 퀘스트(물 마시기, 15분 걷기, 7시간 수면)로 복귀할 수 있습니다.
- **봉인과 유지**: 모든 보스를 격파하면 `SEALED` 단계로 전환되며, 매주 월요일 00:10 KST 주간 판정을 통해 유지 주수와 칭호를 획득합니다.

---

## 아키텍처

```mermaid
flowchart LR
    Client["Streamlit Client (client/)"] -->|HTTP + JWT| API["FastAPI (app/api/)"]
    Scheduler["APScheduler Process (app/scheduler/)"] --> Services["Use-case Services (app/services/)"]
    API --> Services
    Services --> Domain["Pure Python Engine (app/domain/)"]
    Services --> DB["Repositories & SQLModel (app/db/)"]
    DB --> Postgres[("PostgreSQL / SQLite")]
```

- **의존 방향**: `api → services → domain`, `services → db` (`domain/`은 FastAPI/SQLModel에 전혀 의존하지 않는 순수 Python).
- **시간 주입**: 모든 엔진/서비스 함수는 `now`/`as_of`를 인자로 받아 결정성과 테스트 용이성을 보장합니다.
- **외부화된 규칙**: 보스·티어·퀘스트·칭호·알림 임계값은 모두 [rules.yaml](file:///c:/Users/user/Inbody-game/rules.yaml)에서 관리합니다.

---

## 빠른 시작 (Docker Compose)

```bash
cp .env.example .env
# .env에서 JWT_SECRET, POSTGRES_PASSWORD 설정 후:
docker compose up --build
```

- API Swagger (개발 모드): `http://localhost:8000/docs`
- Streamlit 클라이언트: `http://localhost:8501`

### 로컬 개발 실행

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
uv run streamlit run client/app.py
```

### 데모 시나리오 시드 (5종)

```bash
python -m app.scripts.seed_demo --reset
# 또는 특정 시나리오만:
python -m app.scripts.seed_demo --reset --scenario sealed
```

시나리오 목록: `battle` (6주 개선 전투 중), `single_drop` (단일 상승 무피해), `exhausted` (탈진 후 회복), `sealed` (4주 봉인 유지 + 칭호), `revived` (2주 이탈 부활).

---

## 규칙 요약 ([rules.yaml](file:///c:/Users/user/Inbody-game/rules.yaml))

| 항목 | 규칙 |
| :--- | :--- |
| **보스 3종** | 지방의 군주(체지방 초과), 근손실의 망령(골격근 미만), 내장의 괴수(내장지방 > 9) |
| **티어 / HP / 공격력** | 이탈도 $d$ 기준 L1~L5, $\text{HP} = \max(50, \text{round}(d_0 \times 1000))$, $\text{ATK} = \text{티어} \times 2$ |
| **데미지 (래칫)** | `best_d` 갱신 시 비례 데미지, 표준 범위 진입 시 격파 (`HP=0`) |
| **반격** | 1회차 경고만, 연속 2회차부터 $\text{ATK} \times (\text{연속 횟수} - 1)$ (보호막 우선 차감) |
| **성실일 보상** | 운동·식단·수면(7h+) 중 2개 이상 → 7일 보호막 +10, 14/30일 칭호 |
| **주간 봉인 판정** | 매주 월요일 00:10 KST, 미측정 주 `SKIPPED`, 1주 이탈 `CRACK_WARNING`, 2주 연속 `REVIVED` |

---

## 주요 설계 결정

1. **캐릭터 상태 2축 분리**: `CharacterStatus`(`ACTIVE`/`EXHAUSTED`)와 `CharacterPhase`(`BATTLE`/`SEALED`)를 분리해 봉인 중 탈진 조합을 깔끔히 표현했습니다.
2. **래칫(Ratchet) 보스 HP**: 보스 HP는 회복되지 않으며 후퇴의 대가는 반격으로만 치러 성취감을 보존합니다.
3. **밀린 주 일괄·결정적 처리**: 스케줄러가 중단돼도 `sealed_on` 이후 누락된 주를 오래된 순으로 주당 1트랜잭션으로 판정하며, `as_of`를 해당 주 일요일로 고정합니다.
4. **웹과 스케줄러 프로세스 분리**: 멀티 워커 환경에서 배치가 중복 실행되지 않도록 `api`와 `scheduler(replicas: 1)`를 분리했습니다.

---

## 테스트 전략 및 품질 검증

- **핵심 요구사항 고정 (`@pytest.mark.core_requirement`)**: 티어×악화폭 표, Hypothesis 속성 테스트, 번갈아 후퇴·탈진 구조 보장을 CI 첫 단계에서 검증
- **도메인 커버리지 95%+**: 순수 Python 엔진(`app/domain`)을 DB 없이 단위 테스트
- **서비스/마이그레이션 통합 테스트**: 인메모리 SQLite + `alembic upgrade head`/`downgrade base` PostgreSQL 검증
- **클라이언트 테스트**: `httpx.MockTransport` 및 `streamlit.testing.v1.AppTest`

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -m core_requirement
uv run pytest tests/domain --cov=app/domain --cov-fail-under=95
uv run pytest -v
```

---

## 고지 및 라이선스

> 이 앱은 건강 관리 동기를 돕기 위한 게임형 도구이며, 의학적 진단·치료·상담을 제공하지 않습니다. 건강 상태나 운동·식단 변경에 대한 판단은 의사 등 전문가와 상의하세요.
