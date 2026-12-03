import pytest
from contacts.normalize import normalize_email, normalize_phone, normalize_linkedin, normalize_website


def test_email_lower_strip():
    assert normalize_email(" A@X.com ") == "a@x.com"


def test_email_invalid():
    with pytest.raises(ValueError):
        normalize_email("not-an-email")


def test_empty_returns_empty():
    assert normalize_email("") == "" and normalize_phone("  ") == "" and normalize_linkedin("") == ""


def test_phone_india_default():
    assert normalize_phone("98765 43210") == "+919876543210"
    assert normalize_phone("098765-43210") == "+919876543210"


def test_phone_international():
    assert normalize_phone("+1 415 555 2671") == "+14155552671"


def test_phone_junk():
    with pytest.raises(ValueError):
        normalize_phone("abc")


def test_phone_excel_float_artifact():
    assert normalize_phone("9876543210.0") == "+919876543210"


def test_linkedin_canonical():
    assert normalize_linkedin("linkedin.com/in/jane/?trk=x") == "https://www.linkedin.com/in/jane"
    assert normalize_linkedin("https://in.linkedin.com/company/acme/") == "https://www.linkedin.com/company/acme"


def test_linkedin_wrong_host():
    with pytest.raises(ValueError):
        normalize_linkedin("https://evil.com/in/jane")
    with pytest.raises(ValueError):
        normalize_linkedin("https://notlinkedin.com/in/jane")


def test_website():
    assert normalize_website("example.com") == "https://example.com"
    assert normalize_website("http://Example.com/") == "http://example.com"
    with pytest.raises(ValueError):
        normalize_website("not a site")
