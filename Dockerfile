FROM python:3.11-slim

# 작업 디렉토리
WORKDIR /app

# uv 설치
RUN pip install --no-cache-dir uv

# 의존성 파일만 먼저 복사 (캐시 최적화)
COPY pyproject.toml uv.lock ./

# prod 의존성만 설치 (dev 제외)
RUN uv sync --no-dev

# 소스 복사
COPY app ./app

# FastAPI 포트
EXPOSE 8000


CMD ["sleep", "infinity"]
# 실행
# CMD ["/app/.venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]