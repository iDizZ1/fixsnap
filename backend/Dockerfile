FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml setup.py ./
COPY app ./app
RUN python -m pip wheel --no-cache-dir --no-deps --wheel-dir /wheels .

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/fixsnap

RUN groupadd --gid 10001 fixsnap \
    && useradd --uid 10001 --gid 10001 --no-create-home fixsnap \
    && install -d -m 0700 -o fixsnap -g fixsnap /var/lib/fixsnap/files

COPY --from=build /wheels /wheels
RUN python -m pip install --no-cache-dir /wheels/*.whl \
    && python -m pip check \
    && rm -rf /wheels

COPY alembic.ini ./
COPY alembic ./alembic
USER 10001:10001
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
