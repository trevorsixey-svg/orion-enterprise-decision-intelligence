# Deployment Guide

## Local Streamlit

Install the development requirements and run:

    python -m pip install -r requirements-dev.txt
    streamlit run app.py

The core application uses generated data and requires no API credentials.

## Local API

Run:

    uvicorn orion.api:app --host 127.0.0.1 --port 8000

Open the docs endpoint for the interactive API reference.

## Docker

Build and start the Streamlit service:

    docker compose up --build

The container exposes Streamlit on port 8501 and retains the SQLite archive in a named Docker volume. To run the API instead, override the command:

    docker compose run --service-ports orion-ai uvicorn orion.api:app --host 0.0.0.0 --port 8000

## Environment

Copy .env.example to .env for local configuration; the API loads this file at startup. Dataset uploads are disabled by default. For trusted local development only, explicitly set ORION_ALLOW_DATA_UPLOAD=true in .env and restart the API. Never enable unauthenticated public uploads, and never commit secrets or local database files.

## Production checklist

- Add authentication and role-based access control.
- Isolate each user's or tenant's saved decision runs.
- Use managed database storage, migrations and encrypted backups.
- Add HTTPS, request-size limits, rate limiting and monitoring.
- Validate assumptions and analytical methods with domain experts.
- Define retention and deletion policies.
- Conduct security, privacy, fairness and model-risk reviews.
