"""Minimal client for the Veeam Backup & Replication REST API.

Authentication follows the VBR REST flow documented at
https://helpcenter.veeam.com/references/vbr/13/rest/1.3-rev1 :

1. POST /api/oauth2/token with grant_type=Password to obtain a bearer token.
2. Send the token in the ``Authorization`` header on every request, together
   with the required ``x-api-version`` header.
3. On 401 (expired token), re-authenticate once and retry.
"""

from __future__ import annotations

import time
from typing import Any

import requests

DEFAULT_API_VERSION = "1.3-rev1"


class VeeamAuthError(RuntimeError):
    """Raised when authentication with the backup server fails."""


class VeeamAPIError(RuntimeError):
    """Raised when the backup server returns an error response."""


class VeeamClient:
    """Small synchronous wrapper around the VBR REST API (read-oriented)."""

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        *,
        verify_tls: bool = True,
        api_version: str = DEFAULT_API_VERSION,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.verify_tls = verify_tls
        self.api_version = api_version
        self.timeout = timeout

        self._token: str | None = None
        self._token_expiry: float = 0.0

    # ------------------------------------------------------------------ auth

    def _authenticate(self) -> None:
        url = f"{self.base_url}/api/oauth2/token"
        headers = {"x-api-version": self.api_version}
        data = {
            "grant_type": "Password",
            "username": self.username,
            "password": self.password,
        }
        try:
            resp = requests.post(
                url, data=data, headers=headers, verify=self.verify_tls, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise VeeamAuthError(f"Cannot reach {url}: {exc}") from exc

        if resp.status_code != 200:
            raise VeeamAuthError(
                f"Authentication failed ({resp.status_code}): {resp.text[:300]}"
            )

        payload = resp.json()
        self._token = payload["access_token"]
        # Refresh slightly before actual expiry to avoid races.
        self._token_expiry = time.time() + int(payload.get("expires_in", 900)) - 30

    # ----------------------------------------------------------------- calls

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET a JSON endpoint, authenticating/retrying as needed."""
        for attempt in (1, 2):
            if not self._token or time.time() >= self._token_expiry:
                self._authenticate()

            headers = {
                "Authorization": f"Bearer {self._token}",
                "x-api-version": self.api_version,
                "Accept": "application/json",
            }
            try:
                resp = requests.get(
                    f"{self.base_url}{path}",
                    params=params,
                    headers=headers,
                    verify=self.verify_tls,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                raise VeeamAPIError(f"Request to {path} failed: {exc}") from exc

            if resp.status_code == 401 and attempt == 1:
                # Token rejected (expired or revoked): re-authenticate and retry.
                self._token = None
                continue

            if resp.status_code >= 400:
                raise VeeamAPIError(f"{path} returned {resp.status_code}: {resp.text[:300]}")

            return resp.json()

        raise VeeamAPIError(f"{path} failed after re-authentication")


def build_base_url(host: str, port: int | None = None) -> str:
    """Normalize user input into a base URL.

    Accepts either a full URL ("https://backup.example.com:9419") or a bare
    hostname/IP plus an optional port. Defaults to HTTPS (port 443; VBR 12.x
    and 13.0 typically expose the REST API on 9419, VBR 13.1+ on 443).
    """
    host = host.strip()
    if host.startswith(("http://", "https://")):
        return host.rstrip("/")
    scheme = "https://"
    port_part = f":{port}" if port else ""
    return f"{scheme}{host}{port_part}"
