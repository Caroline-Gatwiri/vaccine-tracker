from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

app = FastAPI(title="Vaccination Tracker API")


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
