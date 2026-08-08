import secrets


def test_compare_digest_accepts_same_token() -> None:
    token = secrets.token_urlsafe(32)

    assert secrets.compare_digest(
        token,
        token,
    )


def test_compare_digest_rejects_different_token() -> None:
    first = secrets.token_urlsafe(32)
    second = secrets.token_urlsafe(32)

    assert not secrets.compare_digest(
        first,
        second,
    )
