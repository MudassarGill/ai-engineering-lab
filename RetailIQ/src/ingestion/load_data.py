"""Load the Online Retail CSV into raw_transactions with PostgreSQL COPY."""

import csv
from contextlib import closing
from os import SEEK_END
from pathlib import Path
import sys
from time import perf_counter

import psycopg


PROJECT_DIR = Path(__file__).resolve().parents[2]
CSV_PATH = PROJECT_DIR / "data" / "raw" / "Online Retail.csv"

# Also support running this file directly from outside the project directory.
if __package__ in (None, ""):
    sys.path.insert(0, str(PROJECT_DIR))

from database.connection import connect


EXPECTED_ROWS = 541_909
CSV_COLUMNS = (
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
)
# COPY maps the CSV fields by position and treats unquoted empty fields as NULL.
COPY_SQL = """
    COPY raw_transactions (
        invoice_no, stock_code, description, quantity, invoice_date,
        unit_price, customer_id, country
    ) FROM STDIN WITH (FORMAT CSV, HEADER TRUE, ENCODING 'UTF8')
"""


def copy_transactions(cursor, source, total_bytes):
    """Stream the CSV in chunks and report the percentage sent to PostgreSQL."""
    bytes_sent = 0
    next_report = 10
    print(f"Copying {CSV_PATH.name} into raw_transactions...", flush=True)

    with cursor.copy(COPY_SQL) as copy:
        while chunk := source.read(1024 * 1024):
            copy.write(chunk)
            bytes_sent += len(chunk)
            percent = min(100, bytes_sent * 100 // total_bytes)
            if percent >= next_report:
                print(f"CSV sent: {percent}%", flush=True)
                next_report = (percent // 10 + 1) * 10


def load_transactions():
    """Load the dataset once and return the row count and whether it was loaded."""
    with CSV_PATH.open("rb") as source:
        header = next(csv.reader([source.readline().decode("utf-8-sig")]))
        if tuple(header) != CSV_COLUMNS:
            raise ValueError(f"Unexpected CSV header in {CSV_PATH.name}: {header}")
        total_bytes = source.seek(0, SEEK_END)
        source.seek(0)

        # Close the connection even if committing or rolling back raises an error.
        with (
            closing(connect()) as connection,
            connection.transaction(),
            connection.cursor() as cursor,
        ):
            # Serialize the count check and COPY so concurrent runs cannot both load.
            cursor.execute("LOCK TABLE raw_transactions IN SHARE ROW EXCLUSIVE MODE")
            cursor.execute("SELECT COUNT(*) FROM raw_transactions")
            row_count = cursor.fetchone()[0]
            if row_count == EXPECTED_ROWS:
                return row_count, False
            if row_count:
                raise ValueError(
                    f"raw_transactions already has {row_count:,} rows. "
                    f"Expected an empty table or a complete load of {EXPECTED_ROWS:,} rows."
                )

            copy_transactions(cursor, source, total_bytes)
            cursor.execute("SELECT COUNT(*) FROM raw_transactions")
            row_count = cursor.fetchone()[0]
            if row_count != EXPECTED_ROWS:
                raise ValueError(f"Expected {EXPECTED_ROWS:,} rows, but found {row_count:,}.")
            return row_count, True


def main():
    """Run the ingestion and report the outcome after the transaction ends."""
    start_time = perf_counter()
    try:
        row_count, loaded = load_transactions()
    except (OSError, RuntimeError, ValueError, csv.Error, psycopg.Error) as error:
        print(f"Ingestion failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Ingestion interrupted.", file=sys.stderr)
        return 130

    if loaded:
        print("Ingestion complete.")
    else:
        print("Skipped ingestion because the table already has the expected row count.")
    print(f"Final raw_transactions row count: {row_count:,}")
    print(f"Elapsed time: {perf_counter() - start_time:.2f} seconds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
