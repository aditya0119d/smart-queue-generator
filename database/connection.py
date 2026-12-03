import os
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()


def get_connection():

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError(
            "DATABASE_URL is missing. "
            "Check your .env configuration."
        )

    connection = psycopg.connect(
        database_url,
        row_factory=dict_row
    )

    connection.execute("SET TIME ZONE 'Asia/Kolkata'")

    return connection