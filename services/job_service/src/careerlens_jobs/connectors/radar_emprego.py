import requests

class RadarEmpregoConnector:

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Missing API key")

        self.base_url = "https://radaremprego.pt/api/v1/jobs"
        self.requests_made = 0
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {api_key}"})

    def fetch_jobs(self, limit: int = 20, offset: int = 0) -> dict:

        params = {
            "limit": limit,
            "offset": offset
        }

        self.requests_made += 1
        response = self.session.get(
            self.base_url,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        return response.json()

    def fetch_batch(self, max_pages: int = 10, limit: int = 20) -> list[dict]:

        all_jobs = []
        offset = 0

        for _ in range(max_pages):
            data = self.fetch_jobs(
                limit=limit,
                offset=offset,
            )

            jobs = data["jobs"]
            all_jobs.extend(jobs)

            if not jobs or not data["next"]:
                break

            offset += data["limit"]

        return all_jobs