import os
from dotenv import load_dotenv
from careerlens_jobs.connectors.radar_emprego import RadarEmpregoConnector
from pathlib import Path
from pprint import pprint

ROOT_DIR = Path(__file__).resolve().parents[3]

load_dotenv(ROOT_DIR / ".env")

api_key = os.getenv("JOB_API_KEY")

connector = RadarEmpregoConnector(api_key)

jobs = connector.fetch_batch(max_pages=3, limit=20)

print("Total jobs retrieved:", len(jobs))

print("First job ID:", jobs[0]["id"] if jobs else None)
print("Last job ID:", jobs[-1]["id"] if jobs else None)
