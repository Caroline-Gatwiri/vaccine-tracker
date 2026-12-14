import os
from dotenv import load_dotenv
import psycopg

load_dotenv()

with psycopg.connect(os.environ["DIRECT_URL"]) as conn:
    print(conn.execute("SELECT version();").fetchone()[0])
