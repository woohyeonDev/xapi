from fastapi.testclient import TestClient
from app.main import app
from app.deps import get_user_service


# ✅ mock 서비스
class MockUserService:
    def get_user(self, user_id: int) -> dict:
        return {"id": user_id, "name": "mock-user"}


# ✅ 의존성 override
def override_get_user_service():
    return MockUserService()


# 🔥 FastAPI 공식 방식
app.dependency_overrides[get_user_service] = override_get_user_service

client = TestClient(app)


def test_get_user():
    res = client.get("/users/1")

    assert res.status_code == 200
    assert res.json() == {"id": 1, "name": "mock-user"}
