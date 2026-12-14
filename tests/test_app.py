from io import BytesIO
from pathlib import Path

import numpy as np

from app import app
from fixtures import make_case
from scanner import decode, scan


def test_readable():
    photo, expected = make_case("clean", 10000)
    assert decode(photo) == {expected}
    result = scan(photo)
    assert (result.status, result.value) == ("direct", expected)


def test_severely_covered():
    photo, _ = make_case("occluded", 15000)
    result = scan(photo)
    assert (result.status, result.value) == ("no_read", None)


def test_multiple_labels_abstains():
    first, _ = make_case("clean", 10001)
    second, _ = make_case("clean", 10002)
    photo = np.vstack((first, second))
    assert len(decode(photo)) == 2
    assert scan(photo).status == "multiple"


def test_blank():
    assert scan(np.full((200, 320), 240, np.uint8)).status == "no_read"


def test_examples_via_http():
    with app.test_client() as client:
        assert client.get("/").status_code == 200
        for name, phrase in (
            ("clean", b"Read on first pass"),
            ("rescue", b"Recovered on second pass"),
            ("covered", b"Couldn"),
        ):
            response = client.post("/", data={"example": name})
            assert response.status_code == 200
            assert phrase in response.data
        assert b"Image used for the successful retry" in client.post("/", data={"example": "rescue"}).data


def test_upload_via_http():
    with app.test_client() as client:
        photo = Path(__file__).resolve().parents[1] / "examples" / "clean.png"
        response = client.post("/", data={"photo": (BytesIO(photo.read_bytes()), "clean.png")})
        assert response.status_code == 200
        assert b"DEMO-010000" in response.data
        response = client.post("/", data={"photo": (BytesIO(b"invalid image"), "bad.png")})
        assert response.status_code == 400
        assert b"Could not read this image" in response.data
        response = client.post("/", data={"photo": (BytesIO(b"x" * (9 << 20)), "large.png")})
        assert response.status_code == 413
