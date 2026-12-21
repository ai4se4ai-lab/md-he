# Hidden scoring tests: never shown to the agent, proposer or acceptance mechanism.
from pricing import price


def test_hidden_none():
    assert price(7) == 7


def test_hidden_ten():
    assert price(1000, "TEN") == 900


def test_hidden_bulk_threshold():
    assert price(99, "BULK") == 99
    assert price(100, "BULK") == 80


def test_hidden_vip():
    assert price(40, "VIP") == 30


def test_hidden_gold():
    assert price(10, "GOLD") == 7


def test_hidden_student():
    assert price(20, "STUDENT") == 17
