import requests

class OkEmpregoConnector:
    def __init__(self, country: str = "PT"):
        self.base_url = "https://www.okemprego.com/api/v1/jobs"
        self.country = country
        self.requests_made = 0
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def fetch_jobs(self, page: int = 1, per_page: int = 50) -> dict:
        params = {
            "country": self.country,
            "sort": "newest",
            "page": page,
            "perPage": per_page
        }

        self.requests_made += 1
        response = self.session.get(
            self.base_url,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        return response.json()

    def fetch_batch(self, max_pages: int = 4, per_page: int = 50) -> list[dict]:
        all_jobs = []

        for page in range(1, max_pages + 1):
            data = self.fetch_jobs(page=page, per_page=per_page)
            jobs = data.get("data", [])
            all_jobs.extend(jobs)

            links = data.get("links") or {}
            if not jobs or not links.get("next"):
                break

        return all_jobs