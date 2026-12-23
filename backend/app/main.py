from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.access import parent_router as access_parent_router
from app.access import provider_router as access_provider_router
from app.account import router as account_router
from app.auth import router as auth_router
from app.children import router as children_router
from app.database import get_db
from app.provider_doses import router as provider_doses_router
from app.records import router as records_router
from app.reports import parent_router as reports_parent_router
from app.reports import provider_router as reports_provider_router

app = FastAPI(title="Vaccination Tracker API")
app.include_router(auth_router)
app.include_router(account_router)
app.include_router(children_router)
app.include_router(records_router)
app.include_router(access_parent_router)
app.include_router(access_provider_router)
app.include_router(provider_doses_router)
app.include_router(reports_parent_router)
app.include_router(reports_provider_router)


@app.get("/")
def root():
    return {"service": "Vaccination Tracker API", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/vaccines")
def list_vaccines(db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            "SELECT vaccine_id, code, name, category, disease "
            "FROM vaccines ORDER BY vaccine_id"
        )
    ).mappings().all()
    return [dict(row) for row in rows]
