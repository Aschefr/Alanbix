"""The data folder is not public: only the image and info-file folders are served under /data."""
import os

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def client():
    return TestClient(main.app)


@pytest.fixture
def secret_files():
    """Files that sit in the data folder and must never be served."""
    made = []
    for name in ("alanbix.db", ".secret_key", "vapid_keys.json", "backup-test.tgz"):
        path = os.path.join(main.DATA_DIR, name)
        if not os.path.exists(path):
            with open(path, "wb") as f:
                f.write(b"not for visitors")
            made.append(path)
    yield
    for path in made:
        os.remove(path)


@pytest.mark.parametrize("url", [
    "/data/alanbix.db",
    "/data/.secret_key",
    "/data/vapid_keys.json",
    "/data/backup-test.tgz",
    "/data/i18n/fr.json",
    "/data/",
    "/data/avatars/../alanbix.db",
    "/data/avatars/%2e%2e/alanbix.db",
    "/data/avatars/..%2falanbix.db",
    "/data/chat_images/..%2f..%2falanbix.db",
])
def test_private_data_is_not_served(client, secret_files, url):
    for method in (client.get, client.head):
        res = method(url)
        assert res.status_code == 404, (method, url)
        assert b"not for visitors" not in res.content


@pytest.mark.parametrize("folder", ("avatars", "chat_images", "game_images", "info_files"))
def test_public_folders_are_still_served(client, folder):
    path = os.path.join(main.DATA_DIR, folder, "exposure_test.txt")
    with open(path, "wb") as f:
        f.write(b"shown in the app")
    try:
        res = client.get(f"/data/{folder}/exposure_test.txt")
        assert res.status_code == 200
        assert res.content == b"shown in the app"
    finally:
        os.remove(path)


def test_nested_chat_images_are_served(client):
    folder = os.path.join(main.DATA_DIR, "chat_images", "public")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "exposure_test.png")
    with open(path, "wb") as f:
        f.write(b"png")
    try:
        assert client.get("/data/chat_images/public/exposure_test.png").status_code == 200
    finally:
        os.remove(path)
