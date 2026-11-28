import noscrolling


def test_version() -> None:
    assert noscrolling.__version__ != "0+unknown"
