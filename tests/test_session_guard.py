from app.services.session_service import SessionOwnershipError, SessionService


class FakeSession:
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


class FakeDB:
    def __init__(self) -> None:
        self.sessions = {"session-1": FakeSession("user-a")}

    def get(self, model, session_id: str):
        return self.sessions.get(session_id)

    def add(self, item) -> None:
        self.added = item

    def flush(self) -> None:
        pass


def test_session_guard_rejects_cross_user_access() -> None:
    service = SessionService(FakeDB())

    try:
        service.get_or_create_session(user_id="user-b", session_id="session-1")
    except SessionOwnershipError:
        assert True
        return

    assert False, "Expected SessionOwnershipError"
