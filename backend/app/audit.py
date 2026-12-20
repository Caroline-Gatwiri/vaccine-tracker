from sqlalchemy import text
from sqlalchemy.orm import Session


def log_event(
    db: Session,
    user_id: int | None,
    child_id: int | None,
    action: str,
    detail: str | None = None,
) -> None:
    """Add a row to the audit log (does not commit).

    The log is append-only: nothing in the app updates or deletes its rows.
    Never put an access code in `detail`.
    """
    db.execute(
        text(
            "INSERT INTO audit_log (user_id, child_id, action, detail) "
            "VALUES (:user_id, :child_id, :action, :detail)"
        ),
        {"user_id": user_id, "child_id": child_id, "action": action, "detail": detail},
    )
