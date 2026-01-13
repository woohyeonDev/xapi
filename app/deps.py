class UserService:
    def get_user(self, user_id: int) -> dict:
        # 실제로는 DB 조회라고 가정
        return {"id": user_id, "name": "real-user"}


def get_user_service() -> UserService:
    return UserService()
