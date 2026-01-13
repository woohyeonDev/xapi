from fastapi import Depends, FastAPI
from app.deps import get_user_service, UserService

app = FastAPI(title="FastAPI + uv")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def root():
    return {"message": "Hello FastAPI"}


@app.get("/users/{user_id}")
def get_user(
    user_id: int,
    user_service: UserService = Depends(get_user_service),
):
    return user_service.get_user(user_id)
