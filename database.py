import os
import mysql.connector

# Database configuration (uses CAREGRID_DB_PASSWORD if set, otherwise defaults to "1234")
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": os.environ.get("CAREGRID_DB_PASSWORD") or "1234",
    "database": "caregrid",
}


def connect_db():
    """Establishes and returns a connection to the CareGrid database using saved credentials."""
    connection = mysql.connector.connect(**DB_CONFIG)
    return connection


# Alias used by shared backend services and FastAPI
get_connection = connect_db


def test_connection():
    """Tests database connectivity without requesting password input."""
    try:
        connection = connect_db()

        if connection.is_connected():
            print("Successfully connected to CareGrid database!")

        connection.close()

    except mysql.connector.Error as error:
        print("Connection failed:", error)


if __name__ == "__main__":
    test_connection()