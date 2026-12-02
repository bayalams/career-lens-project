import os
from dotenv import load_dotenv

from careerlens_jobs.connectors.radar_emprego import RadarEmpregoConnector
from careerlens_jobs.ingestion import insert_raw_jobs

def main():
    load_dotenv()

    api_key = os.environ["JOB_API_KEY"]
    
    connector = RadarEmpregoConnector(api_key)

    jobs = connector.fetch_batch(max_pages=3, limit=20) 

    result = insert_raw_jobs(
        source="radar_emprego",
        jobs=jobs
    )

    print(f"jobs retrieved: {result.retrieved}")
    print(f"jobs inserted: {result.inserted}")
    print(f"jobs skipped: {result.skipped}")

if __name__ == "__main__":
    main()
