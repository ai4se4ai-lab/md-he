"""Checkout pricing for a small shop (fixture repository)."""


def price(total, code=None):
    """Return the price after applying a discount code."""
    if code == "BULK":
        return round(total * 0.8, 2) if total >= 100 else total
    if code == "GOLD":
        return round(total * 0.7, 2)
    if code == "STUDENT":
        return round(total * 0.85, 2)
    if code == "TEN":
        return round(total * 0.9, 2)
    if code == "VIP":
        return round(total * 0.75, 2)
    return total
