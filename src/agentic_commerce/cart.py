"""In-memory shopping cart."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import catalog


@dataclass
class CartItem:
    product: catalog.Product
    quantity: int


class Cart:
    """Simple in-memory shopping cart."""

    def __init__(self) -> None:
        self._items: dict[str, CartItem] = {}  # product_id -> CartItem

    def add(self, product_id: str, quantity: int = 1) -> CartItem | None:
        product = catalog.get_product(product_id)
        if product is None:
            return None
        if product_id in self._items:
            self._items[product_id].quantity += quantity
        else:
            self._items[product_id] = CartItem(product=product, quantity=quantity)
        return self._items[product_id]

    def remove(self, product_id: str) -> bool:
        return self._items.pop(product_id, None) is not None

    def clear(self) -> None:
        self._items.clear()

    @property
    def items(self) -> list[CartItem]:
        return list(self._items.values())

    @property
    def subtotal(self) -> float:
        return sum(item.product.price * item.quantity for item in self._items.values())

    @property
    def tax(self) -> float:
        return round(self.subtotal * 0.08, 2)  # 8% mock tax

    @property
    def total(self) -> float:
        return round(self.subtotal + self.tax, 2)

    @property
    def is_empty(self) -> bool:
        return len(self._items) == 0

    def summary(self) -> dict:
        return {
            "items": [
                {
                    "product_id": item.product.id,
                    "name": item.product.name,
                    "price": item.product.price,
                    "quantity": item.quantity,
                    "line_total": round(item.product.price * item.quantity, 2),
                }
                for item in self._items.values()
            ],
            "subtotal": round(self.subtotal, 2),
            "tax": self.tax,
            "total": self.total,
            "item_count": sum(i.quantity for i in self._items.values()),
        }
