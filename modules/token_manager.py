from database.connection import get_connection
from modules.queue_manager import estimate_wait_seconds


def generate_token(category="General"):

    category = category.strip() or "General"

    if len(category) > 100:
        raise ValueError("Category name is too long.")

    with get_connection() as connection:

        # Prevent two users from generating the same token number.
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext(CURRENT_DATE::text))"
        )

        result = connection.execute(
            """
            SELECT COALESCE(MAX(token_number), 0) + 1 AS next_number
            FROM tokens
            WHERE created_at::date = CURRENT_DATE
            """
        ).fetchone()

        token_number = result["next_number"]
        token_label = f"T-{token_number:03d}"

        token = connection.execute(
            """
            INSERT INTO tokens
            (token_number, token_label, category)
            VALUES (%s, %s, %s)
            RETURNING *
            """,
            (token_number, token_label, category)
        ).fetchone()

        connection.execute(
            """
            INSERT INTO service_history
            (token_id, action, description)
            VALUES (%s, %s, %s)
            """,
            (
                token["id"],
                "generated",
                f"Token generated for {category}"
            )
        )

        queue_info = connection.execute(
            """
            SELECT
                COUNT(*) FILTER (
                    WHERE status = 'waiting'
                      AND created_at >= CURRENT_DATE
                      AND id <= %s
                ) AS queue_position,
                COALESCE(
                    BOOL_OR(
                        status = 'serving'
                        AND created_at >= CURRENT_DATE
                    ),
                    FALSE
                ) AS has_current,
                COALESCE(
                    AVG(EXTRACT(EPOCH FROM (completed_at - called_at)))
                        FILTER (
                            WHERE status = 'served'
                              AND called_at IS NOT NULL
                              AND completed_at IS NOT NULL
                              AND created_at >= CURRENT_DATE
                        ),
                    AVG(EXTRACT(EPOCH FROM (completed_at - called_at)))
                        FILTER (
                            WHERE status = 'served'
                              AND called_at IS NOT NULL
                              AND completed_at IS NOT NULL
                        )
                ) AS average_service_seconds
            FROM tokens
            WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
              AND created_at < CURRENT_DATE + INTERVAL '1 day'
            """,
            (token["id"],)
        ).fetchone()

        token["queue_position"] = queue_info["queue_position"]
        token["estimated_wait_seconds"] = estimate_wait_seconds(
            token["queue_position"],
            queue_info["has_current"],
            queue_info["average_service_seconds"],
        )

        return token


def get_token(token_id):

    with get_connection() as connection:

        return connection.execute(
            "SELECT * FROM tokens WHERE id = %s",
            (token_id,)
        ).fetchone()


def get_daily_tokens():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT *
            FROM tokens
            WHERE created_at::date = CURRENT_DATE
            ORDER BY token_number ASC
            """
        ).fetchall()