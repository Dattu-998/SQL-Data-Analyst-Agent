"""Database connections. The agent only ever uses agent_ro."""

from contextlib import contextmanager
from typing import Iterator

import psycopg

from .config import get_settings


@contextmanager
def connect(role: str = "agent_ro") -> Iterator[psycopg.Connection]:
    settings = get_settings()
    with psycopg.connect(settings.conninfo(role), connect_timeout=5) as conn:
        if role == "agent_ro":
            # Belt and braces: the role already defaults to these server-side.
            conn.read_only = True
            conn.execute(f"SET statement_timeout = {int(settings.statement_timeout_ms)}")
        yield conn
