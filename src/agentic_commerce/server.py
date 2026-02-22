"""Agentic Commerce MCP Server.

Exposes shopping tools (search, cart, checkout) over the Model Context Protocol.
Run with:  python -m agentic_commerce.server
"""

from __future__ import annotations

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from . import catalog
from .cart import Cart
from .guardrails import (
    GuardrailConfig,
    GuardrailError,
    check_item_price,
    check_order_total,
    check_category,
    check_checkout_confirmation,
)

# ---------------------------------------------------------------------------
# Server setup
# ---------------------------------------------------------------------------

CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config.json"

mcp = FastMCP(
    name="Agentic Commerce",
    instructions=(
        "You are a shopping assistant. Use these tools to help users find products, "
        "compare options, manage their cart, and check out. Always ask the user for "
        "confirmation before completing a purchase."
    ),
)

config = GuardrailConfig.from_file(CONFIG_PATH)
cart = Cart()

# Track order history within the session
_order_history: list[dict] = []
_order_counter = 0


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _product_to_dict(p: catalog.Product) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "brand": p.brand,
        "price": p.price,
        "rating": p.rating,
        "review_count": p.review_count,
        "category": p.category,
        "availability": p.availability,
    }


def _product_detail_dict(p: catalog.Product) -> dict:
    d = _product_to_dict(p)
    d["description"] = p.description
    d["specs"] = p.specs
    d["price_history"] = p.price_history
    return d


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def search_products(
    query: str,
    category: str | None = None,
    max_price: float | None = None,
    sort_by: str = "relevance",
) -> str:
    """Search the product catalog (powered by DummyJSON — 194 real products, 24 categories).

    Args:
        query: Search terms (e.g. "laptop", "perfume", "mens shoes")
        category: Filter by category slug (e.g. "laptops", "smartphones", "groceries",
                  "beauty", "furniture", "mens-shirts", "womens-bags", etc.)
        max_price: Maximum price filter
        sort_by: Sort results by "relevance", "price", or "rating"

    Returns:
        JSON list of matching products with name, price, rating, and availability.
    """
    results = catalog.search(query, category=category, max_price=max_price, sort_by=sort_by)
    if not results:
        return json.dumps({"message": "No products found matching your search.", "results": []})

    return json.dumps({
        "result_count": len(results),
        "results": [_product_to_dict(p) for p in results],
    }, indent=2)


@mcp.tool()
def get_product_details(product_id: str) -> str:
    """Get full details for a specific product.

    Args:
        product_id: The product ID (e.g. "1", "42", "101")

    Returns:
        JSON with full product info including description, specs, and price history.
    """
    product = catalog.get_product(product_id)
    if product is None:
        return json.dumps({"error": f"Product '{product_id}' not found."})
    return json.dumps(_product_detail_dict(product), indent=2)


@mcp.tool()
def compare_products(product_ids: list[str]) -> str:
    """Compare multiple products side by side.

    Args:
        product_ids: List of product IDs to compare (e.g. ["1", "2", "5"])

    Returns:
        JSON comparison table with price, rating, and key specs for each product.
    """
    products = catalog.get_products(product_ids)
    if not products:
        return json.dumps({"error": "No valid product IDs provided."})

    comparison = []
    for p in products:
        comparison.append({
            "id": p.id,
            "name": p.name,
            "brand": p.brand,
            "price": p.price,
            "rating": p.rating,
            "review_count": p.review_count,
            "specs": p.specs,
            "availability": p.availability,
        })

    return json.dumps({"products": comparison}, indent=2)


@mcp.tool()
def add_to_cart(product_id: str, quantity: int = 1) -> str:
    """Add a product to the shopping cart.

    Args:
        product_id: The product ID to add
        quantity: Number of units to add (default 1)

    Returns:
        Updated cart summary or error if guardrails are violated.
    """
    product = catalog.get_product(product_id)
    if product is None:
        return json.dumps({"error": f"Product '{product_id}' not found."})

    try:
        check_item_price(product.price, config)
    except GuardrailError as e:
        return json.dumps({"error": str(e)})

    cart.add(product_id, quantity)
    return json.dumps({
        "message": f"Added {quantity}x {product.name} to cart.",
        "cart": cart.summary(),
    }, indent=2)


@mcp.tool()
def view_cart() -> str:
    """View the current shopping cart contents.

    Returns:
        JSON with all cart items, quantities, subtotal, tax, and total.
    """
    if cart.is_empty:
        return json.dumps({"message": "Your cart is empty.", "cart": cart.summary()})
    return json.dumps({"cart": cart.summary()}, indent=2)


@mcp.tool()
def checkout(confirm: bool = False) -> str:
    """Complete the purchase. Requires explicit confirmation.

    IMPORTANT: You MUST ask the user for confirmation before calling this
    with confirm=True. Show them the cart summary and get their approval.

    Args:
        confirm: Must be True to complete the purchase. Set to False to preview the order.

    Returns:
        Order confirmation with order ID, or a preview asking for confirmation.
    """
    if cart.is_empty:
        return json.dumps({"error": "Cannot checkout with an empty cart."})

    try:
        check_order_total(cart.total, config)
    except GuardrailError as e:
        return json.dumps({"error": str(e)})

    try:
        check_checkout_confirmation(confirm, config)
    except GuardrailError as e:
        return json.dumps({
            "status": "confirmation_required",
            "message": str(e),
            "order_preview": cart.summary(),
        }, indent=2)

    # Process the order
    global _order_counter
    _order_counter += 1
    order_id = f"ORD-{_order_counter:04d}"

    order = {
        "order_id": order_id,
        "status": "confirmed",
        **cart.summary(),
    }
    _order_history.append(order)
    cart.clear()

    return json.dumps({
        "message": f"Order {order_id} confirmed! Thank you for your purchase.",
        "order": order,
    }, indent=2)


@mcp.tool()
def clear_cart() -> str:
    """Remove all items from the shopping cart.

    Returns:
        Confirmation message.
    """
    cart.clear()
    return json.dumps({"message": "Cart cleared."})


@mcp.tool()
def list_categories() -> str:
    """List all available product categories.

    Returns:
        JSON list of category slugs you can use with search_products.
    """
    categories = catalog.get_categories()
    return json.dumps({"categories": categories}, indent=2)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
