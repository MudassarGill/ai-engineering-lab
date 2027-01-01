"""Open a PostgreSQL connection for RetailIQ."""

from getpass import GetPassWarning, getpass
import warnings

import psycopg


def connect():
    """Prompt for the password and return a connection the caller must close."""
    try:
        with warnings.catch_warnings():
            # Stop if the current terminal cannot hide what the user types.
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("PostgreSQL password for postgres: ")
    except (EOFError, GetPassWarning) as error:
        raise RuntimeError(
            "Run this command in a terminal that can hide password input."
        ) from error

    try:
        return psycopg.connect(
            host="localhost",
            port=5432,
            dbname="retailiq",
            user="postgres",
            password=password,
        )
    except psycopg.OperationalError as error:
        raise ConnectionError(
            f"Could not connect to retailiq on localhost:5432: {error}"
        ) from error
