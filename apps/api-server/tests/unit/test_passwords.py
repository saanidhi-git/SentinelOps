import pytest
from core.security.passwords import hash_password, verify_password


def test_only_the_right_password_verifies():
    stored = hash_password("correct horse battery")
    assert verify_password("correct horse battery", stored)
    assert not verify_password("wrong horse battery", stored)


def test_same_password_gets_different_hashes():
    first, second = hash_password("same password"), hash_password("same password")
    assert first != second
    assert "same password" not in first


@pytest.mark.parametrize("stored", ["", "plain-text", "md5$1$1$1$YQ==$YQ==", "scrypt$x$8$1$a$b"])
def test_damaged_hash_never_verifies(stored):
    assert not verify_password("anything", stored)
