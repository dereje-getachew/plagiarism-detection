FROM python:3.11-slim

# OS-level deps needed for psycopg2 / build
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc libpq-dev git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# ensure entrypoint has the executable bit inside the image (defensive)
RUN chmod +x /app/entrypoint.sh

ENV PYTHONUNBUFFERED=1

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
