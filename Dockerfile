FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home app

COPY config ./config
COPY club ./club
COPY templates ./templates
COPY static ./static
COPY docker ./docker
COPY manage.py pytest.ini ./
RUN mkdir -p /app/logs /app/.local \
    && chmod 755 /app/docker/entrypoint.sh \
    && DJANGO_SECRET_KEY=build-only-public-placeholder-for-static-assets \
       DB_ENGINE=sqlite python manage.py collectstatic --noinput \
    && chown -R app:app /app

USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "/app/logs/access.log", "--error-logfile", "-"]
