import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

# The app uses the pooled Neon string (migrations use the direct one)
url = os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+psycopg://", 1)

engine = create_engine(
    url,
    pool_pre_ping=True,                    # check a connection is alive before using it
    connect_args={"prepare_threshold": None},  # precaution when going through a pooler
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
