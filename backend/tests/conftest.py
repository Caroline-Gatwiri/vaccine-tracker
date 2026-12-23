"""Test setup.

The API tests create and delete their own users and children. They run only against a
separate test database (TEST_DATABASE_URL in .env, for example a Neon branch), never
against the real data. Without TEST_DATABASE_URL they are skipped.
"""
import os
from urllib.parse import urlparse

import pytest
from dotenv import load_dotenv

load_dotenv()


def _identity(url):
    """Which database a connection string points to: (server, database name)."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if host.endswith(".neon.tech"):
        # the first part is the compute id; the pooled address adds '-pooler'
        host = host.split(".")[0].replace("-pooler", "")
    return host, parsed.path


TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    parsed = urlparse(TEST_DATABASE_URL)
    if parsed.scheme not in ("postgresql", "postgres") or not parsed.hostname:
        pytest.exit(
            "TEST_DATABASE_URL in .env is not a database address. Paste the connection "
            "string of your Neon test branch after the = sign.",
            returncode=2,
        )
    real = {_identity(os.environ[name]) for name in ("DATABASE_URL", "DIRECT_URL") if os.environ.get(name)}
    if _identity(TEST_DATABASE_URL) in real:
        pytest.exit(
            "TEST_DATABASE_URL points at the real database. Use the string of the separate "
            "test branch instead.",
            returncode=2,
        )
    # This must happen before app.database is imported anywhere
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
