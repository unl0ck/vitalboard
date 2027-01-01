from pathlib import Path

from fastapi.testclient import TestClient

from vitalboard.app import create_app
from vitalboard.config import get_settings


def test_built_frontend_is_served(tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>App</p>")
    (tmp_path / "assets" / "a.js").write_text("1")
    (tmp_path.parent / "secret.txt").write_text("geheim")
    settings = get_settings().model_copy(update={"static_dir": tmp_path})
    client = TestClient(create_app(settings))

    assert client.get("/messwerte/steps").text == "<p>App</p>"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/assets/fehlt.js").status_code == 404
    assert client.get("/api/fehlt").status_code == 404
    assert "geheim" not in client.get("/%2e%2e/secret.txt").text
