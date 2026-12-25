from fastapi import FastAPI
from fastapi.testclient import TestClient
from utils.web_files import WebFiles


def test_browsers_check_pages_but_keep_hashed_files(tmp_path):
    """A new version of the pages shows on the next visit."""
    (tmp_path / "index.html").write_text("page")
    (tmp_path / "_next" / "static").mkdir(parents=True)
    (tmp_path / "_next" / "static" / "app-1a2b.js").write_text("code")
    app = FastAPI()
    app.mount("/", WebFiles(directory=tmp_path, html=True))
    client = TestClient(app)

    page = client.get("/")
    assert page.headers["cache-control"] == "no-cache"
    unchanged = client.get("/", headers={"If-None-Match": page.headers["etag"]})
    assert unchanged.status_code == 304
    assert "immutable" in client.get("/_next/static/app-1a2b.js").headers["cache-control"]
    assert client.get("/_next/static/missing.js").status_code == 404
