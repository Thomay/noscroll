from noscrolling.roasts import ROASTS, RoastBag


def test_every_roast_is_used_before_any_repeats() -> None:
    bag = RoastBag()
    first_round = [bag.next() for _ in ROASTS]
    assert sorted(first_round) == sorted(ROASTS)


def test_roasts_are_plain_text() -> None:
    # Tk 8.6 can't draw characters outside the Basic Multilingual Plane (emoji).
    assert all(ord(ch) < 0x10000 for roast in ROASTS for ch in roast)
