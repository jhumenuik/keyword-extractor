"""
Credential loading and validation for Google Ads API.

Credentials are loaded from JSON files per Constitution Principle I:
- secret.json: OAuth client secrets (installed app) + developer_token
- refresh.json: OAuth authorized user info (includes refresh_token)

No credentials are ever logged per Constitution Principle VI.
"""

import json
import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow


class CredentialError(Exception):
    """Raised when credentials are missing, invalid, or malformed."""

    pass


@dataclass
class CredentialSet:
    """
    Holds Google Ads API credentials loaded from files.

    Attributes:
        client_id: OAuth2 client ID
        client_secret: OAuth2 client secret
        developer_token: Google Ads API developer token
        refresh_token: OAuth2 refresh token
        login_customer_id: Optional MCC account ID for manager accounts
    """

    client_id: str
    client_secret: str
    developer_token: str
    refresh_token: str
    login_customer_id: str | None = None


ADWORDS_SCOPE = "https://www.googleapis.com/auth/adwords"
SCOPES = [ADWORDS_SCOPE]


def load_credentials(
    secret_path: str | Path = "secret.json",
    refresh_path: str | Path = "refresh.json",
    login_customer_id: str | None = None,
) -> CredentialSet:
    """
    Load credentials from JSON files without triggering any OAuth flow.

    Reads client_id, client_secret, and developer_token from secret.json and
    refresh_token from refresh.json.  No network calls, browser windows, or
    interactive prompts are performed; use OAuthClient directly when the OAuth
    flow is required.

    Args:
        secret_path: Path to secret.json containing client_id, client_secret, developer_token
        refresh_path: Path to refresh.json containing refresh_token
        login_customer_id: Optional MCC login customer ID

    Returns:
        CredentialSet with all loaded credentials

    Raises:
        CredentialError: If files are missing, malformed, or missing required fields
    """
    secret_path = Path(secret_path)
    refresh_path = Path(refresh_path)

    if not secret_path.exists():
        raise CredentialError(
            f"Missing credential file: {secret_path}\n"
            "  Download OAuth client credentials from Google Cloud Console"
        )

    if not refresh_path.exists():
        raise CredentialError(
            f"Missing credential file: {refresh_path}\n"
            "  Run authentication first to generate refresh token"
        )

    try:
        secret_data = json.loads(secret_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CredentialError(f"Invalid JSON in {secret_path}: {e.msg} at line {e.lineno}") from e

    try:
        refresh_data = json.loads(refresh_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CredentialError(f"Invalid JSON in {refresh_path}: {e.msg} at line {e.lineno}") from e

    client_id = _validate_field(secret_data, "client_id", str(secret_path))
    client_secret = _validate_field(secret_data, "client_secret", str(secret_path))
    developer_token = _get_developer_token(secret_data)
    refresh_token = _validate_field(refresh_data, "refresh_token", str(refresh_path))

    return CredentialSet(
        client_id=client_id,
        client_secret=client_secret,
        developer_token=developer_token,
        refresh_token=refresh_token,
        login_customer_id=login_customer_id,
    )


def _validate_field(data: dict[str, Any], field: str, source_file: str) -> str:
    """
    Validate a required field exists and is a non-empty string.

    Args:
        data: Dictionary containing the field
        field: Field name to validate
        source_file: Source file name for error messages

    Returns:
        The validated field value

    Raises:
        CredentialError: If field is missing, empty, or whitespace-only
    """
    if field not in data:
        raise CredentialError(
            f"Missing required field in {source_file}: {field}\n"
            f"  Ensure {source_file} contains: {field}"
        )

    value = data[field]

    if not isinstance(value, str):
        raise CredentialError(f"Invalid field type in {source_file}: {field} must be a string")

    if not value or not value.strip():
        raise CredentialError(f"Empty or whitespace-only field in {source_file}: {field}")

    if "\n" in value or "\r" in value:
        raise CredentialError(f"Invalid field value in {source_file}: {field} contains newlines")

    return value.strip()


def _get_developer_token(secret_data: dict[str, Any]) -> str:
    developer_token = secret_data.get("developer_token")
    if developer_token and isinstance(developer_token, str) and developer_token.strip():
        return developer_token.strip()
    env_token = os.environ.get("GOOGLE_ADS_DEVELOPER_TOKEN")
    if env_token:
        return env_token.strip()
    raise CredentialError(
        "Missing required field: developer_token\n"
        "  Add developer_token to secret.json or set GOOGLE_ADS_DEVELOPER_TOKEN."
    )


class OAuthClient:
    """OAuth2 client for Google API authentication."""

    def __init__(
        self,
        secret_file: Path,
        refresh_file: Path,
        scopes: list[str] | None = None,
    ) -> None:
        self._secret_file = secret_file
        self._refresh_file = refresh_file
        self._scopes = scopes or SCOPES
        self._credentials: Credentials | None = None

    def get_credentials(self) -> Credentials:
        """Get valid credentials, refreshing or re-authenticating as needed."""
        if self._credentials and self._credentials.valid:
            return self._credentials

        self._credentials = self._load_cached_credentials()

        if self._credentials and self._credentials.expired and self._credentials.refresh_token:
            self._refresh_credentials()
        elif not self._credentials:
            self._authenticate()

        return self._credentials

    def _load_cached_credentials(self) -> Credentials | None:
        """Load credentials from the refresh token file."""
        if not self._refresh_file.exists():
            return None

        try:
            token_data = json.loads(self._refresh_file.read_text(encoding="utf-8"))
            return Credentials.from_authorized_user_info(token_data, self._scopes)
        except (json.JSONDecodeError, ValueError, KeyError):
            return None

    def _refresh_credentials(self) -> None:
        """Refresh expired credentials."""
        try:
            with _without_proxy_env():
                self._credentials.refresh(Request())
                self._save_credentials()
        except Exception:
            self._authenticate()

    def _authenticate(self) -> None:
        """Run the OAuth2 flow to get new credentials."""
        flow = InstalledAppFlow.from_client_secrets_file(
            str(self._secret_file),
            self._scopes,
        )
        with _without_proxy_env():
            self._credentials = flow.run_local_server(port=0)
        self._save_credentials()

    def _save_credentials(self) -> None:
        """Save credentials to the refresh token file."""
        self._refresh_file.parent.mkdir(parents=True, exist_ok=True)
        token_data = {
            "token": self._credentials.token,
            "refresh_token": self._credentials.refresh_token,
            "token_uri": self._credentials.token_uri,
            "client_id": self._credentials.client_id,
            "client_secret": self._credentials.client_secret,
            "scopes": self._credentials.scopes,
        }
        self._refresh_file.write_text(
            json.dumps(token_data, indent=2),
            encoding="utf-8",
        )


@contextmanager
def _without_proxy_env() -> Any:
    """
    Temporarily disable proxy environment variables.

    This avoids OAuth token exchange failures when a system proxy
    is configured but unreachable (e.g., 127.0.0.1:9).
    """
    keys = [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "http_proxy",
        "https_proxy",
        "NO_PROXY",
        "no_proxy",
    ]
    original = {key: os.environ.get(key) for key in keys}
    try:
        for key in keys:
            if key in os.environ:
                del os.environ[key]
        yield
    finally:
        for key, value in original.items():
            if value is None:
                if key in os.environ:
                    del os.environ[key]
            else:
                os.environ[key] = value


def build_client_config(
    credentials: CredentialSet,
    use_proto_plus: bool = True,
) -> dict[str, Any]:
    """
    Build configuration dict compatible with GoogleAdsClient.load_from_dict().

    Args:
        credentials: CredentialSet with all credentials
        use_proto_plus: Whether to use proto-plus (default True)

    Returns:
        Dictionary suitable for GoogleAdsClient.load_from_dict()
    """
    config: dict[str, Any] = {
        "developer_token": credentials.developer_token,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "refresh_token": credentials.refresh_token,
        "use_proto_plus": use_proto_plus,
    }

    if credentials.login_customer_id:
        config["login_customer_id"] = credentials.login_customer_id

    return config


def validate_customer_id(customer_id: str) -> str:
    """
    Validate a Google Ads customer ID format.

    Args:
        customer_id: The customer ID to validate

    Returns:
        Cleaned customer ID (digits only)

    Raises:
        CredentialError: If customer ID is invalid
    """
    if not customer_id:
        raise CredentialError(
            "Missing customer ID\n"
            "  Provide --customer-id or set GOOGLE_ADS_CUSTOMER_ID environment variable"
        )

    # Remove dashes if present (some people format as 123-456-7890)
    cleaned = customer_id.replace("-", "").replace(" ", "")

    if not cleaned.isdigit():
        raise CredentialError(
            "Invalid customer ID format: must be numeric (10 digits)\n  Example: 1234567890"
        )

    if len(cleaned) != 10:
        raise CredentialError(
            f"Invalid customer ID length: expected 10 digits, got {len(cleaned)}\n"
            f"  Example: 1234567890"
        )

    return cleaned
