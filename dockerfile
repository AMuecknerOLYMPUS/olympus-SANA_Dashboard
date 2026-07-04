FROM python:3.12.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN useradd --create-home --shell /usr/sbin/nologin appuser

COPY backend/requirements.txt ./requirements.txt
RUN python -m pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY backend/ ./

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 5001

CMD ["gunicorn", "--workers=1", "--threads=1", "--bind=0.0.0.0:5001", "collect_data:app"]