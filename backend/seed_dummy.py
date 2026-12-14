import os

from dotenv import load_dotenv
from pwdlib import PasswordHash
from sqlalchemy import create_engine, text

load_dotenv()
url = os.environ["DIRECT_URL"].replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url)

password = os.environ.get("SEED_PROVIDER_PASSWORD")
if not password:
    raise SystemExit("Add SEED_PROVIDER_PASSWORD=... to backend/.env first")

password_hash = PasswordHash.recommended()

FACILITIES = [
    ("Demo Health Centre A", "Nairobi"),
    ("Demo Health Centre B", "Kisumu"),
    ("Demo Health Centre C", "Mombasa"),
]

# full name, email, facility name
PROVIDERS = [
    ("Demo Nurse One", "nurse1@example.com", "Demo Health Centre A"),
    ("Demo Nurse Two", "nurse2@example.com", "Demo Health Centre B"),
]

with engine.begin() as conn:
    for name, county in FACILITIES:
        exists = conn.execute(
            text("SELECT 1 FROM facilities WHERE name = :name"), {"name": name}
        ).first()
        if not exists:
            conn.execute(
                text("INSERT INTO facilities (name, county) VALUES (:name, :county)"),
                {"name": name, "county": county},
            )

    for full_name, email, facility in PROVIDERS:
        facility_id = conn.execute(
            text("SELECT facility_id FROM facilities WHERE name = :name"),
            {"name": facility},
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO users (full_name, email, password_hash, role, facility_id)
                VALUES (:full_name, :email, :hash, 'provider', :facility_id)
                ON CONFLICT (email) DO NOTHING
                """
            ),
            {
                "full_name": full_name,
                "email": email,
                "hash": password_hash.hash(password),
                "facility_id": facility_id,
            },
        )

    n_fac = conn.execute(text("SELECT count(*) FROM facilities")).scalar()
    n_usr = conn.execute(text("SELECT count(*) FROM users")).scalar()

print(f"facilities: {n_fac} (expected 3), users: {n_usr} (expected 2)")
