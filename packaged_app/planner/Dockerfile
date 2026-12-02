# planner: tomorrow's couriers per store and per hour. FastAPI + scikit-learn + scipy, CPU only.
# The world (city, customers, simulation) is NOT copied in: compose mounts ../world at /world, read-only.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WORLD_DIR=/world DATA_DIR=/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py *.json ./
COPY static ./static

EXPOSE 8007
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8007", "--no-access-log"]
