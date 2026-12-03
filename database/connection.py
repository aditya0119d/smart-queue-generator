import atexit
import os
from threading import Lock

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from dotenv import load_dotenv

load_dotenv()

_pool = None
_pool_lock = Lock()


def close_pool():
    if _pool is not None:
        _pool.close()


atexit.register(close_pool)


def get_connection():
    global _pool

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError(
            "DATABASE_URL is missing. "
            "Check your .env configuration."
        )

    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ConnectionPool(
                    database_url,
                    min_size=0,
                    max_size=4,
                    timeout=10,
                    max_idle=60,
                    max_lifetime=300,
                    kwargs={
                        "row_factory": dict_row,
                        "options": "-c timezone=Asia/Kolkata",
                    },
                )

    return _pool.connection()
