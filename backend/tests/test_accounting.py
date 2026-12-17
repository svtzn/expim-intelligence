"""Black-box checks against the PDF and independently computed examples."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from app.database import SessionLocal
from app.seed import seed

ROOT = "/api/v1"


def overview(client, **filters):
    response = client.get(ROOT + "/analytics/overview", params=filters)
    assert response.status_code == 200, response.text
    return response.json()


def check(row, **expected):
    for field, value in expected.items():
        actual = row[field]
        assert isinstance(actual, (str, int)), (field, actual)
        assert Decimal(actual) == Decimal(value), (field, actual, value)


def by_date(rows, day):
    return next(row for row in rows if row["date"] == f"2026-12-{day:02}")


@pytest.fixture
def product_a(client):
    return by_date(overview(client)["sales"], 5)["product_id"]


def sale(product_id, **changes):
    return {
        "date": "2026-12-08",
        "product_id": product_id,
        "quantity": 1,
        "marketplace": "wb",
        "unit_price": "1500.55",
        "commission": "150.05",
        "logistics": "50.50",
        "advertising": "10.01",
    } | changes


def receipt(product_id, **changes):
    return {
        "date": "2026-12-02",
        "product_id": product_id,
        "quantity": 1,
        "unit_cost": "500.00",
    } | changes


def write(client, path, body):
    method = client.patch if "/" in path else client.post
    response = method(f"{ROOT}/{path}", json=body)
    assert response.is_success, response.text


def test_reference_report(client):
    report = overview(client)
    assert len(report["sales"]) == len(report["receipts"]) == 3
    check(
        report["summary"],
        revenue=6900,
        cogs=4000,
        commission=690,
        logistics=270,
        advertising=330,
        expenses=1290,
        profit=1610,
        margin="23.33",
        stock_qty=4,
        stock_value=2800,
    )
    assert len(report["products"]) == len(report["marketplaces"]) == 2
    products = {p["product_id"]: p for p in report["products"]}
    check(
        products[by_date(report["sales"], 5)["product_id"]],
        revenue=4500,
        cogs=2800,
        expenses=850,
        profit=850,
        margin="18.89",
    )
    check(
        products[by_date(report["sales"], 7)["product_id"]],
        revenue=2400,
        cogs=1200,
        expenses=440,
        profit=760,
        margin="31.67",
    )
    markets = {m["marketplace"]: m for m in report["marketplaces"]}
    check(
        markets["ozon"],
        revenue=5400,
        cogs=3000,
        expenses=990,
        profit=1410,
        margin="26.11",
    )
    check(
        markets["wb"], revenue=1500, cogs=1000, expenses=300, profit=200, margin="13.33"
    )
    for key in ("daily", "sales", "marketplaces", "products"):
        for field in ("revenue", "profit", "expenses", "cogs"):
            assert sum(Decimal(row[field]) for row in report[key]) == Decimal(
                report["summary"][field]
            )


def test_fifo_allocations_across_marketplaces(client):
    report = overview(client)
    first = by_date(report["sales"], 5)
    second = by_date(report["sales"], 6)
    assert first["marketplace"] != second["marketplace"]
    check(first, cogs=1800, expenses=550, profit=650)
    check(second, cogs=1000, expenses=300, profit=200)
    assert len(first["allocations"]) == 2
    assert len(second["allocations"]) == 1
    check(by_date(first["allocations"], 1), quantity=1, unit_cost=800)
    check(by_date(first["allocations"], 3), quantity=1, unit_cost=1000)
    batch = by_date(report["receipts"], 3)["id"]
    assert (
        by_date(first["allocations"], 3)["batch_id"]
        == second["allocations"][0]["batch_id"]
        == batch
    )
    check(by_date(report["inventory"], 3), remaining=1, value=1000)
    check(by_date(report["inventory"], 4), remaining=3, value=1800)


def test_period_and_channel_filters_do_not_reset_fifo_or_split_shared_stock(client):
    report = overview(
        client, marketplace="wb", date_from="2026-12-06", date_to="2026-12-06"
    )
    assert len(report["sales"]) == 1
    check(
        report["summary"],
        revenue=1500,
        cogs=1000,
        expenses=300,
        profit=200,
        stock_qty=6,
        stock_value=4000,
    )


def test_product_filter(client, product_a):
    report = overview(client, product_id=product_a)
    assert len(report["sales"]) == 2
    check(report["summary"], profit=850, stock_qty=1, stock_value=1000)


def test_empty_period_retains_historical_stock(client):
    report = overview(client, date_from="2026-12-08", date_to="2026-12-08")
    assert report["sales"] == []
    check(
        report["summary"],
        revenue=0,
        profit=0,
        cogs=0,
        expenses=0,
        stock_qty=4,
        stock_value=2800,
    )
    assert report["summary"]["margin"] is None


def test_backdated_receipt_reallocates_future_sales(client, product_a):
    write(client, "receipts", receipt(product_a))
    report = overview(client)
    check(report["summary"], cogs=3500, profit=2110, stock_qty=5, stock_value=3800)
    check(by_date(report["sales"], 5), cogs=1300)
    check(by_date(report["sales"], 6), cogs=1000)
    assert sum(
        Decimal(row["unit_cost"]) * row["quantity"] for row in report["receipts"]
    ) == (
        Decimal(report["summary"]["cogs"]) + Decimal(report["summary"]["stock_value"])
    )


def test_correct_receipt_reprices_every_affected_sale(client, product_a):
    batch = by_date(overview(client)["receipts"], 3)
    write(
        client,
        f"receipts/{batch['id']}",
        receipt(product_a, date=batch["date"], quantity=3, unit_cost="990.50"),
    )
    report = overview(client)
    check(by_date(report["sales"], 5), cogs="1790.50")
    check(by_date(report["sales"], 6), cogs="990.50")
    check(report["summary"], profit=1629, stock_value="2790.50")


def test_sale_and_correction_replace_expenses_without_duplicates(client, product_a):
    write(client, "sales", sale(product_a))
    report = overview(client)
    new = by_date(report["sales"], 8)
    check(new, cogs=1000, revenue="1500.55", expenses="210.56", profit="289.99")
    check(report["summary"], stock_qty=3, stock_value=1800, profit="1899.99")
    write(client, f"sales/{new['id']}", sale(product_a, advertising="0.01"))
    report = overview(client)
    assert len(report["sales"]) == 4
    check(report["summary"], stock_qty=3, stock_value=1800, profit="1909.99")


def test_same_day_receipts_precede_sales(client, product_a):
    write(client, "sales", sale(product_a, date="2026-12-01"))
    report = overview(client)
    check(by_date(report["sales"], 1), cogs=800)
    check(by_date(report["sales"], 5), cogs=2000)
    check(report["summary"], stock_qty=3, stock_value=1800)


def test_same_day_sale_priority_survives_replay(client, product_a):
    write(client, "receipts", receipt(product_a, date="2026-12-08", unit_cost="100.00"))
    write(client, "sales", sale(product_a))
    write(client, "sales", sale(product_a, marketplace="ozon"))
    rows = overview(client, date_from="2026-12-08")["sales"]
    assert len(rows) == 2
    expected = {"wb": 1000, "ozon": 100}
    for row in rows:
        detail = client.get(f"{ROOT}/sales/{row['id']}")
        assert detail.status_code == 200
        assert detail.json() == row
        check(row, cogs=expected[row["marketplace"]])


def test_invalid_period(client):
    response = client.get(
        ROOT + "/analytics/overview",
        params={"date_from": "2026-12-06", "date_to": "2026-12-05"},
    )
    assert response.status_code == 400


def test_sale_cannot_switch_products(client):
    before = overview(client)
    original = by_date(before["sales"], 5)
    other = by_date(before["sales"], 7)
    response = client.patch(
        f"{ROOT}/sales/{original['id']}",
        json=sale(other["product_id"], marketplace=other["marketplace"]),
    )
    assert response.status_code == 409
    assert overview(client) == before


def test_last_item_cannot_be_sold_twice(client, product_a):
    def submit(market):
        return client.post(ROOT + "/sales", json=sale(product_a, marketplace=market))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, ("ozon", "wb")))
    assert sum(r.is_success for r in results) == 1
    assert sum(r.status_code == 409 for r in results) == 1
    check(overview(client)["summary"], stock_qty=3, stock_value=1800, profit="1899.99")


@pytest.mark.parametrize(
    ("day", "qty"), [("2026-12-08", 2), ("2026-11-30", 1), ("2026-12-04", 2)]
)
def test_insufficient_stock_now_or_later_is_atomic(client, product_a, day, qty):
    before = overview(client)
    response = client.post(
        ROOT + "/sales", json=sale(product_a, date=day, quantity=qty)
    )
    assert response.status_code == 409, response.text
    assert overview(client) == before


def test_invalid_receipt_edit_is_atomic(client, product_a):
    before = overview(client)
    batch = by_date(before["receipts"], 3)
    response = client.patch(
        f"{ROOT}/receipts/{batch['id']}", json=receipt(product_a, date=batch["date"])
    )
    assert response.status_code == 409, response.text
    assert overview(client) == before


@pytest.mark.parametrize(
    "changes",
    [
        {"quantity": 0},
        {"quantity": -1},
        {"quantity": "0.5"},
        {"unit_price": "-1"},
        {"logistics": "-0.01"},
        {"commission": "NaN"},
        {"marketplace": "unknown"},
    ],
)
def test_invalid_sale_does_not_change_data(client, product_a, changes):
    before = overview(client)
    response = client.post(ROOT + "/sales", json=sale(product_a, **changes))
    assert response.status_code == 422, response.text
    assert overview(client) == before


def test_restart_does_not_overwrite_changes(client, product_a):
    write(client, "sales", sale(product_a))
    before = overview(client)
    with SessionLocal() as db:
        seed(db)
    assert overview(client) == before


def test_shared_inventory_is_not_reported_as_zero_per_channel_or_day(client):
    data = overview(client)
    for group in ("daily", "marketplaces"):
        for row in data[group]:
            assert "stock_qty" not in row and "stock_value" not in row
    check(data["summary"], stock_qty=4, stock_value=2800)


def test_edit_preserves_omitted_expenses_but_accepts_explicit_zero(client):
    first = by_date(overview(client)["sales"], 5)
    fields = {
        k: first[k]
        for k in ("date", "product_id", "quantity", "marketplace", "unit_price")
    }
    write(client, f"sales/{first['id']}", fields | {"advertising": "0.00"})
    check(
        by_date(overview(client)["sales"], 5),
        commission=300,
        logistics=100,
        advertising=0,
        profit=800,
    )
