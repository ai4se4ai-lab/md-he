"""Checkout pricing for a small shop (fixture repository)."""


def price(total, code=None):
    """Return the price after applying a discount code."""
    if code == "GOLD":
        return round(total * 0.7, 2)
    return total
