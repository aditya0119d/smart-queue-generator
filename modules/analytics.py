from database.connection import get_connection


def get_analytics_snapshot():
    with get_connection() as connection:
        result = connection.execute(
            """
            WITH todays AS MATERIALIZED (
                SELECT *
                FROM tokens
                WHERE created_at >= CURRENT_DATE
                  AND created_at < CURRENT_DATE + INTERVAL '1 day'
            ),
            daily_stats AS (
                SELECT
                    COUNT(*) AS total_tokens,
                    COUNT(*) FILTER (WHERE status = 'served') AS served,
                    COUNT(*) FILTER (WHERE status = 'serving') AS serving,
                    COUNT(*) FILTER (WHERE status = 'waiting') AS waiting,
                    COUNT(*) FILTER (WHERE status = 'skipped') AS skipped,
                    COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled
                FROM todays
            ),
            category_stats AS (
                SELECT category, COUNT(*) AS total_tokens
                FROM todays
                GROUP BY category
            ),
            hourly_stats AS (
                SELECT
                    EXTRACT(HOUR FROM created_at)::INTEGER AS hour,
                    COUNT(*) AS total_tokens
                FROM todays
                GROUP BY hour
            ),
            service_average AS (
                SELECT COALESCE(
                    AVG(EXTRACT(EPOCH FROM (completed_at - called_at))),
                    0
                ) AS average_service_seconds
                FROM todays
                WHERE status = 'served'
                  AND called_at IS NOT NULL
                  AND completed_at IS NOT NULL
            )
            SELECT
                (SELECT to_jsonb(daily_stats) FROM daily_stats) AS daily,
                COALESCE(
                    (
                        SELECT jsonb_agg(
                            to_jsonb(category_stats)
                            ORDER BY category_stats.total_tokens DESC
                        )
                        FROM category_stats
                    ),
                    '[]'::jsonb
                ) AS categories,
                (SELECT average_service_seconds FROM service_average)
                    AS average_service_seconds,
                COALESCE(
                    (
                        SELECT jsonb_agg(
                            to_jsonb(hourly_stats) ORDER BY hourly_stats.hour
                        )
                        FROM hourly_stats
                    ),
                    '[]'::jsonb
                ) AS hourly
            """
        ).fetchone()

    return {
        "daily": result["daily"],
        "categories": result["categories"],
        "average_service_seconds": round(
            float(result["average_service_seconds"]), 2
        ),
        "hourly": result["hourly"],
    }


def get_daily_analytics():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT
                COUNT(*) AS total_tokens,

                COUNT(*) FILTER (
                    WHERE status = 'served'
                ) AS served,

                COUNT(*) FILTER (
                    WHERE status = 'waiting'
                ) AS waiting,

                COUNT(*) FILTER (
                    WHERE status = 'skipped'
                ) AS skipped,

                COUNT(*) FILTER (
                    WHERE status = 'cancelled'
                ) AS cancelled

            FROM tokens
            WHERE created_at::date = CURRENT_DATE
            """
        ).fetchone()


def get_category_analytics():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT
                category,
                COUNT(*) AS total_tokens
            FROM tokens
            WHERE created_at::date = CURRENT_DATE
            GROUP BY category
            ORDER BY total_tokens DESC
            """
        ).fetchall()


def get_average_service_time():

    with get_connection() as connection:

        result = connection.execute(
            """
            SELECT
                COALESCE(
                    AVG(
                        EXTRACT(
                            EPOCH FROM (completed_at - called_at)
                        )
                    ),
                    0
                ) AS average_seconds
            FROM tokens
            WHERE status = 'served'
              AND called_at IS NOT NULL
              AND completed_at IS NOT NULL
              AND created_at::date = CURRENT_DATE
            """
        ).fetchone()

        return round(float(result["average_seconds"]), 2)


def get_hourly_analytics():

    with get_connection() as connection:

        return connection.execute(
            """
            SELECT
                EXTRACT(HOUR FROM created_at)::INTEGER AS hour,
                COUNT(*) AS total_tokens
            FROM tokens
            WHERE created_at::date = CURRENT_DATE
            GROUP BY hour
            ORDER BY hour ASC
            """
        ).fetchall()