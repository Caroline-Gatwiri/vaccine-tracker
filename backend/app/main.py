from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import router as auth_router
from app.children import router as children_router
from app.records import router as records_router
from app.database import get_db
from app.deps import require_role

app = FastAPI(title="Vaccination Tracker API")
app.include_router(auth_router)
app.include_router(children_router)
app.include_router(records_router)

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


# Temporary endpoints to test role checks; remove once real endpoints exist
@app.get("/parent/ping")
def parent_ping(user: dict = Depends(require_role("parent"))):
    return {"hello": user["full_name"], "role": user["role"]}


@app.get("/provider/ping")
def provider_ping(user: dict = Depends(require_role("provider"))):
    return {"hello": user["full_name"], "role": user["role"]}
