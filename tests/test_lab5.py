import os
import subprocess
import sys
from src.analytics import get_stats
from src.app import create_app


def _client(tmp_path):
    app = create_app(db_url=f"sqlite:///{tmp_path / 'test.db'}", seed=True)
    app.config["TESTING"] = True
    return app.test_client()


class TestDatabaseApiAndWeb:
    def test_web_pages_and_forms(self, tmp_path):
        c = _client(tmp_path)
        assert c.get("/").status_code == 200
        assert c.get("/apidocs/").status_code == 200
        assert c.get("/?date=2026-12-02&tag=тест&sort=date_asc&q=Граничный").status_code == 200
        res = c.post("/", data={
            "title": "Из формы", "calc_date": "2026-12-02",
            "tags": "тест, , учебная", "note": "Ок", "matrix": "-1 2\n-3 4",
        })
        assert res.status_code == 302
        assert c.post("/", data={"title": "Bad", "matrix": "abc"}).status_code == 200
        assert c.post("/settings", data={
            "indexing_mode": "1", "default_sort": "neg_desc", "only_negative": "on",
        }).status_code == 302
        assert c.post("/delete/1").status_code == 302

    def test_rest_api_crud(self, tmp_path):
        c = _client(tmp_path)
        assert c.get("/api/calculations").get_json()["count"] == 5
        r_post = c.post("/api/calculations", json={
            "title": "API тест", "matrix": [[-1, 2, -3], [-4, 5, -6]],
            "calc_date": "2026-12-02", "tags": ["тест"],
        })
        assert r_post.status_code == 201
        cid = r_post.get_json()["id"]
        assert r_post.get_json()["negative_cols"] == [0, 2]
        assert c.get(f"/api/calculations/{cid}").status_code == 200
        r_put = c.put(f"/api/calculations/{cid}", json={
            "title": "Обновлён", "calc_date": "2026-12-03",
            "note": "Новое", "tags": ["лаба"], "matrix": [[1, 2], [3, 4]],
        })
        assert r_put.status_code == 200
        assert r_put.get_json()["negative_cols"] == []
        assert c.delete(f"/api/calculations/{cid}").status_code == 200
        assert c.get(f"/api/calculations/{cid}").status_code == 404

    def test_api_errors_settings_and_analytics(self, tmp_path):
        c = _client(tmp_path)
        assert c.post("/api/calculations", json={}).status_code == 400
        assert c.put("/api/calculations/999", json={"title": "x"}).status_code == 404
        assert c.put("/api/calculations/1", json={"matrix": []}).status_code == 400
        assert c.delete("/api/calculations/999").status_code == 404
        r_set = c.put("/api/settings", json={
            "indexing_mode": 1, "default_sort": "date_asc", "only_negative": True
        })
        assert r_set.get_json()["indexing_mode"] == 1
        assert c.get("/api/settings").get_json()["only_negative"] is True
        assert c.get("/api/analytics").get_json()["total"] == 5
        assert get_stats([])["total"] == 0

    def test_alembic_migrations(self, tmp_path):
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{tmp_path / 'mig.db'}"
        res = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=env, capture_output=True, text=True, check=False,
        )
        assert res.returncode == 0, res.stderr
