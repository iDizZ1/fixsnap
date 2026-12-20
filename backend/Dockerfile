FROM python:3.12-slim-bookworm AS build
WORKDIR /build
COPY pyproject.toml setup.py ./
COPY app ./app
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels .

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    DEPLOY_ALEMBIC_CONFIG=/opt/fixsnap/alembic.ini

RUN groupadd --gid 10001 fixsnap \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin fixsnap \
    && python -m venv /opt/venv \
    && install -d -o fixsnap -g fixsnap -m 0700 /var/lib/fixsnap/storage
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels fixsnap-backend \
    && pip check \
    && rm -rf /wheels

WORKDIR /opt/fixsnap
COPY alembic.ini ./
COPY alembic ./alembic
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
