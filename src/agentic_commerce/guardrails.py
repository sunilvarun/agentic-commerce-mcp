"""Guardrails for agentic commerce safety.

Enforces spending limits, category restrictions, and checkout confirmation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GuardrailConfig:
    max_price_per_item: float = 200.0
    max_order_total: float = 500.0
    approved_categories: list[str] = field(default_factory=lambda: [
        "Electronics", "Kitchen", "Books", "Home", "Sports"
    ])
    require_checkout_confirmation: bool = True

    @classmethod
    def from_file(cls, path: str | Path) -> "GuardrailConfig":
        path = Path(path)
        if path.exists():
            with open(path) as f:
                data = json.load(f)
            return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        return cls()


class GuardrailError(Exception):
    """Raised when a guardrail check fails."""


def check_item_price(price: float, config: GuardrailConfig) -> None:
    if price > config.max_price_per_item:
        raise GuardrailError(
            f"Item price ${price:.2f} exceeds the per-item limit of "
            f"${config.max_price_per_item:.2f}. "
            f"Please choose a less expensive item or adjust your guardrail settings."
        )


def check_order_total(total: float, config: GuardrailConfig) -> None:
    if total > config.max_order_total:
        raise GuardrailError(
            f"Order total ${total:.2f} exceeds the maximum order limit of "
            f"${config.max_order_total:.2f}. "
            f"Please remove some items or adjust your guardrail settings."
        )


def check_category(category: str, config: GuardrailConfig) -> None:
    if category not in config.approved_categories:
        raise GuardrailError(
            f"Category '{category}' is not in the approved list: "
            f"{config.approved_categories}. "
            f"Update config.json to add this category."
        )


def check_checkout_confirmation(confirmed: bool, config: GuardrailConfig) -> None:
    if config.require_checkout_confirmation and not confirmed:
        raise GuardrailError(
            "Checkout requires explicit user confirmation. "
            "Please ask the user to confirm the purchase before proceeding."
        )
