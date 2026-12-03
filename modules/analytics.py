from database.connection import get_connection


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