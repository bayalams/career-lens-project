import os
from dotenv import load_dotenv
from careerlens_jobs.connectors.radar_emprego import RadarEmpregoConnector
from pathlib import Path
from pprint import pprint

ROOT_DIR = Path(__file__).resolve().parents[3]

load_dotenv(ROOT_DIR / ".env")

api_key = os.getenv("JOB_API_KEY")

connector = RadarEmpregoConnector(api_key)

data = connector.fetch_jobs(limit=5, offset=0)

print("Response keys:", list(data.keys()))
print("Jobs retrieved:", len(data["jobs"]))
print("First job attributes:", list(data["jobs"][0].keys()) if data["jobs"] else [])
pprint(data["jobs"])

