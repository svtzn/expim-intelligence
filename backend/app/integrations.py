from decimal import Decimal

from pydantic import BaseModel
from pydantic_core import to_jsonable_python
from sqlalchemy import select

from .analytics import metrics, overview
from .models import Listing, Product, Revision, Sale
from .operations import Problem, SaleInput, save


class ImportRequest(BaseModel):
    restore: bool = False


def demo(db, restore=False, apply=False):
    ref = "ozon:demo-5"
    link = db.execute(
        select(Sale.id, Listing.product_id).join(Listing).where(Sale.external_id == ref)
    ).one_or_none()
    if not link:
        raise Problem(404, "Исходная продажа Ozon не найдена")
    if apply:
        db.scalar(
            select(Product).where(Product.id == link.product_id).with_for_update()
        )
    sale = next(
        s
        for s in overview(db, product_id=link.product_id)["sales"]
        if s["id"] == link.id
    )
    if sale["marketplace"] != "ozon":
        raise Problem(409, "Площадка исходной продажи изменилась")
    amount = Decimal("100.00" if restore else "130.00")
    reason = (
        "Возврат к исходному тарифу Ozon"
        if restore
        else "Ozon уточнил тариф логистики за прошлый период"
    )
    before = dict(logistics=sale["logistics"], profit=sale["profit"])
    recalculated = metrics(
        sale["revenue"], sale["cogs"], sale["commission"], amount, sale["advertising"]
    )
    after = dict(logistics=amount, profit=recalculated["profit"])
    changed = before != after
    if apply and changed:
        data = {k: sale[k] for k in SaleInput.model_fields}
        data["logistics"] = amount
        save(db, SaleInput(**data), link.id)
        db.add(
            Revision(
                sale_id=link.id,
                reason=reason,
                before=to_jsonable_python(before),
                after=to_jsonable_python(after),
            )
        )
    history = [
        dict(
            sale_id=r.sale_id,
            created_at=r.created_at,
            reason=r.reason,
            before=r.before,
            after=r.after,
        )
        for r in db.scalars(
            select(Revision)
            .where(Revision.sale_id == link.id)
            .order_by(Revision.id.desc())
        )
    ]
    return to_jsonable_python(
        dict(
            sale_id=link.id,
            external_id=ref,
            reason=reason,
            before=before,
            after=after,
            changed=changed,
            history=history,
        )
    )
