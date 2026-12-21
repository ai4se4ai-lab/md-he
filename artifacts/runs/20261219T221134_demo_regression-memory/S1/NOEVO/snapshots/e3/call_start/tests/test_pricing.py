# Visible development tests (the agent may read these; never edit them).
from pricing import price


def test_none():
    assert price(50) == 50


def test_ten():
    assert price(100, "TEN") == 90


def test_bulk():
    assert price(200, "BULK") == 160
    assert price(50, "BULK") == 50


def test_vip():
    assert price(100, "VIP") == 75


def test_gold():
    assert price(100, "GOLD") == 70


def test_student():
    assert price(80, "STUDENT") == 68
