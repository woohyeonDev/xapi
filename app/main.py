import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.domains.xapi.statement.api import router as statements_router
from app.domains.xapi.activity.api import router as activities_router
from app.domains.xapi.agent.api import router as agents_router
from app.domains.xapi.activity_profile.api import router as activity_profile_router
from app.domains.xapi.activity_state.api import router as activity_state_router
from app.domains.xapi.agent_profile.api import router as agent_profile_router
from app.domains.xapi.about.api import router as about_router

from app.domains.xapi_v2.statement.api import router as statements_v2_router
from app.domains.xapi_v2.activity.api import router as activities_v2_router
from app.domains.xapi_v2.agent.api import router as agents_v2_router
from app.domains.xapi_v2.activity_profile.api import router as activity_profile_v2_router
from app.domains.xapi_v2.activity_state.api import router as activity_state_v2_router
from app.domains.xapi_v2.agent_profile.api import router as agent_profile_v2_router
from app.domains.xapi_v2.about.api import router as about_v2_router
from app.exceptions import XAPIVersionMissing

# 1. 기존의 모든 로거 레벨을 위로 올림 (경고 이상만 출력)
logging.basicConfig(level=logging.WARNING)

# 2. 개별 로거 설정
loggers = ["sqlalchemy.engine", "uvicorn", "uvicorn.access", "uvicorn.error", "fastapi"]

for logger_name in loggers:
    logging.getLogger(logger_name).setLevel(logging.WARNING)

# 3. 내 앱의 로그만 INFO로 설정
my_app_logger = logging.getLogger("app")
my_app_logger.setLevel(logging.INFO)

# 4. 파일 핸들러 추가 (선택사항)
# file_handler = logging.FileHandler("logs/server.log", encoding="utf-8")
# file_handler.setFormatter(
#     logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
# )
# my_app_logger.addHandler(file_handler)

app = FastAPI(title="xAPI LRS")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """xAPI 사양에 따라 유효성 검증 오류 시 400 Bad Request 반환"""
    return JSONResponse(
        status_code=400,
        content={"error": exc.errors(), "body": exc.body},
    )


# xAPI Routers
app.include_router(statements_router, prefix="/xapi")
app.include_router(activities_router, prefix="/xapi")
app.include_router(agents_router, prefix="/xapi")
app.include_router(activity_profile_router, prefix="/xapi")
app.include_router(activity_state_router, prefix="/xapi")
app.include_router(agent_profile_router, prefix="/xapi")
app.include_router(about_router, prefix="/xapi")

# xAPI v2 Routers
app.include_router(statements_v2_router, prefix="/xapi/v2")
app.include_router(activities_v2_router, prefix="/xapi/v2")
app.include_router(agents_v2_router, prefix="/xapi/v2")
app.include_router(activity_profile_v2_router, prefix="/xapi/v2")
app.include_router(activity_state_v2_router, prefix="/xapi/v2")
app.include_router(agent_profile_v2_router, prefix="/xapi/v2")
app.include_router(about_v2_router, prefix="/xapi/v2")

from fastapi.responses import JSONResponse


@app.exception_handler(XAPIVersionMissing)
async def xapi_version_exception_handler(request: Request, exc: XAPIVersionMissing):
    # Fallback to "1.0.3" if header is missing or invalid
    req_version = request.headers.get("X-Experience-API-Version", "1.0.3")
    return JSONResponse(
        status_code=400,
        content={"detail": "Bad Request"},
        headers={"X-Experience-API-Version": req_version},
    )


@app.middleware("http")
async def add_xapi_version_header(request: Request, call_next):
    response = await call_next(request)
    # Ensure we don't set None as a header value
    version = request.headers.get("X-Experience-API-Version", "1.0.3")
    # Normalize version to full 3-part format (xAPI spec XAPI-00333)
    if version == "2.0":
        version = "2.0.0"
    response.headers["X-Experience-API-Version"] = version
    return response

@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "xAPI LRS Server is running",
        "status": "success",
        "docs": "/docs"
    }
