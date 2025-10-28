# NIFTY50 PEMA Scanner (Render)

FastAPI service scanning NIFTY50 for (H+L+C)/3 EMA signals on **125-minute** and **Daily** timeframes.

## Deploy to Render
1. Push this folder to a GitHub repo.
2. On https://render.com → New → Web Service → connect your repo.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
5. Plan: Free → Deploy.

## Endpoints
- `/` → status JSON
- `/health` → `{ "status": "ok" }`
- `/docs` → Swagger UI
- `/scan?only_signals=true` → Signals on 125m & 1d
