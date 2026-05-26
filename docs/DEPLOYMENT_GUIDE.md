# Deployment Guide

## Local Dashboard

```bash
streamlit run app/dashboard.py
```

## Local API

```bash
uvicorn app.api:app --reload
```

## Docker

```bash
docker compose up --build
```
