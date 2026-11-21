from fastapi.testclient import TestClient

from app import content
from app.main import app
from app.security.ratelimit import limiter


def demo_client() -> TestClient:
    """Клиент, у которого открыты сессии всех героев — как пять вкладок демо (Б5: без сессии данные героя закрыты)."""
    client = TestClient(app)
    for persona_id in content.personas():
        assert client.post("/api/session", json={"persona_id": persona_id}).status_code == 200
    # Модули создают клиентов при импорте, а у TestClient один IP: без сброса упрёмся в лимит открытия сессий
    limiter.clear()
    return client
