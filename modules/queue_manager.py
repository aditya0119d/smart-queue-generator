from database.connection import get_connection


def get_waiting_queue():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT *
            FROM tokens
            WHERE status = 'waiting'
              AND created_at::date = CURRENT_DATE
            ORDER BY id ASC
            """
        ).fetchall()


def get_current_token():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT *
            FROM tokens
            WHERE status = 'serving'
              AND created_at::date = CURRENT_DATE
            ORDER BY called_at ASC
            LIMIT 1
            """
        ).fetchone()


def get_next_tokens(limit=5):

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT *
            FROM tokens
            WHERE status = 'waiting'
              AND created_at::date = CURRENT_DATE
            ORDER BY id ASC
            LIMIT %s
            """,
            (limit,)
        ).fetchall()


def get_queue_position(token_id):

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT COUNT(*) AS position
            FROM tokens
            WHERE status = 'waiting'
              AND created_at::date = CURRENT_DATE
              AND id <= %s
            """,
            (token_id,)
        ).fetchone()

        return result["position"]


def call_next():

    with get_connection() as connection:

        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext('smart_queue_call_next'))"
        )

        # Do not call another token while one is being served.
        current = connection.execute(
            """
            SELECT id
            FROM tokens
            WHERE status = 'serving'
              AND created_at::date = CURRENT_DATE
            LIMIT 1
            FOR UPDATE
            """
        ).fetchone()

        if current:
            raise ValueError(
                "Complete or skip the current token first."
            )

        token = connection.execute(
            """
            SELECT *
            FROM tokens
            WHERE status = 'waiting'
              AND created_at::date = CURRENT_DATE
            ORDER BY id ASC
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """
        ).fetchone()

        if not token:
            return None

        connection.execute(
            """
            UPDATE tokens
            SET status = 'serving',
                called_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (token["id"],)
        )

        connection.execute(
            """
            INSERT INTO service_history
            (token_id, action, description)
            VALUES (%s, %s, %s)
            """,
            (
                token["id"],
                "called",
                "Token called for service"
            )
        )

        token["status"] = "serving"

        return token