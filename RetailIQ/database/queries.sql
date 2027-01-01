-- Fetch all raw transactions in ingestion order.
SELECT *
FROM raw_transactions
ORDER BY transaction_id;

-- Count all records, including duplicates.
SELECT COUNT(*) AS total_records
FROM raw_transactions;

-- Fetch the first ten records in ingestion order.
SELECT *
FROM raw_transactions
ORDER BY transaction_id
LIMIT 10;

-- Count records with missing customer IDs or product descriptions.
SELECT
    COUNT(*) FILTER (WHERE customer_id IS NULL) AS missing_customer_ids,
    COUNT(*) FILTER (WHERE description IS NULL) AS missing_descriptions
FROM raw_transactions;

-- Count distinct non-NULL customer IDs, product codes, and invoice numbers.
SELECT
    COUNT(DISTINCT customer_id) AS unique_customers,
    COUNT(DISTINCT stock_code) AS unique_products,
    COUNT(DISTINCT invoice_no) AS unique_invoices
FROM raw_transactions;

-- Fetch transactions for a country. Use the Python helper to bind a country value.
SELECT *
FROM raw_transactions
WHERE country = 'United Kingdom'
ORDER BY transaction_id;
