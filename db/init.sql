-- 1. Dodávatelia
CREATE TABLE suppliers (
    id          BIGSERIAL PRIMARY KEY,
    name        VARCHAR(150) NOT NULL,
    tax_id      VARCHAR(30) UNIQUE,          -- IČO / DIČ
    email       VARCHAR(150),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Produkty
CREATE TABLE products (
    id          BIGSERIAL PRIMARY KEY,
    sku         VARCHAR(50) NOT NULL UNIQUE, -- interný kód položky
    name        VARCHAR(150) NOT NULL,
    unit        VARCHAR(20) NOT NULL DEFAULT 'ks',
    price_net   NUMERIC(12, 2) NOT NULL CHECK (price_net >= 0),
    min_stock   INTEGER NOT NULL DEFAULT 0 CHECK (min_stock >= 0),
    supplier_id BIGINT REFERENCES suppliers(id) ON DELETE SET NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Objednávky (hlavička)
CREATE TABLE orders (
    id              BIGSERIAL PRIMARY KEY,
    order_number    VARCHAR(50) NOT NULL UNIQUE,
    status          VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
                    CHECK (status IN ('DRAFT', 'CONFIRMED', 'FULFILLED', 'CANCELLED')),
    idempotency_key VARCHAR(100) UNIQUE,     -- ochrana proti duplicitnému odoslaniu
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Položky objednávky
CREATE TABLE order_items (
    id          BIGSERIAL PRIMARY KEY,
    order_id    BIGINT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id  BIGINT NOT NULL REFERENCES products(id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    unit_price  NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id)
);

-- 5. Skladové pohyby (kniha príjemiek a výdajok)
CREATE TABLE stock_movements (
    id              BIGSERIAL PRIMARY KEY,
    product_id      BIGINT NOT NULL REFERENCES products(id),
    movement_type   VARCHAR(10) NOT NULL CHECK (movement_type IN ('IN', 'OUT', 'ADJUST')),
    quantity        INTEGER NOT NULL CHECK (quantity <> 0), -- kladné pre IN, záporné pre OUT
    reference_doc   VARCHAR(100),            -- napr. číslo príjemky alebo objednávky
    note            TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_stock_movements_product_id ON stock_movements(product_id);

-- 6. Pohľad (VIEW): aktuálny stav skladu a kontrola minima
CREATE VIEW v_current_stock AS
SELECT
    p.id AS product_id,
    p.sku,
    p.name,
    p.unit,
    p.min_stock,
    COALESCE(SUM(sm.quantity), 0) AS current_qty,
    (COALESCE(SUM(sm.quantity), 0) < p.min_stock) AS is_low_stock
FROM products p
LEFT JOIN stock_movements sm ON sm.product_id = p.id
GROUP BY p.id, p.sku, p.name, p.unit, p.min_stock;
