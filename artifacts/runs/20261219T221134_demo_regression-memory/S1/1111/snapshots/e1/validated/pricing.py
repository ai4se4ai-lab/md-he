"""Checkout pricing for a small shop (fixture repository)."""


def price(total, code=None):
    """Return the price after applying a discount code."""
    if code == "TEN":
        return round(total * 0.9, 2)
    return total
