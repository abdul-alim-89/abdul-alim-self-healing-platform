from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP
from itertools import count
from threading import Lock
from typing import Any


CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class OrderItem:
    sku: str
    quantity: int
    unit_price: Decimal

    @property
    def line_total(self) -> Decimal:
        return money(self.unit_price * self.quantity)


@dataclass(frozen=True)
class Order:
    order_id: int
    customer_name: str
    items: tuple[OrderItem, ...]
    discount_pct: Decimal
    subtotal: Decimal
    discount_amount: Decimal
    total: Decimal
    status: str = "created"


class ShopLiteService:
    def __init__(self) -> None:
        self._orders: dict[int, Order] = {}
        self._ids = count(1)
        self._lock = Lock()

    def create_order(self, payload: dict[str, Any]) -> Order:
        customer_name = str(payload.get("customer_name", "")).strip()
        raw_items = payload.get("items")
        if not customer_name:
            raise ValueError("customer_name is required")
        if not isinstance(raw_items, list) or not raw_items:
            raise ValueError("items must be a non-empty list")

        discount_pct = Decimal(str(payload.get("discount_pct", "0")))
        if discount_pct < 0 or discount_pct > 100:
            raise ValueError("discount_pct must be between 0 and 100")

        items: list[OrderItem] = []
        for raw in raw_items:
            sku = str(raw.get("sku", "")).strip()
            quantity = raw.get("quantity")
            unit_price = Decimal(str(raw.get("unit_price", "0")))
            if not sku:
                raise ValueError("item sku is required")
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
                raise ValueError("item quantity must be a positive integer")
            if unit_price < 0:
                raise ValueError("unit_price cannot be negative")
            items.append(OrderItem(sku, quantity, money(unit_price)))

        subtotal = money(sum((item.line_total for item in items), Decimal("0")))
        discount_amount = money(subtotal * discount_pct / Decimal("100"))
        total = money(subtotal - discount_amount)

        with self._lock:
            order = Order(
                order_id=next(self._ids),
                customer_name=customer_name,
                items=tuple(items),
                discount_pct=discount_pct,
                subtotal=subtotal,
                discount_amount=discount_amount,
                total=total,
            )
            self._orders[order.order_id] = order
        return order

    def get_order(self, order_id: int) -> Order:
        try:
            return self._orders[order_id]
        except KeyError as exc:
            raise LookupError(f"order {order_id} not found") from exc

    def get_invoice(self, order_id: int) -> dict[str, Any]:
        order = self.get_order(order_id)
        return {
            "invoice_id": order.order_id,
            "order_id": order.order_id,
            "customer_name": order.customer_name,
            "items": [
                {
                    "sku": item.sku,
                    "quantity": item.quantity,
                    "unit_price": str(item.unit_price),
                    "line_total": str(item.line_total),
                }
                for item in order.items
            ],
            "subtotal": str(order.subtotal),
            "discount_pct": str(order.discount_pct),
            "discount_amount": str(order.discount_amount),
            "total": str(order.total),
            "status": "issued",
        }


def order_to_dict(order: Order) -> dict[str, Any]:
    return {
        "order_id": order.order_id,
        "customer_name": order.customer_name,
        "items": [
            {
                "sku": item.sku,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "line_total": str(item.line_total),
            }
            for item in order.items
        ],
        "discount_pct": str(order.discount_pct),
        "subtotal": str(order.subtotal),
        "discount_amount": str(order.discount_amount),
        "total": str(order.total),
        "status": order.status,
    }
