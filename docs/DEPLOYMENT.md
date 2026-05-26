# Deployment Guide

## Local Dashboard

```bash
streamlit run app/dashboard.py
```

## Local API

```bash
uvicorn app.api:app --reload
```

## Docker Compose

```bash
docker compose up --build
```

Dashboard: `http://localhost:8501`

API Docs: `http://localhost:8000/docs`
