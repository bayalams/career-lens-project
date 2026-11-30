import os
from dotenv import load_dotenv

from careerlens_jobs.connectors.radar_emprego import RadarEmpregoConnector
from careerlens_jobs.ingestion import insert_raw_jobs

def main():
    load_dotenv()

    api_key = os.environ["JOB_API_KEY"]
    
    connector = RadarEmpregoConnector(api_key)

    data = connector.fetch_jobs(limit=20, offset=0)

    jobs = data["jobs"]

    inserted_count = insert_raw_jobs(
        source="radar_emprego",
        jobs=jobs
    )

    print(f"jobs retrieved: {len(jobs)}")
    print(f"jobs inserted: {inserted_count}")

if __name__ == "__main__":
    main()
