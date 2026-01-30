# FastAPI App

## 시작하기

### 설치

```bash
# 의존성 설치
uv sync

# 개발 의존성 포함 설치
uv sync --dev
```

### 환경 변수 설정

`.env` 파일 생성:

```bash
DATABASE_URL=postgresql+asyncpg://postgres:1234@localhost:5432/postgres
```

### 서버 실행

```bash
# 개발 서버 실행 (자동 리로드)
uv run uvicorn app.main:app --reload

# 포트 지정
uv run uvicorn app.main:app --reload --port 3000

# 호스트 지정 (외부 접속 허용)
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### API 문서

서버 실행 후 접속:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Database Migration Guide

### 1. DB에서 모델 코드 생성 (DB -> Code)

기존 데이터베이스 스키마를 SQLAlchemy 모델로 변환합니다.

```bash
# sqlacodegen 설치
uv add sqlacodegen

# DB에서 모델 생성
uv run sqlacodegen postgresql://postgres:1234@34.84.195.185:5432/postgres --outfile app/models/generated.py
uv run sqlacodegen postgresql://postgres:2kw1PgV3vo@postgres-postgresql.infra:5432/postgres --outfile app/models/generated.py
```

생성 후 `app/models/generated.py`에서 Base import를 수정해야 합니다:

```python
# 변경 전
from sqlalchemy.orm import DeclarativeBase
class Base(DeclarativeBase):
    pass

# 변경 후
from app.core.base import Base
```

### 2. 코드에서 DB로 마이그레이션 (Code -> DB)

#### 새 마이그레이션 생성

```bash
# 모델 변경사항 감지 후 마이그레이션 파일 자동 생성
uv run alembic revision --autogenerate -m "마이그레이션 설명"
```

#### 마이그레이션 적용

```bash
# 최신 버전으로 업그레이드
uv run alembic upgrade head

# 한 단계씩 업그레이드
uv run alembic upgrade +1
```

#### 마이그레이션 롤백

```bash
# 한 단계 롤백
uv run alembic downgrade -1

# 특정 버전으로 롤백
uv run alembic downgrade <revision_id>

# 초기 상태로 롤백
uv run alembic downgrade base
```

#### 마이그레이션 상태 확인

```bash
# 현재 버전 확인
uv run alembic current

# 마이그레이션 히스토리 확인
uv run alembic history
```

### 3. 주의사항

- `env.py`에서 모델을 import해야 autogenerate가 변경사항을 감지합니다
- 새 모델 추가 시 `migrations/env.py`에 import 추가 필요:
  ```python
  from app.models.generated import Statements  # 모델 import
  ```
- DB URL 설정: `migrations/env.py`의 `get_url()` 함수 수정

## Development Tools

### Black (코드 포매터)

```bash
# 전체 코드 포맷팅
uv run black .

# 특정 파일/폴더 포맷팅
uv run black app/

# 변경사항 미리보기 (실제 수정 안함)
uv run black --check .

# diff 형식으로 변경사항 확인
uv run black --diff .
```

### Ruff (린터)

```bash
# 린트 검사
uv run ruff check .

# 자동 수정 가능한 오류 수정
uv run ruff check --fix .

# 특정 파일/폴더 검사
uv run ruff check app/

# 포맷팅 (black 대체 가능)
uv run ruff format .
```

### Pytest (테스트)

```bash
# 전체 테스트 실행
uv run pytest

# 상세 출력
uv run pytest -v

# 특정 파일 테스트
uv run pytest tests/test_example.py

# 특정 함수 테스트
uv run pytest tests/test_example.py::test_function_name

# 키워드로 테스트 필터링
uv run pytest -k "keyword"

# 첫 번째 실패에서 중단
uv run pytest -x

# 마지막 실패한 테스트만 재실행
uv run pytest --lf

# 커버리지 리포트 (pytest-cov 필요)
uv run pytest --cov=app
```
