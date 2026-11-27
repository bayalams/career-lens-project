# CareerLens

CareerLens is a local-first job search intelligence platform designed to help users discover relevant early-career opportunities across Europe in data science, artificial intelligence, data engineering and analytics.

The project aims to centralize vacancy discovery, reduce repetitive searches and support more informed application decisions. It is being developed incrementally, with an emphasis on maintainability, data quality and privacy.

## Current status

**V0.1 — Project foundation and ingestion exploration**
a
The initial Python package and testing setup are in place. The first development milestone focuses on retrieving and inspecting structured vacancy data before implementing normalization, validation and persistent storage.

No live ingestion connector, database or recommendation engine has been implemented yet.

## Architecture

CareerLens adopts a microservices architecture as its target design, introducing services progressively as functionality is developed.

The first service, the Job Service, will be responsible for vacancy ingestion and processing. PostgreSQL will be introduced for persistent storage and will run locally using Docker.

## Technology stack

| Technology | Purpose | Status |
| --- | --- | --- |
| Python 3.10+ | Application development | In use |
| pytest | Automated testing | In use |
| PostgreSQL | Persistent storage | Planned |
| Docker | Containerization | Planned |

## Getting started

From the repository root, run:

```bash
cd services/job_service
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

Run the initial smoke test:

```bash
python -m pytest
```

The smoke test verifies that the Python package can be imported. It does not test ingestion or database connectivity.

## Data privacy

This repository contains only reusable code, generic technical documentation and synthetic test fixtures, where applicable. External integrations, provider identities, endpoints, collected vacancy data, credentials and personal information are kept outside version control.

## Development approach

New components are introduced incrementally, with technical decisions documented and functionality tested before progressing to the next milestone.
