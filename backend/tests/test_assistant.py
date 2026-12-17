"""Use the SDK's message schema with an in-memory provider, never the network."""

import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from openai import OpenAIError
from openai.types.chat import ChatCompletionMessage

from app import assistant

CHAT = "/api/v1/assistant/chat"
QUESTION = {"message": "Сколько заработали?"}


@pytest.fixture
def provider(monkeypatch):
    for key in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.setenv(key, "test-only")
    sdk = MagicMock()
    monkeypatch.setattr(assistant, "OpenAI", sdk)
    yield sdk.return_value.chat.completions.create
    sdk.return_value.close.assert_called_once()


def reply(*tools):
    calls = [
        {
            "type": "function",
            "id": f"tool_{i}",
            "function": {"name": name, "arguments": args},
        }
        for i, (name, args) in enumerate(tools)
    ]
    message = ChatCompletionMessage(
        role="assistant", tool_calls=calls or None, content=None if calls else "Ответ"
    )
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_chat_executes_tools_and_feeds_results_back(client, provider):
    provider.side_effect = [
        reply(("get_financial_summary", "{}"), ("get_expense_breakdown", "{}")),
        reply(),
    ]
    response = client.post(
        CHAT, json=QUESTION | {"date_from": "2026-12-06", "date_to": "2026-12-06"}
    )
    assert response.status_code == 200
    first, second = provider.call_args_list
    assert first.kwargs["tool_choice"] == "required"
    assert second.kwargs["tool_choice"] == "auto"
    messages = second.kwargs["messages"]
    assert [m["role"] for m in messages] == [
        "system",
        "user",
        "assistant",
        "tool",
        "tool",
    ]
    for n, result in enumerate(response.json()["tools"]):
        assert messages[3 + n]["tool_call_id"] == f"tool_{n}"
        assert json.loads(messages[3 + n]["content"]) == result["result"]
    summary, expenses = response.json()["tools"]
    assert Decimal(summary["result"]["data"]["profit"]) == 200
    assert Decimal(expenses["result"]["data"]["commission"]) == 150


@pytest.mark.parametrize(
    "tools",
    [
        [],
        [("update_sale", "{}")],
        [("get_financial_summary", '{"unrecognized": true}')],
    ],
)
def test_no_answer_without_valid_source(client, provider, tools):
    provider.side_effect = [reply(*tools), reply()]
    response = client.post(CHAT, json=QUESTION)
    assert response.status_code == 502
    if tools:
        assert "error" in json.loads(
            provider.call_args.kwargs["messages"][-1]["content"]
        )


@pytest.mark.parametrize(("batch_size", "rounds"), [(1, 5), (11, 1)])
def test_round_and_tool_limits(client, provider, batch_size, rounds):
    provider.return_value = reply(*[("get_inventory", "{}")] * batch_size)
    assert client.post(CHAT, json=QUESTION).status_code == 502
    assert provider.call_count == rounds


def test_provider_failure_does_not_leak_details(client, provider):
    provider.side_effect = OpenAIError("private-error")
    response = client.post(CHAT, json=QUESTION)
    assert response.status_code == 503
    assert "private-error" not in response.text
