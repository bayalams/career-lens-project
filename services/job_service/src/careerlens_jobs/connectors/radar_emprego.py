import requests

class RadarEmpregoConnector:

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("Missing API key")

        self.base_url = "https://radaremprego.pt/api/v1/jobs"

        self.headers = {
            "Authorization": f"Bearer {api_key}"
        }

    def fetch_jobs(self, limit: int = 20, offset: int = 0) -> dict:

        params = {
            "limit": limit,
            "offset": offset
        }

        response = requests.get(
            self.base_url,
            headers=self.headers,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        return response.json()
    