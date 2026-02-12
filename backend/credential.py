"""
Token credential for Azure SDK - wraps OAuth access token.
Used when user grants permissions via web; we run discovery with their token.
"""

from datetime import datetime, timezone
from typing import Optional

from azure.core.credentials import AccessToken, TokenCredential


class StaticTokenCredential(TokenCredential):
    """Credential that returns a fixed access token. Used for delegated user flow."""

    def __init__(self, access_token: str, expires_on: Optional[int] = None):
        self._token = access_token
        # Default 1 hour from now if not provided
        self._expires_on = expires_on or int(datetime.now(timezone.utc).timestamp()) + 3600

    def get_token(self, *scopes: str, **kwargs) -> AccessToken:
        return AccessToken(self._token, self._expires_on)
