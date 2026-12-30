import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)


class ConfigurationError(RuntimeError):
    """Configuration messages may name fields, but must never include their values."""


def connection_options():
    settings = {
        "host": os.getenv("DB_HOST", "localhost"),
        "user": os.getenv("DB_USER", ""),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "virtual_mouse_db"),
    }
    for field, env in (
        ("user", "DB_USER"),
        ("password", "DB_PASSWORD"),
        ("host", "DB_HOST"),
        ("database", "DB_NAME"),
    ):
        if not settings[field].strip():
            raise ConfigurationError(f"Set {env} in the local .env file.")
    try:
        port = int(os.getenv("DB_PORT", "3306"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ConfigurationError("DB_PORT must be a number from 1 to 65535.") from None
    return {
        **settings,
        "port": port,
        "connection_timeout": 5,
        "read_timeout": 5,
        "write_timeout": 5,
    }


def get_connection():
    return mysql.connector.connect(**connection_options())
