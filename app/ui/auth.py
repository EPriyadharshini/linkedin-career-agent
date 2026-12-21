"""Simple environment-based authentication helper for Streamlit UI."""
import hmac
import os


def check_credentials(username: str, password: str) -> bool:
    """Verify username and password against APP_USERNAME and APP_PASSWORD env vars."""
    expected_user = os.getenv("APP_USERNAME", "").strip()
    expected_pass = os.getenv("APP_PASSWORD", "").strip()
    if not expected_user or not expected_pass:
        return True  # Auth disabled when APP_USERNAME/APP_PASSWORD are not configured
    return hmac.compare_digest(username.strip(), expected_user) and hmac.compare_digest(
        password, expected_pass
    )


def auth_enabled() -> bool:
    """Return True if both APP_USERNAME and APP_PASSWORD are set."""
    return bool(os.getenv("APP_USERNAME", "").strip() and os.getenv("APP_PASSWORD", "").strip())
