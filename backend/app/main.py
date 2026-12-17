from datetime import date

from fastapi import APIRouter, Depends, FastAPI
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic_core import to_jsonable_python

from .analytics import overview
from .assistant import Question, chat
from .connection import (
    Connection,
    Endpoint,
    configure,
    endpoints,
    list_models,
    remove,
    status,
)
from .database import session
from .decisions import Scenario, insights, simulate
from .integrations import ImportRequest, demo
from .operations import Market, Problem, ReceiptInput, SaleInput, save

app = FastAPI(title="EXPIM Intelligence")
api = APIRouter(prefix="/api/v1")


@app.exception_handler(Problem)
async def error(request, exc):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status)


@api.get("/health")
def health():
    return {"ok": True}


def snapshot(db=Depends(session)):
    if db.get_bind().dialect.name == "postgresql":
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    return db


def report(
    date_from: date | None = None,
    date_to: date | None = None,
    product_id: int | None = None,
    marketplace: Market | None = None,
    db=Depends(snapshot),
):
    return overview(db, date_from, date_to, product_id, marketplace)


@api.get("/analytics/overview")
def dashboard(data=Depends(report)):
    return to_jsonable_python(data)


def section(key):
    def read(data=Depends(report)):
        return to_jsonable_python(data[key])

    return read


for path, key in {
    "products": "catalog",
    "receipts": "receipts",
    "sales": "sales",
    "inventory": "inventory",
    "analytics/products": "products",
    "analytics/marketplaces": "marketplaces",
    "analytics/timeseries": "daily",
}.items():
    api.add_api_route("/" + path, section(key), methods=["GET"], name=key)


@api.get("/sales/{sale_id}")
def sale_details(sale_id: int, db=Depends(snapshot)):
    for sale in overview(db)["sales"]:
        if sale["id"] == sale_id:
            return to_jsonable_python(sale)
    raise Problem(404, "Продажа не найдена")


def write(db, data, oid=None):
    with db.begin():
        return {"id": save(db, data, oid)}


@api.post("/sales", status_code=201)
def sell(data: SaleInput, db=Depends(session)):
    return write(db, data)


@api.patch("/sales/{oid}")
def edit_sale(oid: int, data: SaleInput, db=Depends(session)):
    return write(db, data, oid)


@api.post("/receipts", status_code=201)
def receive(data: ReceiptInput, db=Depends(session)):
    return write(db, data)


@api.patch("/receipts/{oid}")
def edit_receipt(oid: int, data: ReceiptInput, db=Depends(session)):
    return write(db, data, oid)


@api.get("/analytics/insights")
def attention(marketplace: Market | None = None, data=Depends(report)):
    return insights(data, marketplace)


@api.get("/analytics/expenses")
def expenses(data=Depends(report)):
    return to_jsonable_python(
        {
            k: data["summary"][k]
            for k in ("commission", "logistics", "advertising", "expenses")
        }
    )


@api.post("/simulation/calculate")
@api.post("/simulation/target-price")
def calculate(request: Scenario, db=Depends(snapshot)):
    return to_jsonable_python(simulate(db, request))


@api.get("/assistant/status")
def assistant_status():
    return status()


@api.post("/assistant/chat")
def ask(question: Question):
    return chat(question)


@api.get("/integrations/demo")
def preview(restore: bool = False, db=Depends(snapshot)):
    return demo(db, restore)


@api.post("/integrations/demo")
def sync(request: ImportRequest, db=Depends(session)):
    with db.begin():
        return demo(db, request.restore, apply=True)


@api.get("/assistant/providers")
def providers():
    return endpoints()


@api.post("/assistant/models")
def discover(data: Endpoint):
    return list_models(data)


@api.put("/assistant/connection")
def set_connection(data: Connection):
    return configure(data)


@api.delete("/assistant/connection")
def clear_connection():
    return remove()


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    if request.url.path.endswith(("/assistant/connection", "/assistant/models")):
        return JSONResponse(
            {"detail": "Проверьте адрес API, название модели и ключ"}, status_code=422
        )
    return await request_validation_exception_handler(request, exc)


app.include_router(api)
