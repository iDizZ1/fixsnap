#!/bin/sh
# Только первый запуск нового volume PostgreSQL; API не использует роль postgres.
set -eu
psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password FIXSNAP_DB_PASSWORD
CREATE ROLE fixsnap LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER DATABASE fixsnap_staging OWNER TO fixsnap;
REVOKE CONNECT ON DATABASE fixsnap_staging FROM PUBLIC;
SQL
