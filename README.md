# CareerLens

A local-first job search platform for discovering early-career data, AI, engineering and analytics opportunities across Europe, including public institutions and nonprofit organisations.

## Current milestone: V0.1

Explore the Greenhouse Job Board API and inspect the raw vacancy data. Ingestion and processing will initially live together in the job service. No live connector, database, or ranking engine has been implemented yet.

## Development

From the repository root, on macOS:

```bash
cd services/job_service
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
```

Python 3.10 or newer is required by this starter configuration. The single smoke test checks that the package is importable; it does not test job ingestion.

## Architecture

The project will evolve towards microservices, one service at a time. Python, PostgreSQL and Docker are agreed choices. PostgreSQL and Docker will be configured when persistence is introduced. See `docs/decisions/001-architecture.md`.

## Privacy

Do not commit real CVs, candidate profiles, job application records, credentials, or raw downloaded data. Use synthetic examples in public documentation and tests. The `.gitignore` is a safeguard, not a substitute for reviewing staged files.
