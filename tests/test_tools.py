"""Tests for the agentic commerce MCP server tools."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agentic_commerce import catalog
from agentic_commerce.cart import Cart
from agentic_commerce.guardrails import (
    GuardrailConfig,
    GuardrailError,
    check_item_price,
    check_order_total,
    check_checkout_confirmation,
)
from agentic_commerce.server import (
    search_products,
    get_product_details,
    compare_products,
    add_to_cart,
    view_cart,
    checkout,
    clear_cart,
    list_categories,
    cart,
)


class TestCatalogAPI:
    """Tests that hit the live DummyJSON API."""

    def test_search_returns_results(self):
        results = catalog.search("laptop")
        assert len(results) >= 1
        assert all(isinstance(p, catalog.Product) for p in results)

    def test_search_by_category(self):
        results = catalog.search("", category="laptops")
        assert len(results) >= 1
        assert all(p.category == "laptops" for p in results)

    def test_search_with_max_price(self):
        results = catalog.search("", max_price=20.0)
        assert all(p.price <= 20.0 for p in results)

    def test_search_sort_by_price(self):
        results = catalog.search("", sort_by="price")
        prices = [p.price for p in results]
        assert prices == sorted(prices)

    def test_get_product_valid(self):
        p = catalog.get_product("1")
        assert p is not None
        assert p.id == "1"
        assert p.name  # has a name

    def test_get_product_invalid(self):
        assert catalog.get_product("99999") is None

    def test_get_products_multiple(self):
        products = catalog.get_products(["1", "2", "99999"])
        assert len(products) == 2

    def test_get_categories(self):
        cats = catalog.get_categories()
        assert len(cats) >= 20
        assert "laptops" in cats

    def test_product_has_specs(self):
        p = catalog.get_product("1")
        assert isinstance(p.specs, dict)
        assert len(p.specs) > 0

    def test_product_has_price_history(self):
        p = catalog.get_product("1")
        assert isinstance(p.price_history, list)
        assert len(p.price_history) >= 1


class TestCart:
    def setup_method(self):
        self.cart = Cart()

    def test_add_item(self):
        # Use a product we fetched from API
        item = self.cart.add("1")
        assert item is not None
        assert item.quantity == 1

    def test_add_invalid_item(self):
        assert self.cart.add("99999") is None

    def test_add_increases_quantity(self):
        self.cart.add("1")
        self.cart.add("1", 2)
        assert self.cart.items[0].quantity == 3

    def test_subtotal(self):
        self.cart.add("1")
        assert self.cart.subtotal > 0

    def test_clear(self):
        self.cart.add("1")
        self.cart.clear()
        assert self.cart.is_empty

    def test_summary_structure(self):
        self.cart.add("1")
        s = self.cart.summary()
        assert "items" in s
        assert "subtotal" in s
        assert "tax" in s
        assert "total" in s
        assert "item_count" in s


class TestGuardrails:
    def setup_method(self):
        self.config = GuardrailConfig(max_price_per_item=100, max_order_total=200)

    def test_item_price_within_limit(self):
        check_item_price(50.0, self.config)

    def test_item_price_exceeds_limit(self):
        try:
            check_item_price(150.0, self.config)
            assert False, "Should have raised"
        except GuardrailError:
            pass

    def test_order_total_within_limit(self):
        check_order_total(100.0, self.config)

    def test_order_total_exceeds_limit(self):
        try:
            check_order_total(300.0, self.config)
            assert False, "Should have raised"
        except GuardrailError:
            pass

    def test_checkout_requires_confirmation(self):
        try:
            check_checkout_confirmation(False, self.config)
            assert False, "Should have raised"
        except GuardrailError:
            pass

    def test_checkout_with_confirmation(self):
        check_checkout_confirmation(True, self.config)


class TestMCPTools:
    """Test the actual MCP tool functions against live API."""

    def setup_method(self):
        cart.clear()

    def test_search_products(self):
        result = json.loads(search_products("phone"))
        assert result["result_count"] >= 1

    def test_search_no_results(self):
        result = json.loads(search_products("xyznonexistentproduct123"))
        assert result["results"] == []

    def test_get_product_details(self):
        result = json.loads(get_product_details("1"))
        assert "name" in result
        assert "specs" in result
        assert "price_history" in result

    def test_get_product_details_not_found(self):
        result = json.loads(get_product_details("99999"))
        assert "error" in result

    def test_compare_products(self):
        result = json.loads(compare_products(["1", "2"]))
        assert len(result["products"]) == 2

    def test_add_to_cart(self):
        result = json.loads(add_to_cart("1"))
        assert "Added" in result["message"]
        assert result["cart"]["item_count"] == 1

    def test_view_cart_empty(self):
        result = json.loads(view_cart())
        assert "empty" in result["message"].lower()

    def test_view_cart_with_items(self):
        add_to_cart("1")
        result = json.loads(view_cart())
        assert result["cart"]["item_count"] == 1

    def test_checkout_empty_cart(self):
        result = json.loads(checkout())
        assert "error" in result

    def test_checkout_requires_confirmation(self):
        add_to_cart("1")
        result = json.loads(checkout(confirm=False))
        assert result["status"] == "confirmation_required"

    def test_checkout_confirmed(self):
        add_to_cart("1")
        result = json.loads(checkout(confirm=True))
        assert "ORD-" in result["order"]["order_id"]
        cart_result = json.loads(view_cart())
        assert "empty" in cart_result["message"].lower()

    def test_clear_cart(self):
        add_to_cart("1")
        result = json.loads(clear_cart())
        assert "cleared" in result["message"].lower()
        assert cart.is_empty

    def test_list_categories(self):
        result = json.loads(list_categories())
        assert len(result["categories"]) >= 20

    def test_add_to_cart_price_guardrail(self):
        # Laptops are > $200, should be blocked by guardrail
        result = json.loads(add_to_cart("78"))  # MacBook Pro ~$1999
        assert "error" in result
