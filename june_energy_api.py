"""
Minimal Python client for the (undocumented) June Energy API.

June Energy does not publish a public OpenAPI spec. The endpoints below were
gathered from reverse-engineered community integrations such as
https://github.com/sujithq/myenergy. Use at your own risk -- the API may
change without notice.

Base URL:      https://api.june.energy/
Auth:          OAuth2 password grant -> Bearer token
Token URL:     POST /rest/oauth/token
Data endpoints (all GET, scoped to a contract):
    /eliq/contract/{contract_id}/summary
    /eliq/contract/{contract_id}/electricity/series/15min
    /eliq/contract/{contract_id}/gas/series/15min

Query params for the data endpoints:
    from        yyyy-MM-dd
    to          yyyy-MM-dd
    valueType   usually "ENERGY"

Credentials required (found when logged in on https://app.june.energy):
    client_id, client_secret, username, password, contract_id

Usage:
    export JUNE_CLIENT_ID=...
    export JUNE_CLIENT_SECRET=...
    export JUNE_USERNAME=...
    export JUNE_PASSWORD=...
    export JUNE_CONTRACT_ID=...
    python june_energy_api.py

Requires: requests  (pip install requests)
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from typing import Any

import requests

BASE_URL = "https://api.june.energy"
TOKEN_PATH = "/rest/oauth/token"


class JuneEnergyClient:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        username: str,
        password: str,
        base_url: str = BASE_URL,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.username = username
        self.password = password
        self.base_url = base_url.rstrip("/")
        self._token: str | None = None
        self._session = requests.Session()

    def login(self) -> str:
        """OAuth2 password grant -> access token."""
        data = {
            "grant_type": "password",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "username": self.username,
            "password": self.password,
        }
        resp = self._session.post(
            f"{self.base_url}{TOKEN_PATH}",
            data=data,
            headers={"Accept": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        payload = resp.json()
        self._token = payload["access_token"]
        return self._token

    def _auth_headers(self) -> dict[str, str]:
        if not self._token:
            self.login()
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        resp = self._session.get(
            f"{self.base_url}{path}",
            headers=self._auth_headers(),
            params=params,
            timeout=30,
        )
        # If the token expired, retry once after a fresh login.
        if resp.status_code == 401:
            self.login()
            resp = self._session.get(
                f"{self.base_url}{path}",
                headers=self._auth_headers(),
                params=params,
                timeout=30,
            )
        resp.raise_for_status()
        return resp.json()

    # ---- documented GET endpoints ----

    def get_summary(
        self,
        contract_id: str,
        date_from: date,
        date_to: date,
        value_type: str = "ENERGY",
    ) -> Any:
        return self._get(
            f"/eliq/contract/{contract_id}/summary",
            params={
                "from": date_from.isoformat(),
                "to": date_to.isoformat(),
                "valueType": value_type,
            },
        )

    def get_electricity_15min(
        self,
        contract_id: str,
        date_from: date,
        date_to: date,
        value_type: str = "ENERGY",
    ) -> Any:
        return self._get(
            f"/eliq/contract/{contract_id}/electricity/series/15min",
            params={
                "from": date_from.isoformat(),
                "to": date_to.isoformat(),
                "valueType": value_type,
            },
        )

    def get_gas_15min(
        self,
        contract_id: str,
        date_from: date,
        date_to: date,
        value_type: str = "ENERGY",
    ) -> Any:
        return self._get(
            f"/eliq/contract/{contract_id}/gas/series/15min",
            params={
                "from": date_from.isoformat(),
                "to": date_to.isoformat(),
                "valueType": value_type,
            },
        )


def _env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        print(f"Missing required environment variable: {name}", file=sys.stderr)
        sys.exit(1)
    return value


def main() -> None:
    client = JuneEnergyClient(
        client_id=_env("JUNE_CLIENT_ID"),
        client_secret=_env("JUNE_CLIENT_SECRET"),
        username=_env("JUNE_USERNAME"),
        password=_env("JUNE_PASSWORD"),
    )
    contract_id = _env("JUNE_CONTRACT_ID")

    today = date.today()
    week_ago = today - timedelta(days=7)

    print(f"Fetching data for contract {contract_id} from {week_ago} to {today}\n")

    print("== summary ==")
    print(client.get_summary(contract_id, week_ago, today))

    print("\n== electricity 15min ==")
    print(client.get_electricity_15min(contract_id, week_ago, today))

    print("\n== gas 15min ==")
    print(client.get_gas_15min(contract_id, week_ago, today))


if __name__ == "__main__":
    main()
