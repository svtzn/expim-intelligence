import re
from decimal import ROUND_CEILING, Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .analytics import metrics, overview, rounded, totals
from .operations import CATEGORIES, Market, MoneyInput, Problem

Rate = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)]


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: int
    marketplace: Market
    quantity: int | None = Field(default=None, ge=1, le=1000000, strict=True)
    unit_price: MoneyInput | None = None
    unit_cost: MoneyInput | None = None
    commission_rate: Rate | None = None
    logistics: MoneyInput | None = None
    advertising: MoneyInput | None = None
    target_margin: Rate = Decimal(25)


def simulate(db, request):
    data = overview(db, product_id=request.product_id, marketplace=request.marketplace)
    if not data["products"]:
        raise Problem(404, "Товар не найден")
    baseline = data["summary"]
    quantity = sum(s["quantity"] for s in data["sales"])
    notes = [
        "Факт за всю историю выбранной пары. Средние значения округлены до сотых.",
        "Объём задаётся вручную. Реакция спроса и доступный запас не моделируются.",
        "Комиссия пропорциональна выручке, логистика за единицу, реклама за весь объём. Без налогов.",
    ]
    if not quantity:
        notes.append(
            "Нет продаж этой пары. Начальные значения нулевые, укажите условия вручную."
        )
    q = quantity or 1
    revenue = baseline["revenue"]
    inputs = dict(
        quantity=q,
        unit_price=rounded(revenue / q),
        unit_cost=rounded(baseline["cogs"] / q),
        commission_rate=rounded(baseline["commission"] * 100 / revenue)
        if revenue
        else Decimal(0),
        logistics=rounded(baseline["logistics"] / q),
        advertising=baseline["advertising"],
    )
    inputs.update(request.model_dump(exclude_none=True))
    q = inputs["quantity"]
    rev = q * inputs["unit_price"]
    rate = inputs["commission_rate"] / 100
    cogs = q * inputs["unit_cost"]
    ship = q * inputs["logistics"]
    ad = inputs["advertising"]
    result = metrics(rev, cogs, rounded(rev * rate), ship, ad)
    delta = {}
    percent = {}
    for k, v in result.items():
        old = baseline[k]
        change = None if old is None or v is None else v - old
        delta[k] = change
        percent[k] = (
            rounded(change * 100 / abs(old)) if old and change is not None else None
        )
    share = 1 - rate - inputs["target_margin"] / 100
    price = None
    if share > 0:
        price = max(
            Decimal(".01"),
            ((cogs + ship + ad) / (q * share)).quantize(
                Decimal(".01"), rounding=ROUND_CEILING
            ),
        )
        # Account for commission rounded on the whole transaction.
        while price * q * (
            1 - inputs["target_margin"] / 100
        ) < cogs + ship + ad + rounded(price * q * rate):
            price += Decimal(".01")
    return dict(
        inputs=inputs,
        baseline=baseline,
        scenario=result,
        delta=delta,
        percent=percent,
        target_price=price,
        assumptions=notes,
    )


def insights(data, marketplace=None):
    results = []
    for p in data["products"]:
        pid = p["product_id"]
        rows = [s for s in data["sales"] if s["product_id"] == pid]
        if not rows and not any(b["product_id"] == pid for b in data["inventory"]):
            continue

        def add(title, reason, evidence, action, product=p):
            results.append(
                dict(
                    title=f"{product['name']} · {title}",
                    reason=reason,
                    evidence=re.sub(r"(?<=\d)\.(?=\d)", ",", evidence),
                    action=action,
                    product_id=product["product_id"],
                    marketplace=marketplace,
                )
            )

        if p["profit"] < 0:
            add(
                "Убыток",
                "Затраты превышают выручку.",
                f"Прибыль {p['profit']} ₽",
                "Проверить списания и расходы",
            )
        elif p["margin"] is not None and p["margin"] < 20:
            add(
                "Маржа ниже 20%",
                "После себестоимости и расходов остаётся меньше 20 копеек на рубль выручки.",
                f"Маржа {p['margin']}% · прибыль {p['profit']} ₽",
                "Изучить себестоимость и удержания",
            )
        if p["revenue"]:
            for key, label in zip(CATEGORIES, ("Комиссия", "Логистика", "Реклама")):
                share = rounded(p[key] * 100 / p["revenue"])
                if share > 10:
                    add(
                        f"{label} выше 10% выручки",
                        "Превышен порог доли расходов.",
                        f"{p[key]} ₽ · {share}%",
                        "Проверить начисления",
                    )
        oz, wb = [
            totals([s for s in rows if s["marketplace"] == m]) for m in ("ozon", "wb")
        ]
        if oz["revenue"] and wb["revenue"]:
            diff = rounded(
                100 * abs(oz["profit"] / oz["revenue"] - wb["profit"] / wb["revenue"])
            )
            if diff >= 5:
                add(
                    "Разница маржи площадок",
                    "Сравните затраты и стоимость списанных партий. Разница за период не доказывает устойчивую тенденцию.",
                    f"Ozon {oz['margin']}% · WB {wb['margin']}% · разница {diff} п. п.",
                    "Сравнить продажи",
                )
        if not p["stock_qty"]:
            add(
                "Нет остатков",
                "Все доступные партии исчерпаны.",
                "Общий склад · 0 шт.",
                "Проверить план поставок",
            )
        elif len(rows) >= 10 and not marketplace:
            days = (rows[-1]["date"] - rows[0]["date"]).days + 1
            if days >= 30:
                cover = rounded(
                    Decimal(days * p["stock_qty"]) / sum(s["quantity"] for s in rows)
                )
                if cover < 7 or cover > 90:
                    add(
                        "Малый запас" if cover < 7 else "Высокий запас",
                        "Оценка при темпе между первой и последней продажами.",
                        f"Покрытие {cover} дн. · {p['stock_value']} ₽",
                        "Сверить с графиком поставок",
                    )
    return results
