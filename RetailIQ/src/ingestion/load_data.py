"""Load the Online Retail CSV into raw_transactions with PostgreSQL COPY."""

import csv
from contextlib import closing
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
# Python parses the CSV. Psycopg handles quoting and escaping for text COPY.
COPY_SQL = """
    COPY raw_transactions (
        invoice_no, stock_code, description, quantity, invoice_date,
        unit_price, customer_id, country
    ) FROM STDIN
"""


def read_csv_record(reader):
    """Read one record and report its starting line if validation fails."""
    start_line = reader.line_num + 1
    try:
        row = next(reader, None)
    except csv.Error as error:
        raise ValueError(f"Malformed CSV record starting on line {start_line}: {error}") from error

    if row is not None and len(row) != len(CSV_COLUMNS):
        raise ValueError(
            f"CSV record starting on line {start_line} has {len(row)} columns. "
            f"Expected {len(CSV_COLUMNS)}."
        )
    return row


def copy_transactions(cursor, reader):
    """Write validated records and return the number sent to PostgreSQL."""
    rows_sent = 0
    print(f"Copying {CSV_PATH.name} into raw_transactions...", flush=True)

    with cursor.copy(COPY_SQL) as copy:
        while (row := read_csv_record(reader)) is not None:
            # Empty fields become SQL NULL. Keep all other field text as supplied.
            copy.write_row([value if value != "" else None for value in row])
            rows_sent += 1
            if rows_sent % 50_000 == 0 or rows_sent == EXPECTED_ROWS:
                print(f"Rows sent: {rows_sent:,} / {EXPECTED_ROWS:,}", flush=True)
    return rows_sent


def load_transactions():
    """Load the dataset once and return the row count and whether it was loaded."""
    # The CSV uses a UTF-8 BOM, commas, and Excel-style double quoting.
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, dialect="excel", strict=True)
        header = read_csv_record(reader)
        if header is None or tuple(header) != CSV_COLUMNS:
            raise ValueError(f"Unexpected CSV header on line 1 in {CSV_PATH.name}: {header}")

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

            rows_sent = copy_transactions(cursor, reader)
            if rows_sent != EXPECTED_ROWS:
                raise ValueError(f"Expected {EXPECTED_ROWS:,} CSV records, but found {rows_sent:,}.")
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
