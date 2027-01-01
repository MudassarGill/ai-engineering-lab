BEGIN;

-- Store imported transaction rows with invoice dates as supplied.
CREATE TABLE IF NOT EXISTS raw_transactions (
    transaction_id BIGSERIAL PRIMARY KEY,
    invoice_no VARCHAR(30),
    stock_code VARCHAR(30),
    description TEXT,
    quantity INTEGER,
    invoice_date TEXT,
    unit_price NUMERIC(12, 4),
    customer_id VARCHAR(30),
    country VARCHAR(100)
);

-- Store one record per identified customer.
CREATE TABLE IF NOT EXISTS customers (
    customer_id VARCHAR(30) PRIMARY KEY,
    country VARCHAR(100)
);

-- Store one record per product stock code.
CREATE TABLE IF NOT EXISTS products (
    stock_code VARCHAR(30) PRIMARY KEY,
    description TEXT
);

-- Store one record per invoice, with a customer link when available.
CREATE TABLE IF NOT EXISTS orders (
    invoice_no VARCHAR(30) PRIMARY KEY,
    customer_id VARCHAR(30) REFERENCES customers (customer_id),
    invoice_date TIMESTAMP NOT NULL,
    country VARCHAR(100)
);

-- Store each invoice line, including negative quantities for returns.
CREATE TABLE IF NOT EXISTS order_items (
    order_item_id BIGSERIAL PRIMARY KEY,
    invoice_no VARCHAR(30) NOT NULL REFERENCES orders (invoice_no),
    stock_code VARCHAR(30) NOT NULL REFERENCES products (stock_code),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 4) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_transactions_invoice_date ON raw_transactions (invoice_date);
CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders (customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_invoice_date ON orders (invoice_date);
CREATE INDEX IF NOT EXISTS idx_order_items_invoice_no ON order_items (invoice_no);
CREATE INDEX IF NOT EXISTS idx_order_items_stock_code ON order_items (stock_code);

COMMIT;
