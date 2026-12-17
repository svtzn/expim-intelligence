"""Verify scenarios and deterministic insights without a language provider."""

from decimal import Decimal

import pytest

ROOT = "/api/v1"
SIMULATION = ROOT + "/simulation/calculate"


@pytest.fixture
def report(client):
    return client.get(ROOT + "/analytics/overview").json()


@pytest.fixture
def pair(report):
    sale = next(s for s in report["sales"] if s["date"] == "2026-12-07")
    return {"product_id": sale["product_id"], "marketplace": sale["marketplace"]}


def calculate(client, pair, **fields):
    response = client.post(SIMULATION, json=pair | fields)
    assert response.status_code == 200, response.text
    return response.json()


def test_default_hypothesis_preserves_actuals(client, pair):
    result = calculate(client, pair)
    assert result["assumptions"]
    assert Decimal(result["inputs"]["advertising"]) == 80
    assert Decimal(result["inputs"]["logistics"]) == 60
    assert Decimal(result["inputs"]["commission_rate"]) == 10
    for metric, expected in {
        "revenue": 2400,
        "profit": 760,
        "expenses": 440,
        "cogs": 1200,
        "margin": "31.67",
    }.items():
        assert Decimal(result["baseline"][metric]) == Decimal(expected)
        assert Decimal(result["scenario"][metric]) == Decimal(expected)
        assert Decimal(result["delta"][metric]) == 0


def test_fixed_ad_budget_and_per_unit_logistics(client, pair, report):
    result = calculate(
        client,
        pair,
        quantity=3,
        unit_price="1500.00",
        unit_cost="700.00",
        commission_rate="15",
        logistics="40",
        advertising="120",
        target_margin="33",
    )
    for metric, expected in {
        "revenue": 4500,
        "profit": 1485,
        "expenses": 915,
        "cogs": 2100,
        "margin": 33,
        "commission": 675,
        "logistics": 120,
        "advertising": 120,
    }.items():
        assert Decimal(result["scenario"][metric]) == expected
    assert Decimal(result["delta"]["profit"]) == 725
    assert Decimal(result["percent"]["revenue"]) == Decimal("87.50")
    assert Decimal(result["target_price"]) == 1500
    assert client.get(ROOT + "/analytics/overview").json() == report


def test_target_rounding_and_impossible_target(client, pair):
    result = calculate(client, pair, target_margin="30")
    assert Decimal(result["target_price"]) == Decimal("1166.67")
    assert calculate(client, pair, target_margin="90")["target_price"] is None


def test_invalid_volume(client, pair):
    assert client.post(SIMULATION, json=pair | {"quantity": 0}).status_code == 422


def test_insights_are_deterministic_and_reference_known_data(client, report):
    url = ROOT + "/analytics/insights"
    response = client.get(url)
    assert response.status_code == 200
    insights = response.json()
    assert isinstance(insights, list) and insights
    assert client.get(url).json() == insights
    for item in insights:
        assert all(item[key] for key in ("title", "reason", "evidence", "action"))
        assert item["marketplace"] in ("ozon", "wb", None)
        assert item["product_id"] in [None, *(p["id"] for p in report["catalog"])]


def test_unconfigured_assistant_does_not_invent_answers(client):
    status = client.get(ROOT + "/assistant/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is False
    response = client.post(
        ROOT + "/assistant/chat", json={"message": "Сколько заработали?"}
    )
    assert response.status_code == 503
