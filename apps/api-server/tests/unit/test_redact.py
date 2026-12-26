import pytest
from tools.redact import redact


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("login password=hunter2 failed", "hunter2"),
        ('{"api_key": "abc 123", "user": 5}', "abc 123"),
        ("DB_PASSWORD='p w' set", "p w"),
        ("Authorization: Bearer abcdef123456", "abcdef123456"),
        ("connect postgres://app:s3cret@db/main", "s3cret"),
        ("jwt eyJhbGciOi.eyJzdWIiOi.c2lnbmF0 ok", "eyJzdWIiOi"),
        ("using ghp_abcdefghij0123456789", "ghp_abcdefghij"),
        ("mail asha@example.com", "asha@"),
        ("-----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY-----", "MIIE"),
    ],
)
def test_secrets_are_hidden(text, secret):
    assert secret not in redact(text)


def test_useful_text_is_kept():
    line = "GET /orders/42 took 3.2s, connection refused by db:5432"
    assert redact(line) == line
    assert redact("password=x user=7").endswith("user=7")
