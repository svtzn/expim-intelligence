from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    TypeDecorator,
    UniqueConstraint,
    func,
)

from .database import Base


class Money(TypeDecorator):
    impl = Numeric(18, 2)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(
            BigInteger() if dialect.name == "sqlite" else Numeric(18, 2)
        )

    def process_bind_param(self, value, dialect):
        return int(Decimal(value) * 100) if dialect.name == "sqlite" else value

    def process_result_value(self, value, dialect):
        return Decimal(value).scaleb(-2) if dialect.name == "sqlite" else value


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    sku = Column(String(80), nullable=False, unique=True)
    name = Column(String(160), nullable=False)


class Listing(Base):
    __tablename__ = "marketplace_listings"
    id = Column(Integer, primary_key=True)
    product_id = Column(ForeignKey("products.id"), nullable=False)
    marketplace = Column(String(20), nullable=False)
    external_sku = Column(String(100), nullable=False)
    __table_args__ = (
        UniqueConstraint("marketplace", "external_sku"),
        UniqueConstraint("product_id", "marketplace"),
    )


class Batch(Base):
    __tablename__ = "purchase_batches"
    id = Column(Integer, primary_key=True)
    product_id = Column(ForeignKey("products.id"), nullable=False)
    date = Column(Date, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_cost = Column(Money, nullable=False)
    __table_args__ = (
        CheckConstraint("quantity>0 AND unit_cost>=0"),
        Index("batch_history", "product_id", "date", "id"),
    )


class Sale(Base):
    __tablename__ = "sales"
    id = Column(Integer, primary_key=True)
    listing_id = Column(ForeignKey("marketplace_listings.id"), nullable=False)
    date = Column(Date, nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Money, nullable=False)
    external_id = Column(String(120), unique=True)
    __table_args__ = (
        CheckConstraint("quantity>0 AND unit_price>=0"),
        Index("sale_history", "listing_id", "date", "id"),
    )


class Allocation(Base):
    __tablename__ = "sale_allocations"
    sale_id = Column(ForeignKey("sales.id"), primary_key=True)
    batch_id = Column(ForeignKey("purchase_batches.id"), primary_key=True)
    quantity = Column(Integer, nullable=False)
    unit_cost = Column(Money, nullable=False)
    __table_args__ = (
        CheckConstraint("quantity>0 AND unit_cost>=0"),
        Index("used_batch", "batch_id"),
    )


class Expense(Base):
    __tablename__ = "expenses"
    sale_id = Column(ForeignKey("sales.id"), primary_key=True)
    category = Column(String(40), primary_key=True)
    amount = Column(Money, nullable=False)
    __table_args__ = (CheckConstraint("amount>=0"),)


class Revision(Base):
    __tablename__ = "operation_revisions"
    id = Column(Integer, primary_key=True)
    sale_id = Column(ForeignKey("sales.id"), nullable=False, index=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    reason = Column(String(240), nullable=False)
    before = Column(JSON, nullable=False)
    after = Column(JSON, nullable=False)
