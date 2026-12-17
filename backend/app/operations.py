from datetime import date as Day
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select

from .models import Allocation, Batch, Expense, Listing, Product, Sale

MoneyInput = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Market = Literal["ozon", "wb"]
CATEGORIES = ("commission", "logistics", "advertising")


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: Day
    product_id: int
    quantity: int = Field(gt=0, le=1_000_000, strict=True)


class ReceiptInput(Operation):
    unit_cost: MoneyInput


class SaleInput(Operation):
    marketplace: Market
    unit_price: MoneyInput
    commission: MoneyInput = Decimal(0)
    logistics: MoneyInput = Decimal(0)
    advertising: MoneyInput = Decimal(0)


class Problem(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail
        super().__init__(detail)


def replay(db, pid):
    batches = db.scalars(
        select(Batch).where(Batch.product_id == pid).order_by(Batch.date, Batch.id)
    ).all()
    sales = db.scalars(
        select(Sale)
        .join(Listing)
        .where(Listing.product_id == pid)
        .order_by(Sale.date, Sale.id)
    ).all()
    db.execute(delete(Allocation).where(Allocation.sale_id.in_([s.id for s in sales])))
    index = 0
    used = 0
    for sale in sales:
        need = sale.quantity
        while need:
            if index == len(batches) or batches[index].date > sale.date:
                raise Problem(
                    409,
                    f"На {sale.date:%d.%m.%Y} для продажи №{sale.id} доступно {sale.quantity - need} шт., требуется {sale.quantity}. Операция не сохранена.",
                )
            batch = batches[index]
            count = min(batch.quantity - used, need)
            db.add(
                Allocation(
                    sale_id=sale.id,
                    batch_id=batch.id,
                    quantity=count,
                    unit_cost=batch.unit_cost,
                )
            )
            need -= count
            used += count
            if used == batch.quantity:
                index += 1
                used = 0
    db.flush()


def save(db, data, operation_id=None):
    pid = data.product_id
    if not db.scalar(select(Product).where(Product.id == pid).with_for_update()):
        raise Problem(404, "Товар не найден")
    is_sale = isinstance(data, SaleInput)
    model = Sale if is_sale else Batch
    row = (
        model()
        if operation_id is None
        else db.get(model, operation_id, with_for_update=True)
    )
    if row is None:
        raise Problem(404, "Операция не найдена")
    if operation_id is not None:
        old_pid = (
            db.get(Listing, row.listing_id).product_id if is_sale else row.product_id
        )
        if pid != old_pid:
            raise Problem(409, "Нельзя менять товар проведённой операции")
    row.date = data.date
    row.quantity = data.quantity
    if is_sale:
        row.listing_id = db.scalar(
            select(Listing.id).filter_by(product_id=pid, marketplace=data.marketplace)
        )
        if not row.listing_id:
            raise Problem(404, "Товар не найден на площадке")
        row.unit_price = data.unit_price
    else:
        row.product_id = pid
        row.unit_cost = data.unit_cost
    db.add(row)
    db.flush()
    if is_sale:
        for category in CATEGORIES:
            if operation_id is not None and category not in data.model_fields_set:
                continue
            db.merge(
                Expense(
                    sale_id=row.id, category=category, amount=getattr(data, category)
                )
            )
    replay(db, pid)
    return row.id
