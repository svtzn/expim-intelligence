from sqlalchemy import select

from .database import SessionLocal
from .models import Listing, Product, Sale
from .operations import ReceiptInput, SaleInput, save


def seed(db):
    if db.scalar(select(Product.id).limit(1)):
        return
    for sku, name in [("A", "Товар А"), ("B", "Товар Б")]:
        p = Product(sku=sku, name=name)
        db.add(p)
        db.flush()
        for market in ("ozon", "wb"):
            db.add(
                Listing(
                    product_id=p.id, marketplace=market, external_sku=f"{market}-{sku}"
                )
            )
    a, b = db.scalars(select(Product.id).order_by(Product.id))
    for day, pid, q, c in [(1, a, 1, 800), (3, a, 3, 1000), (4, b, 5, 600)]:
        save(
            db,
            ReceiptInput(
                date=f"2026-12-0{day}", product_id=pid, quantity=q, unit_cost=c
            ),
        )
    for day, pid, m, q, price, c, shipping, ad in [
        (5, a, "ozon", 2, 1500, 300, 100, 150),
        (6, a, "wb", 1, 1500, 150, 50, 100),
        (7, b, "ozon", 2, 1200, 240, 120, 80),
    ]:
        sid = save(
            db,
            SaleInput(
                date=f"2026-12-0{day}",
                product_id=pid,
                marketplace=m,
                quantity=q,
                unit_price=price,
                commission=c,
                logistics=shipping,
                advertising=ad,
            ),
        )
        db.get(Sale, sid).external_id = f"{m}:demo-{day}"
    db.commit()


if __name__ == "__main__":
    with SessionLocal() as db:
        seed(db)
