"""Fetch RetailIQ query results as Pandas DataFrames."""

from contextlib import closing

import pandas as pd
import psycopg

from database.connection import connect


def select_dataframe(query, params=None):
    """Execute a SELECT with optional bound parameters in a read-only transaction."""
    try:
        with closing(connect()) as connection:
            connection.read_only = True
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                if cursor.description is None:
                    raise ValueError("Expected a SELECT query that returns columns.")
                columns = [column.name for column in cursor.description]
                records = cursor.fetchall()
    except psycopg.Error as error:
        raise RuntimeError(f"Could not fetch RetailIQ data: {error}") from error

    return pd.DataFrame.from_records(records, columns=columns)


def fetch_all_transactions():
    """Return every raw transaction in ingestion order."""
    return select_dataframe("SELECT * FROM raw_transactions ORDER BY transaction_id")


def fetch_transactions_by_country(country):
    """Return raw transactions matching a country name."""
    return select_dataframe(
        """
        SELECT *
        FROM raw_transactions
        WHERE country = %s
        ORDER BY transaction_id
        """,
        (country,),
    )
