from database.connection import get_connection


def estimate_wait_seconds(queue_position, has_current, average_service_seconds):
    if average_service_seconds is None:
        return None

    people_ahead = max(0, int(queue_position) - 1) + int(bool(has_current))
    return round(people_ahead * float(average_service_seconds), 1)


def get_queue_snapshot():
    with get_connection() as connection:
        result = connection.execute(
            """
            WITH todays AS MATERIALIZED (
                SELECT *
                FROM tokens
                WHERE created_at >= CURRENT_DATE
                  AND created_at < CURRENT_DATE + INTERVAL '1 day'
            ),
            waiting AS MATERIALIZED (
                SELECT
                    todays.*,
                    ROW_NUMBER() OVER (ORDER BY id)::INTEGER AS queue_position
                FROM todays
                WHERE status = 'waiting'
            ),
            current_token AS MATERIALIZED (
                SELECT *
                FROM todays
                WHERE status = 'serving'
                ORDER BY called_at ASC
                LIMIT 1
            ),
            daily_stats AS (
                SELECT
                    COUNT(*) AS total_tokens,
                    COUNT(*) FILTER (WHERE status = 'served') AS served,
                    COUNT(*) FILTER (WHERE status = 'waiting') AS waiting,
                    COUNT(*) FILTER (WHERE status = 'skipped') AS skipped,
                    COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled
                FROM todays
            ),
            service_average AS (
                SELECT COALESCE(
                    AVG(EXTRACT(EPOCH FROM (completed_at - called_at)))
                        FILTER (WHERE created_at >= CURRENT_DATE),
                    AVG(EXTRACT(EPOCH FROM (completed_at - called_at)))
                ) AS average_service_seconds
                FROM tokens
                WHERE status = 'served'
                  AND called_at IS NOT NULL
                  AND completed_at IS NOT NULL
                  AND created_at >= CURRENT_DATE - INTERVAL '30 days'
                  AND created_at < CURRENT_DATE + INTERVAL '1 day'
            )
            SELECT
                COALESCE(
                    (
                        SELECT jsonb_agg(to_jsonb(queue_token) ORDER BY queue_token.id)
                        FROM waiting AS queue_token
                    ),
                    '[]'::jsonb
                ) AS waiting,
                (SELECT to_jsonb(current_token) FROM current_token) AS current,
                (SELECT to_jsonb(daily_stats) FROM daily_stats) AS daily,
                (SELECT average_service_seconds FROM service_average)
                    AS average_service_seconds
            """
        ).fetchone()

    current = result["current"]
    average_service_seconds = result["average_service_seconds"]
    if average_service_seconds is not None:
        average_service_seconds = float(average_service_seconds)

    waiting = result["waiting"] or []
    for token in waiting:
        token["estimated_wait_seconds"] = estimate_wait_seconds(
            token["queue_position"],
            current is not None,
            average_service_seconds,
        )

    return {
        "daily": result["daily"],
        "waiting": waiting,
        "current": current,
        "next": waiting[:5],
        "average_service_seconds": average_service_seconds,
    }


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