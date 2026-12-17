from unittest.mock import MagicMock

from app import connection

URL = "/api/v1/assistant/connection"
STATUS = "/api/v1/assistant/status"


def test_connection(client, monkeypatch):

    monkeypatch.setattr(
        connection, "getaddrinfo", lambda *a: [(0, 0, 0, 0, ("8.8.8.8", 443))]
    )
    provider = MagicMock()
    monkeypatch.setattr(connection, "OpenAI", provider)
    create = provider.return_value.__enter__.return_value.chat.completions.create
    create.return_value.choices[0].message.tool_calls[0].function.name = "ping"
    payload = dict(
        base_url="https://example.com/v1", model="model-x", api_key="test-key-only"
    )
    result = client.put(URL, json=payload)
    assert result.status_code == 200 and result.json()["source"] == "ui"
    assert payload["api_key"] not in result.text + client.get(STATUS).text
    assert connection.current()["api_key"] == payload["api_key"]
    create.return_value.choices[0].message.tool_calls = []
    assert client.put(URL, json=payload | {"api_key": "replacement"}).status_code == 422
    assert connection.current()["api_key"] == payload["api_key"]
    assert client.delete(URL).json()["enabled"] is False
    assert not connection.location().exists()


def test_bad_input(client):
    for url in [
        "not-a-url",
        "http://example.org",
        "https://127.0.0.1",
        "https://example.org/?x=1",
    ]:
        resp = client.put(URL, json=dict(base_url=url, model="x", api_key="never-echo"))
        assert resp.status_code == 422 and "never-echo" not in resp.text


def test_local_discovery_and_tool_check(client, monkeypatch):
    monkeypatch.setenv("LMSTUDIO_PORT", "1234")
    provider = MagicMock()
    monkeypatch.setattr(connection, "OpenAI", provider)
    sdk = provider.return_value.__enter__.return_value
    sdk.models.list.return_value.data = [
        MagicMock(id="gpt-oss-20b"),
        MagicMock(id="text-embedding-test"),
    ]
    payload = {"provider": "lmstudio"}
    models = client.post("/api/v1/assistant/models", json=payload)
    assert models.json() == {"models": ["gpt-oss-20b"]}
    assert provider.call_args.kwargs["base_url"].endswith(":1234/v1")
    assert client.get(STATUS).json()["enabled"] is False
    create = sdk.chat.completions.create
    create.return_value.choices[0].message.tool_calls[0].function.name = "ping"
    saved = client.put(URL, json=payload | {"model": "gpt-oss-20b"})
    assert saved.json()["enabled"] and saved.json()["provider"] == "lmstudio"
    assert "tool_choice" not in create.call_args.kwargs
    client.delete(URL)


def test_provider_addresses_and_key_requirements(client, monkeypatch):
    monkeypatch.setenv("OLLAMA_PORT", "11434")
    urls = client.get("/api/v1/assistant/providers").json()
    assert urls["ollama"].endswith(":11434/v1")
    for name in ("openai", "openrouter", "deepseek"):
        assert urls[name].startswith("https://")
        assert (
            client.post("/api/v1/assistant/models", json={"provider": name}).status_code
            == 422
        )
    body = connection.Endpoint(provider="ollama", base_url="http://example.com:1234/v1")
    assert connection.credentials(body)["base_url"] == urls["ollama"]
    resp = client.post(
        "/api/v1/assistant/models", json={"provider": "bad", "api_key": "never-echo"}
    )
    assert resp.status_code == 422 and "never-echo" not in resp.text
