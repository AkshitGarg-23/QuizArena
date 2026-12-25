FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Render (and most hosts) tell the app which port to use through $PORT.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
