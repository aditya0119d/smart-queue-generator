from database.connection import get_connection


def execute_query(query, parameters=None):

    with get_connection() as connection:

        result = connection.execute(
            query,
            parameters or ()
        )

        return result.fetchall()


def execute_command(query, parameters=None):

    with get_connection() as connection:

        connection.execute(
            query,
            parameters or ()
        )

        connection.commit()


def record_history(token_id, action, description=""):

    query = """
        INSERT INTO service_history
        (token_id, action, description)
        VALUES (%s, %s, %s)
    """

    execute_command(
        query,
        (token_id, action, description)
    )


def get_all_tokens():

    query = """
        SELECT *
        FROM tokens
        ORDER BY id DESC
    """

    return execute_query(query)


def get_waiting_tokens():

    query = """
        SELECT *
        FROM tokens
        WHERE status = 'waiting'
          AND created_at::date = CURRENT_DATE
        ORDER BY id ASC
    """

    return execute_query(query)