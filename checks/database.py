"""Read-only check for the fields required by the dashboard and controller."""

from mysql.connector import Error

from db.connection import ConfigurationError, get_connection


def main():
    try:
        with get_connection() as conn, conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, username, email, password_hash, last_login FROM users LIMIT 0"
            )
            cursor.fetchall()
            cursor.execute("SELECT id, user_id, action_type, logged_at FROM activity_logs LIMIT 0")
            cursor.fetchall()
    except ConfigurationError as error:
        raise SystemExit(str(error)) from None
    except Error as error:
        if error.errno in (1054, 1146):
            raise SystemExit(
                "Missing table or column. Compare your database with db/schema.sql."
            ) from None
        raise SystemExit(
            f"MySQL check failed ({error.errno}). Check the server, .env settings and account permissions."
        ) from None
    print("MySQL connected. Required columns in users and activity_logs are readable.")


if __name__ == "__main__":
    main()
