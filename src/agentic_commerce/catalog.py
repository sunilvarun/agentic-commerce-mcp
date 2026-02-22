"""Product catalog backed by the DummyJSON API.

Uses https://dummyjson.com/docs/products — a free, no-auth API with
194 products across 24 categories. No API key required.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field

BASE_URL = "https://dummyjson.com"
_HEADERS = {"User-Agent": "AgenticCommerceMCP/1.0"}


@dataclass
class Product:
    id: str
    name: str
    brand: str
    price: float
    rating: float
    review_count: int
    description: str
    specs: dict[str, str]
    category: str
    availability: str
    price_history: list[float] = field(default_factory=list)


def _api_get(path: str) -> dict | list:
    """Make a GET request to DummyJSON."""
    url = f"{BASE_URL}{path}"
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def _parse_product(raw: dict) -> Product:
    """Convert a DummyJSON product dict into our Product dataclass."""
    stock = raw.get("stock", 0)
    if stock <= 0:
        availability = "Out of Stock"
    elif stock <= 5:
        availability = "Limited Stock"
    else:
        availability = "In Stock"

    specs: dict[str, str] = {}
    if raw.get("brand"):
        specs["brand"] = raw["brand"]
    if raw.get("sku"):
        specs["sku"] = raw["sku"]
    if raw.get("weight"):
        specs["weight"] = f"{raw['weight']}g"
    dims = raw.get("dimensions", {})
    if dims:
        specs["dimensions"] = f"{dims.get('width', 0)} x {dims.get('height', 0)} x {dims.get('depth', 0)} cm"
    if raw.get("warrantyInformation"):
        specs["warranty"] = raw["warrantyInformation"]
    if raw.get("shippingInformation"):
        specs["shipping"] = raw["shippingInformation"]
    if raw.get("returnPolicy"):
        specs["return_policy"] = raw["returnPolicy"]
    if raw.get("tags"):
        specs["tags"] = ", ".join(raw["tags"])

    # Build a synthetic price history from discount percentage
    current_price = raw.get("price", 0)
    discount_pct = raw.get("discountPercentage", 0)
    if discount_pct > 0:
        original = round(current_price / (1 - discount_pct / 100), 2)
        mid = round((original + current_price) / 2, 2)
        price_history = [original, mid, current_price]
    else:
        price_history = [current_price]

    reviews = raw.get("reviews", [])

    return Product(
        id=str(raw["id"]),
        name=raw.get("title", "Unknown"),
        brand=raw.get("brand", "Unbranded"),
        price=current_price,
        rating=raw.get("rating", 0.0),
        review_count=len(reviews),
        description=raw.get("description", ""),
        specs=specs,
        category=raw.get("category", "uncategorized"),
        availability=availability,
        price_history=price_history,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def search(
    query: str,
    category: str | None = None,
    max_price: float | None = None,
    sort_by: str = "relevance",
) -> list[Product]:
    """Search products via DummyJSON API."""
    if category and not query:
        # Category browsing
        path = f"/products/category/{category}?limit=30"
    elif query:
        path = f"/products/search?q={urllib.request.quote(query)}&limit=30"
    else:
        path = "/products?limit=30"

    # Add sorting
    if sort_by == "price":
        path += "&sortBy=price&order=asc"
    elif sort_by == "rating":
        path += "&sortBy=rating&order=desc"

    data = _api_get(path)
    products = [_parse_product(p) for p in data.get("products", [])]

    # Apply category filter for search results (API search doesn't filter by category)
    if category and query:
        products = [p for p in products if p.category.lower() == category.lower()]

    # Apply max price filter (not natively supported by API)
    if max_price is not None:
        products = [p for p in products if p.price <= max_price]

    return products


def get_product(product_id: str) -> Product | None:
    """Look up a single product by DummyJSON ID."""
    try:
        data = _api_get(f"/products/{product_id}")
        return _parse_product(data)
    except Exception:
        return None


def get_products(product_ids: list[str]) -> list[Product]:
    """Look up multiple products by ID."""
    results = []
    for pid in product_ids:
        p = get_product(pid)
        if p is not None:
            results.append(p)
    return results


def get_categories() -> list[str]:
    """Get all available product categories."""
    return _api_get("/products/category-list")
