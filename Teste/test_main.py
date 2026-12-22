import html

from fastapi.testclient import TestClient

import main


client = TestClient(main.app)


def setup_function() -> None:
    main.latest_payload = None
    main.latest_received_at = None


def test_homepage_reports_no_received_json_initially() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Nenhum JSON recebido ainda" in response.text


def test_received_json_is_confirmed_and_shown_on_homepage() -> None:
    payload = {"origem": "computador local", "valor": 123}

    post_response = client.post("/api/receive", json=payload)
    page_response = client.get("/")

    assert post_response.status_code == 200
    assert post_response.json()["status"] == "received"
    assert "received_at" in post_response.json()
    assert page_response.status_code == 200
    page_text = html.unescape(page_response.text)
    assert '"origem": "computador local"' in page_text
    assert '"valor": 123' in page_text


def test_json_null_is_shown_as_a_received_payload() -> None:
    post_response = client.post("/api/receive", content="null")

    page_response = client.get("/")

    assert post_response.status_code == 200
    assert "Nenhum JSON recebido ainda" not in page_response.text
    assert "null" in html.unescape(page_response.text)


def test_homepage_escapes_html_in_received_json() -> None:
    client.post("/api/receive", json={"texto": "<script>alert(1)</script>"})

    response = client.get("/")

    assert "&lt;script&gt;" in response.text
    assert "<script>" not in response.text


def test_invalid_json_returns_bad_request() -> None:
    response = client.post(
        "/api/receive",
        content=b"{invalid",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 400


def test_payload_over_one_mib_returns_payload_too_large() -> None:
    response = client.post(
        "/api/receive",
        content=b'"' + b"a" * (1_048_576 + 1) + b'"',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 413
