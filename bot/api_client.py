import httpx


class BackendApiClient:
    def __init__(self, base_url: str, bot_token: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {
            "X-Bot-Token": bot_token,
            "Content-Type": "application/json",
        }
        self.timeout = timeout

    async def get_menu(self, menu_date: str | None = None) -> dict:
        params = {"date": menu_date} if menu_date else {}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(f"{self.base_url}/menu/", params=params, headers=self.headers)
            resp.raise_for_status()
            return resp.json()

    async def get_runs(self, run_date: str | None = None, zone_id: int | None = None) -> dict | list:
        params = {}
        if run_date:
            params["date"] = run_date
        if zone_id:
            params["zone_id"] = zone_id
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(f"{self.base_url}/runs/", params=params, headers=self.headers)
            resp.raise_for_status()
            return resp.json()

    async def get_customers(self, telegram_id: str | None = None) -> list[dict] | dict:
        params = {"telegram_id": telegram_id} if telegram_id else {}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.base_url}/customers/", params=params, headers=self.headers
            )
            resp.raise_for_status()
            return resp.json()

    async def upsert_customer(self, payload: dict) -> tuple[int, dict]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/customers/", json=payload, headers=self.headers
            )
            data = resp.json() if resp.content else {}
            return resp.status_code, data

    async def create_order(self, payload: dict) -> tuple[int, dict]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/orders/", json=payload, headers=self.headers)
            data = resp.json() if resp.content else {}
            return resp.status_code, data

    async def report_unrecognized_message(self, payload: dict) -> tuple[int, dict]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/bot/unrecognized-messages/",
                json=payload,
                headers=self.headers,
            )
            data = resp.json() if resp.content else {}
            return resp.status_code, data