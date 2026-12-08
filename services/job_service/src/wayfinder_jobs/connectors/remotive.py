import requests


class RemotiveConnector:
    def __init__(self):
        self.base_url = "https://remotive.com/api/remote-jobs"
        self.requests_made = 0
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def fetch_jobs(self, limit: int | None = None, category: str | None = None) -> dict:
        params = {}
        if limit is not None:
            params["limit"] = limit
        if category is not None:
            params["category"] = category

        self.requests_made += 1
        response = self.session.get(
            self.base_url,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        return response.json()

    def fetch_batch(self, max_pages: int = 1, limit: int = 200) -> list[dict]:
        if max_pages <= 0:
            return []
        data = self.fetch_jobs(limit=limit)
        return data.get("jobs", [])