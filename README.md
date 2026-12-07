# Inbody-game

인바디 체성분(골격근량, 체지방률, 내장지방레벨) 기반 RPG 피트니스 앱 MVP 프로젝트입니다.

## 프로젝트 구조

```text
Inbody-game/
├── app/
│   ├── api/            # FastAPI 라우터 (추후 구현)
│   ├── core/
│   │   ├── config.py   # 환경 설정 및 rules.yaml 로더
│   │   └── database.py # SQLModel 엔진 및 세션
│   ├── models/         # SQLModel DB 모델 (추후 구현)
│   ├── schemas/        # Pydantic 요청/응답 스키마 (추후 구현)
│   ├── services/       # 전투·추세·기록·봉인 엔진 (추후 구현)
│   └── main.py         # FastAPI 엔트리포인트 (/health)
├── tests/
│   └── test_health.py  # 기본 스모크 테스트
├── rules.yaml          # 게임 규칙 및 밸런스 설정
├── pyproject.toml      # 의존성, pytest, ruff 설정
└── .env.example        # 환경 변수 예시
```

## 시작하기

### 1. 환경 변수 설정

```bash
cp .env.example .env
```

### 2. 의존성 설치 (`uv` 권장)

```bash
uv sync
```

> `uv`가 없다면 `pip`로 가상환경을 만들어 설치할 수 있습니다:
> ```bash
> python -m venv .venv
> .venv\Scripts\activate
> pip install -e ".[dev]"
> ```

### 3. 서버 실행 및 Swagger 확인

```bash
uv run uvicorn app.main:app --reload
```

브라우저에서 `http://127.0.0.1:8000/docs` 로 접속하면 Swagger UI를 확인할 수 있습니다.

### 4. 테스트 및 린트

```bash
uv run pytest
uv run ruff check .
```
