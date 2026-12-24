import os

os.environ["CHANAKYA_OFFLINE"] = "1"
os.environ["CHANAKYA_DB"] = ":memory:"
os.environ["CHANAKYA_PRIVATE_CASES"] = "/nowhere"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from chanakya.main import app  # noqa: E402
from chanakya.play import duels  # noqa: E402


@pytest.fixture
def web():
    duels._live.clear()
    with TestClient(app) as client:
        yield client


class Player:
    def __init__(self, web, name):
        self.web = web
        made = web.post("/api/players", json={"adult": True, "name": name}).json()
        self.head = {"X-Player-Token": made["token"]}
        self.token, self.n = made["token"], 0

    def get(self, path):
        return self.web.get(f"/api{path}", headers=self.head)

    def post(self, path, **body):
        return self.web.post(f"/api{path}", headers=self.head, json=body)

    def ask(self, where, text, document=None, key=None):
        self.n += 1
        return self.post(f"{where}/ask", key=key or f"key-{self.token[:6]}-{self.n}", text=text, documentId=document).json()


@pytest.fixture
def player(web):
    return lambda name="Farhan": Player(web, name)


@pytest.fixture
def clock(monkeypatch):
    """A clock the test turns by hand."""

    class Clock:
        t = 1_800_000_000.0

        def __call__(self):
            return self.t

        def on(self, seconds):
            self.t += seconds

    c = Clock()
    monkeypatch.setattr(duels, "now", c)
    return c
