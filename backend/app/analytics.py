from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from sqlalchemy import Date, bindparam, select, text

from .models import Allocation, Batch, Money, Product, Sale
from .operations import CATEGORIES, Problem

REPORT = (
    text((Path(__file__).parent / "queries/financial_report.sql").read_text())
    .bindparams(bindparam("start", type_=Date), bindparam("finish", type_=Date))
    .columns(
        date=Date,
        unit_price=Money,
        cogs=Money,
        commission=Money,
        logistics=Money,
        advertising=Money,
    )
)


def rounded(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def metrics(revenue, cogs, commission, logistics, advertising):
    expenses = commission + logistics + advertising
    profit = revenue - cogs - expenses
    return dict(
        revenue=revenue,
        cogs=cogs,
        commission=commission,
        logistics=logistics,
        advertising=advertising,
        expenses=expenses,
        profit=profit,
        margin=rounded(profit * 100 / revenue) if revenue else None,
    )


def totals(rows, stock=None):
    result = metrics(
        *(
            sum((r[k] for r in rows), Decimal("0.00"))
            for k in ("revenue", "cogs", *CATEGORIES)
        )
    )
    if stock is not None:
        result.update(
            stock_qty=sum(b["remaining"] for b in stock),
            stock_value=sum((b["value"] for b in stock), Decimal("0.00")),
        )
    return result


def overview(db, date_from=None, date_to=None, product_id=None, marketplace=None):
    start, finish = date_from or date.min, date_to or date.max
    if start > finish:
        raise Problem(400, "Начало периода позже окончания")
    catalog = [
        dict(id=p.id, name=p.name, sku=p.sku)
        for p in db.scalars(select(Product).order_by(Product.id))
    ]
    names = {
        p["id"]: p["name"]
        for p in catalog
        if product_id is None or p["id"] == product_id
    }
    stock = {}
    for b in db.scalars(
        select(Batch)
        .where(Batch.date <= finish, Batch.product_id.in_(names.keys()))
        .order_by(Batch.date, Batch.id)
    ):
        stock[b.id] = dict(
            id=b.id,
            date=b.date,
            product_id=b.product_id,
            name=names[b.product_id],
            quantity=b.quantity,
            unit_cost=b.unit_cost,
            remaining=b.quantity,
        )
    allocations = {}
    for a in db.scalars(
        select(Allocation)
        .join(Sale)
        .where(Sale.date <= finish, Allocation.batch_id.in_(stock.keys()))
    ):
        b = stock[a.batch_id]
        b["remaining"] -= a.quantity
        allocations.setdefault(a.sale_id, []).append(
            dict(
                batch_id=a.batch_id,
                date=b["date"],
                quantity=a.quantity,
                unit_cost=a.unit_cost,
            )
        )
    inventory = list(stock.values())
    for b in inventory:
        b["value"] = b["remaining"] * b["unit_cost"]
    sales = []
    for r in db.execute(REPORT, dict(start=start, finish=finish)).mappings():
        if r.product_id not in names or (marketplace and marketplace != r.marketplace):
            continue
        row = dict(r)
        row.update(
            metrics(
                r.quantity * r.unit_price,
                r.cogs,
                r.commission,
                r.logistics,
                r.advertising,
            )
        )
        row.update(
            name=names[r.product_id],
            allocations=sorted(
                allocations[r.id], key=lambda a: (a["date"], a["batch_id"])
            ),
        )
        sales.append(row)

    def group(key):
        groups = {}
        for s in sales:
            groups.setdefault(s[key], []).append(s)
        return [{key: v, **totals(rows)} for v, rows in groups.items()]

    return dict(
        summary=totals(sales, inventory),
        sales=sales,
        inventory=inventory,
        catalog=catalog,
        receipts=[b for b in inventory if b["date"] >= start],
        daily=group("date"),
        marketplaces=group("marketplace"),
        products=[
            dict(
                product_id=pid,
                name=name,
                **totals(
                    [s for s in sales if s["product_id"] == pid],
                    [b for b in inventory if b["product_id"] == pid],
                ),
            )
            for pid, name in names.items()
        ],
    )
