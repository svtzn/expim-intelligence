"""Use a private on-disk database across TestClient's worker threads."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

_temp = TemporaryDirectory(prefix="expim-test-")
os.environ["EXPIM_SETTINGS_DIR"] = _temp.name
_file = Path(_temp.name) / "operations.sqlite"
_schema = "test_" + uuid4().hex
_pg = os.getenv("EXPIM_TEST_POSTGRES") == "1"
if _pg:
    _admin = create_engine(os.environ["DATABASE_URL"])
    _url = make_url(os.environ["DATABASE_URL"]).update_query_dict(
        {"options": f"-csearch_path={_schema}"}
    )
    os.environ["DATABASE_URL"] = _url.render_as_string(hide_password=False)
else:
    os.environ["DATABASE_URL"] = f"sqlite:///{_file.as_posix()}"


@pytest.fixture(scope="session", autouse=True)
def isolated_schema():
    if _pg:
        with _admin.begin() as conn:
            conn.execute(CreateSchema(_schema))
    yield
    if _pg:
        with _admin.begin() as conn:
            conn.execute(DropSchema(_schema, cascade=True))
        _admin.dispose()


for key in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "OPENAI_API_KEY"):
    os.environ[key] = ""


@pytest.fixture
def client():
    from app.database import Base, SessionLocal, engine
    from app.main import app
    from app.seed import seed

    if _pg:
        with engine.connect() as conn:
            assert conn.scalar(text("select current_schema()")) == _schema
    elif engine.dialect.name != "sqlite" or Path(engine.url.database or "") != _file:
        pytest.fail("Refusing to modify any database except the temporary test file")
    Base.metadata.create_all(engine)
    try:
        with SessionLocal() as db:
            seed(db)
        with TestClient(app) as api:
            yield api
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
