from scaffold.cli import normalize_slug


def test_normalize_slug_accepts_kebab_and_case() -> None:
    assert normalize_slug("My-Feature") == "my_feature"
    assert normalize_slug("billing") == "billing"


def test_normalize_slug_rejects_invalid() -> None:
    assert normalize_slug("9bad") is None
    assert normalize_slug("!bad") is None
    assert normalize_slug("") is None


def test_normalize_slug_rejects_reserved() -> None:
    assert normalize_slug("app") is None
