from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.db import get_connection

app = FastAPI(title="Mini-ERP Inventory API", version="0.1.0")


class MovementCreate(BaseModel):
    product_id: int
    movement_type: Literal["IN", "OUT", "ADJUST"]
    quantity: int = Field(..., ne=0)
    reference_doc: str | None = None
    note: str | None = None


class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)


class OrderCreate(BaseModel):
    order_number: str
    items: list[OrderItemIn]


@app.get("/health")
def health():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    return {"status": "ok"}


@app.get("/stock")
def get_stock():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM v_current_stock ORDER BY product_id")
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


@app.post("/movements", status_code=201)
def create_movement(payload: MovementCreate):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO stock_movements (product_id, movement_type, quantity, reference_doc, note)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, created_at
                """,
                (
                    payload.product_id,
                    payload.movement_type,
                    payload.quantity,
                    payload.reference_doc,
                    payload.note,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    return {"id": row[0], "created_at": row[1]}


@app.post("/orders", status_code=201)
def create_order(
    payload: OrderCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")

    with get_connection() as conn:
        with conn.cursor() as cur:
            if idempotency_key:
                cur.execute(
                    "SELECT id, status FROM orders WHERE idempotency_key = %s",
                    (idempotency_key,),
                )
                existing = cur.fetchone()
                if existing:
                    return {
                        "order_id": existing[0],
                        "status": existing[1],
                        "idempotent_replay": True,
                    }

            cur.execute(
                """
                INSERT INTO orders (order_number, status, idempotency_key)
                VALUES (%s, 'DRAFT', %s)
                RETURNING id
                """,
                (payload.order_number, idempotency_key),
            )
            order_id = cur.fetchone()[0]

            for item in payload.items:
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (order_id, item.product_id, item.quantity, item.unit_price),
                )
        conn.commit()
    return {"order_id": order_id, "status": "DRAFT"}


@app.post("/orders/{order_id}/confirm")
def confirm_order(order_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, order_number FROM orders WHERE id = %s FOR UPDATE",
                (order_id,),
            )
            order = cur.fetchone()
            if not order:
                raise HTTPException(status_code=404, detail="Order not found")

            status, order_number = order
            if status != "DRAFT":
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot confirm order in status {status}",
                )

            cur.execute(
                """
                SELECT product_id, quantity
                FROM order_items
                WHERE order_id = %s
                ORDER BY product_id
                """,
                (order_id,),
            )
            items = cur.fetchall()
            if not items:
                raise HTTPException(status_code=400, detail="Order has no items")

            product_ids = [p_id for p_id, _ in items]
            cur.execute(
                "SELECT id FROM products WHERE id = ANY(%s) ORDER BY id FOR UPDATE",
                (product_ids,),
            )

            for product_id, qty in items:
                cur.execute(
                    "SELECT COALESCE(SUM(quantity), 0) FROM stock_movements WHERE product_id = %s",
                    (product_id,),
                )
                available = cur.fetchone()[0]
                if available < qty:
                    conn.rollback()
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Insufficient stock for product {product_id}: "
                            f"available {available}, requested {qty}"
                        ),
                    )

                cur.execute(
                    """
                    INSERT INTO stock_movements (product_id, movement_type, quantity, reference_doc, note)
                    VALUES (%s, 'OUT', %s, %s, %s)
                    """,
                    (product_id, -qty, order_number, f"Confirmed order #{order_id}"),
                )

            cur.execute("UPDATE orders SET status = 'CONFIRMED' WHERE id = %s", (order_id,))
        conn.commit()
    return {"order_id": order_id, "status": "CONFIRMED"}
