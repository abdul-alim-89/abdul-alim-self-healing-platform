from decimal import Decimal

import pytest

from demo_app.shoplite import ShopLiteService


@pytest.fixture
def service() -> ShopLiteService:
    return ShopLiteService()


def valid_payload() -> dict:
    return {
        "customer_name": "Amina",
        "items": [{"sku": "BOOK-01", "quantity": 2, "unit_price": "12.50"}],
        "discount_pct": "10",
    }


def test_create_order_calculates_subtotal_discount_and_total(service):
    order = service.create_order(valid_payload())
    assert order.subtotal == Decimal("25.00")
    assert order.discount_amount == Decimal("2.50")
    assert order.total == Decimal("22.50")


def test_create_order_assigns_incrementing_ids(service):
    first = service.create_order(valid_payload())
    second = service.create_order(valid_payload())
    assert (first.order_id, second.order_id) == (1, 2)


def test_create_order_rejects_missing_customer(service):
    payload = valid_payload()
    payload["customer_name"] = " "
    with pytest.raises(ValueError, match="customer_name"):
        service.create_order(payload)


def test_create_order_rejects_empty_items(service):
    payload = valid_payload()
    payload["items"] = []
    with pytest.raises(ValueError, match="non-empty"):
        service.create_order(payload)


def test_create_order_rejects_non_positive_quantity(service):
    payload = valid_payload()
    payload["items"][0]["quantity"] = 0
    with pytest.raises(ValueError, match="positive integer"):
        service.create_order(payload)


def test_create_order_rejects_negative_unit_price(service):
    payload = valid_payload()
    payload["items"][0]["unit_price"] = "-1"
    with pytest.raises(ValueError, match="cannot be negative"):
        service.create_order(payload)


def test_create_order_rejects_discount_outside_range(service):
    payload = valid_payload()
    payload["discount_pct"] = "101"
    with pytest.raises(ValueError, match="between 0 and 100"):
        service.create_order(payload)


def test_get_order_returns_created_order(service):
    created = service.create_order(valid_payload())
    assert service.get_order(created.order_id) == created


def test_get_order_returns_not_found_for_unknown_id(service):
    with pytest.raises(LookupError, match="not found"):
        service.get_order(999)


def test_get_invoice_contains_expected_amounts(service):
    order = service.create_order(valid_payload())
    invoice = service.get_invoice(order.order_id)
    assert invoice["invoice_id"] == order.order_id
    assert invoice["subtotal"] == "25.00"
    assert invoice["discount_pct"] == "10"
    assert invoice["discount_amount"] == "2.50"
    assert invoice["total"] == "22.50"
    assert invoice["status"] == "issued"
