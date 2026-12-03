from database.connection import get_connection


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