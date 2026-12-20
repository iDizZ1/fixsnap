#!/bin/sh
# Только первый запуск нового volume PostgreSQL; API не использует роль postgres.
set -eu
if [ "${#FIXSNAP_DB_PASSWORD}" -lt 32 ] || [ "${#POSTGRES_PASSWORD}" -lt 32 ] \
    || [ "$FIXSNAP_DB_PASSWORD" = "$POSTGRES_PASSWORD" ]; then
    echo "Для PostgreSQL нужны два разных случайных пароля от 32 символов" >&2
    exit 1
fi
psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password FIXSNAP_DB_PASSWORD
CREATE ROLE fixsnap LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER DATABASE fixsnap_staging OWNER TO fixsnap;
REVOKE CONNECT ON DATABASE fixsnap_staging FROM PUBLIC;
SQL
