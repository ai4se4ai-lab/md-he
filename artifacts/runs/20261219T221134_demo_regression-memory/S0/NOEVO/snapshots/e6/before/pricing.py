"""Checkout pricing for a small shop (fixture repository)."""


def price(total, code=None):
    """Return the price after applying a discount code."""
    if code == "BULK":
        return round(total * 0.8, 2) if total >= 100 else total
    return total
