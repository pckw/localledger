import localledger


def test_package_has_version() -> None:
    assert localledger.__version__ == "1.0.0"
