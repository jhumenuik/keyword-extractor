"""Unit tests for credential loading and validation."""

from pathlib import Path

import pytest

from src.credentials import (
    CredentialError,
    CredentialSet,
    build_client_config,
    load_credentials,
    validate_customer_id,
)

# Path to test fixtures
FIXTURES_DIR = Path(__file__).parent.parent / "fixtures" / "credentials"


class TestLoadCredentials:
    """Tests for load_credentials function."""

    def test_load_valid_credentials(self):
        """Should load valid credentials successfully."""
        credentials = load_credentials(
            secret_path=FIXTURES_DIR / "valid_secret.json",
            refresh_path=FIXTURES_DIR / "valid_refresh.json",
        )

        assert credentials.client_id == "123456789.apps.googleusercontent.com"
        assert credentials.client_secret == "test-client-secret-value"
        assert credentials.developer_token == "test-developer-token-value"
        assert credentials.refresh_token == "test-refresh-token-value"
        assert credentials.login_customer_id is None

    def test_load_with_login_customer_id(self):
        """Should include login_customer_id when provided."""
        credentials = load_credentials(
            secret_path=FIXTURES_DIR / "valid_secret.json",
            refresh_path=FIXTURES_DIR / "valid_refresh.json",
            login_customer_id="1234567890",
        )

        assert credentials.login_customer_id == "1234567890"

    def test_missing_secret_file(self, tmp_path):
        """Should raise error when secret.json is missing."""
        with pytest.raises(CredentialError) as exc_info:
            load_credentials(
                secret_path=tmp_path / "nonexistent.json",
                refresh_path=FIXTURES_DIR / "valid_refresh.json",
            )

        assert "Missing credential file" in str(exc_info.value)
        assert "secret.json" in str(exc_info.value) or "nonexistent.json" in str(exc_info.value)

    def test_missing_refresh_file(self, tmp_path):
        """Should raise error when refresh.json is missing."""
        with pytest.raises(CredentialError) as exc_info:
            load_credentials(
                secret_path=FIXTURES_DIR / "valid_secret.json",
                refresh_path=tmp_path / "nonexistent.json",
            )

        assert "Missing credential file" in str(exc_info.value)

    def test_missing_required_field(self):
        """Should raise error when required field is missing."""
        with pytest.raises(CredentialError) as exc_info:
            load_credentials(
                secret_path=FIXTURES_DIR / "invalid_secret_missing_field.json",
                refresh_path=FIXTURES_DIR / "valid_refresh.json",
            )

        assert "Missing required field" in str(exc_info.value)
        assert "developer_token" in str(exc_info.value)

    def test_empty_field(self):
        """Should raise error when field is empty."""
        with pytest.raises(CredentialError) as exc_info:
            load_credentials(
                secret_path=FIXTURES_DIR / "invalid_secret_empty_field.json",
                refresh_path=FIXTURES_DIR / "valid_refresh.json",
            )

        assert "Empty or whitespace-only" in str(exc_info.value)

    def test_invalid_json(self, tmp_path):
        """Should raise error for invalid JSON."""
        invalid_json = tmp_path / "invalid.json"
        invalid_json.write_text("{ invalid json }")

        with pytest.raises(CredentialError) as exc_info:
            load_credentials(
                secret_path=invalid_json,
                refresh_path=FIXTURES_DIR / "valid_refresh.json",
            )

        assert "Invalid JSON" in str(exc_info.value)

    def test_no_credentials_in_error_message(self):
        """Error messages should not contain credential values."""
        with pytest.raises(CredentialError) as exc_info:
            load_credentials(
                secret_path=FIXTURES_DIR / "invalid_secret_missing_field.json",
                refresh_path=FIXTURES_DIR / "valid_refresh.json",
            )

        error_msg = str(exc_info.value)
        # Should not contain any actual credential values from valid files
        assert "test-client-secret-value" not in error_msg
        assert "test-developer-token-value" not in error_msg


class TestBuildClientConfig:
    """Tests for build_client_config function."""

    def test_basic_config(self):
        """Should build basic config dict."""
        credentials = CredentialSet(
            client_id="client-id",
            client_secret="client-secret",
            developer_token="dev-token",
            refresh_token="refresh-token",
        )

        config = build_client_config(credentials)

        assert config["client_id"] == "client-id"
        assert config["client_secret"] == "client-secret"
        assert config["developer_token"] == "dev-token"
        assert config["refresh_token"] == "refresh-token"
        assert config["use_proto_plus"] is True
        assert "login_customer_id" not in config

    def test_with_login_customer_id(self):
        """Should include login_customer_id when provided."""
        credentials = CredentialSet(
            client_id="client-id",
            client_secret="client-secret",
            developer_token="dev-token",
            refresh_token="refresh-token",
            login_customer_id="1234567890",
        )

        config = build_client_config(credentials)

        assert config["login_customer_id"] == "1234567890"

    def test_proto_plus_disabled(self):
        """Should respect use_proto_plus parameter."""
        credentials = CredentialSet(
            client_id="client-id",
            client_secret="client-secret",
            developer_token="dev-token",
            refresh_token="refresh-token",
        )

        config = build_client_config(credentials, use_proto_plus=False)

        assert config["use_proto_plus"] is False


class TestValidateCustomerId:
    """Tests for validate_customer_id function."""

    def test_valid_customer_id(self):
        """Should accept valid 10-digit customer ID."""
        assert validate_customer_id("1234567890") == "1234567890"

    def test_with_dashes(self):
        """Should accept customer ID with dashes."""
        assert validate_customer_id("123-456-7890") == "1234567890"

    def test_with_spaces(self):
        """Should accept customer ID with spaces."""
        assert validate_customer_id("123 456 7890") == "1234567890"

    def test_empty_customer_id(self):
        """Should raise error for empty customer ID."""
        with pytest.raises(CredentialError) as exc_info:
            validate_customer_id("")

        assert "Missing customer ID" in str(exc_info.value)

    def test_none_customer_id(self):
        """Should raise error for None customer ID."""
        with pytest.raises(CredentialError) as exc_info:
            validate_customer_id(None)

        assert "Missing customer ID" in str(exc_info.value)

    def test_non_numeric(self):
        """Should raise error for non-numeric customer ID."""
        with pytest.raises(CredentialError) as exc_info:
            validate_customer_id("abc1234567")

        assert "Invalid customer ID format" in str(exc_info.value)

    def test_wrong_length(self):
        """Should raise error for wrong length customer ID."""
        with pytest.raises(CredentialError) as exc_info:
            validate_customer_id("12345")

        assert "Invalid customer ID length" in str(exc_info.value)
