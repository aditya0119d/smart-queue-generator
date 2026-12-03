from database.connection import get_connection


def update_token_status(token_id, new_status):

    allowed_statuses = ["served", "skipped", "cancelled"]

    if new_status not in allowed_statuses:
        raise ValueError("Invalid token status.")

    with get_connection() as connection:

        token = connection.execute(
            """
            SELECT *
            FROM tokens
            WHERE id = %s
            FOR UPDATE
            """,
            (token_id,)
        ).fetchone()

        if not token:
            raise ValueError("Token not found.")

        if token["status"] not in ["waiting", "serving"]:
            raise ValueError("This token is already completed.")

        connection.execute(
            """
            UPDATE tokens
            SET status = %s,
                completed_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (new_status, token_id)
        )

        connection.execute(
            """
            INSERT INTO service_history
            (token_id, action, description)
            VALUES (%s, %s, %s)
            """,
            (
                token_id,
                new_status,
                f"Token marked as {new_status}"
            )
        )

        return True


def mark_served(token_id):
    return update_token_status(token_id, "served")


def skip_token(token_id):
    return update_token_status(token_id, "skipped")


def cancel_token(token_id):
    return update_token_status(token_id, "cancelled")


def get_service_history(selected_date=None):

    with get_connection() as connection:

        return connection.execute(
            f"""
            SELECT
                service_history.*,
                tokens.token_label,
                tokens.category
            FROM service_history
            LEFT JOIN tokens
                ON service_history.token_id = tokens.id
            {"WHERE service_history.action_time::date = %s" if selected_date else ""}
            ORDER BY service_history.action_time DESC
            """,
            (selected_date,) if selected_date else ()
        ).fetchall()