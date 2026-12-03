from database.connection import get_connection


def initialize_database():

    schema = """

    CREATE TABLE IF NOT EXISTS tokens (

        id BIGSERIAL PRIMARY KEY,

        token_number INTEGER NOT NULL,

        token_label VARCHAR(20) NOT NULL,

        category VARCHAR(100) NOT NULL DEFAULT 'General',

        status VARCHAR(20) NOT NULL DEFAULT 'waiting',

        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

        called_at TIMESTAMPTZ,

        completed_at TIMESTAMPTZ,

        CONSTRAINT valid_status CHECK (
            status IN (
                'waiting',
                'serving',
                'served',
                'skipped',
                'cancelled'
            )
        )
    );

    CREATE INDEX IF NOT EXISTS idx_token_status
    ON tokens(status);

    CREATE INDEX IF NOT EXISTS idx_token_created
    ON tokens(created_at);

    CREATE TABLE IF NOT EXISTS service_history (

        id BIGSERIAL PRIMARY KEY,

        token_id BIGINT REFERENCES tokens(id),

        action VARCHAR(30) NOT NULL,

        description TEXT,

        action_time TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP

    );

    """

    with get_connection() as connection:

        connection.execute(schema)

        connection.commit()

    print("Database initialized successfully!")