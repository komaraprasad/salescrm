"""Pure cleaning/validation helpers. Each returns "" for empty input and raises ValueError on bad input."""
import re
from urllib.parse import urlparse

import phonenumbers
from django.conf import settings
from email_validator import EmailNotValidError, validate_email


def _blank(raw) -> bool:
    return raw is None or str(raw).strip() == ""


def normalize_email(raw) -> str:
    if _blank(raw):
        return ""
    try:
        return validate_email(str(raw).strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid email: {exc}") from None


def normalize_phone(raw, region: str | None = None) -> str:
    if _blank(raw):
        return ""
    region = region or getattr(settings, "DEFAULT_PHONE_REGION", "IN")
    text = str(raw).strip()
    if re.fullmatch(r"\d+\.0+", text):  # Excel turned the number into a float
        text = text.split(".")[0]
    try:
        num = phonenumbers.parse(text, None if text.startswith("+") else region)
    except phonenumbers.NumberParseException:
        raise ValueError(f"Invalid phone number: {text!r}") from None
    if not phonenumbers.is_valid_number(num):
        raise ValueError(f"Invalid phone number: {text!r}")
    return phonenumbers.format_number(num, phonenumbers.PhoneNumberFormat.E164)


def _parse_url(raw) -> tuple[str, str, str]:
    text = str(raw).strip()
    if " " in text:
        raise ValueError(f"Invalid URL: {text!r}")
    if not re.match(r"^https?://", text, re.I):
        text = "https://" + text
    p = urlparse(text)
    host = (p.hostname or "").lower()
    if not host or "." not in host:
        raise ValueError(f"Invalid URL: {text!r}")
    return p.scheme.lower(), host, p.path.rstrip("/")


def normalize_linkedin(raw) -> str:
    if _blank(raw):
        return ""
    _, host, path = _parse_url(raw)
    if host != "linkedin.com" and not host.endswith(".linkedin.com"):
        raise ValueError(f"Not a LinkedIn URL: {str(raw).strip()!r}")
    return f"https://www.linkedin.com{path}"


def normalize_website(raw) -> str:
    if _blank(raw):
        return ""
    scheme, host, path = _parse_url(raw)
    return f"{scheme}://{host}{path}"
