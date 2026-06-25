from src.payment import calculate_price


def test_calculate_price():
    assert calculate_price(2) == 4
