#!/usr/bin/env bash
# Проверяем только отдельный одноразовый проект и его синтетические данные.
set -Eeuo pipefail

trap 'result=$?; printf "Smoke: ошибка в строке %s, код %s\n" "$LINENO" "$result" >&2' ERR
if [[ "${1:-}" != "--confirm-disposable" ]]; then
    echo "Укажите --confirm-disposable: будет создан и удалён отдельный тестовый стенд." >&2
    exit 2
fi
for command in docker curl openssl dd; do command -v "$command" >/dev/null; done
docker compose version >/dev/null
backend="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
umask 077
scratch="$(mktemp -d)"
project="fixsnap-smoke-$(openssl rand -hex 6)"
domain="fixsnap.staging.test"
http_port="${SMOKE_HTTP_PORT:-18080}"
https_port="${SMOKE_HTTPS_PORT:-18443}"
config="$scratch/staging.env"
compose() {
    docker compose -p "$project" --env-file "$config" -f "$backend/compose.staging.yaml" \
        --profile notification-stub "$@"
}
cleanup() {
    code=$?
    trap - EXIT
    if [[ -f "$config" ]]; then
        if [[ "$code" != 0 ]]; then compose ps -a >&2 || true; fi
        if ! compose down --volumes --remove-orphans; then
            echo "Не удалось удалить одноразовый проект $project" >&2
            code=1
        else
            docker image rm "$project:smoke" >/dev/null 2>&1 || true
        fi
    fi
    rm -rf "$scratch"
    exit "$code"
}
trap cleanup EXIT
mkdir "$scratch/tls"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=FixSnap smoke CA' \
    -keyout "$scratch/ca.key" -out "$scratch/tls/clients-ca.pem" >/dev/null 2>&1
printf 'subjectAltName=DNS:%s\nextendedKeyUsage=serverAuth\n' "$domain" > "$scratch/server.ext"
printf 'extendedKeyUsage=clientAuth\n' > "$scratch/client.ext"
for name in server client; do
    openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$name" \
        -keyout "$scratch/$name.key" -out "$scratch/$name.csr" >/dev/null 2>&1
    openssl x509 -req -in "$scratch/$name.csr" -CA "$scratch/tls/clients-ca.pem" \
        -CAkey "$scratch/ca.key" -CAcreateserial -days 1 -extfile "$scratch/$name.ext" \
        -out "$scratch/$name.pem" >/dev/null 2>&1
done
cp "$scratch/server.key" "$scratch/tls/privkey.pem"
cp "$scratch/server.pem" "$scratch/tls/fullchain.pem"
password="$(openssl rand -hex 32)"
cat > "$config" <<ENV
STAGING_DOMAIN=$domain
STAGING_BIND_IP=127.0.0.1
STAGING_HTTP_PORT=$http_port
STAGING_HTTPS_PORT=$https_port
STAGING_TLS_DIR=$scratch/tls
STAGING_EDGE_SUBNET=${SMOKE_EDGE_SUBNET:-172.30.95.0/28}
STAGING_PROXY_IP=${SMOKE_PROXY_IP:-172.30.95.2}
STAGING_API_IP=${SMOKE_API_IP:-172.30.95.3}
FIXSNAP_IMAGE=$project:smoke
POSTGRES_ADMIN_PASSWORD=$(openssl rand -hex 32)
FIXSNAP_DB_PASSWORD=$password
DATABASE_URL=postgresql+psycopg://fixsnap:$password@db:5432/fixsnap_staging
AUTH_ALLOW_FAKE_OTP_IN_PRODUCTION=true
AUTH_JWT_SECRET=$(openssl rand -hex 32)
AUTH_OTP_HMAC_SECRET=$(openssl rand -hex 32)
AUTH_RATE_LIMIT_SECRET=$(openssl rand -hex 32)
INVITATION_CODE_HMAC_SECRET=$(openssl rand -hex 32)
INVITATION_RATE_LIMIT_SECRET=$(openssl rand -hex 32)
NOTIFICATIONS_STUB_ENABLED=true
ENV
client() {
    curl --noproxy '*' --connect-timeout 4 --max-time 15 -sS \
        --resolve "$domain:$https_port:127.0.0.1" \
        --cacert "$scratch/tls/clients-ca.pem" \
        --cert "$scratch/client.pem" --key "$scratch/client.key" "$@"
}
base="https://$domain:$https_port"
status() {
    local http_status
    http_status="$(client -o "$scratch/body" -w '%{http_code}' "$@")" || {
        echo "Smoke: curl завершился с ошибкой" >&2
        return 1
    }
    printf 'Smoke: HTTP %s\n' "$http_status" >&2
    printf '%s' "$http_status"
}
wait_ready() {
    for ((attempt=0; attempt<90; attempt++)); do
        if [[ "$(status "$base/api/v1/ready" 2>/dev/null || true)" == 200 ]]; then return; fi
        sleep 2
    done
    echo "API не стало ready" >&2
    return 1
}
wait_health() {
    for ((attempt=0; attempt<90; attempt++)); do
        local all=1 id
        for service in db api proxy documents notifications media-cleanup document-cleanup \
                       invitations auth-cleanup checkout-reminders; do
            id="$(compose ps -q "$service")"
            if [[ -z "$id" ]] || [[ "$(docker inspect -f '{{.State.Health.Status}}' "$id")" != healthy ]]; then
                all=0
            fi
        done
        [[ "$all" == 1 ]] && return
        sleep 2
    done
    echo "Контейнеры не стали healthy" >&2
    return 1
}
compose config --quiet
compose up -d --build
wait_ready
wait_health
[[ "$(status "$base/api/v1/health")" == 200 ]]
[[ "$(status --header 'Host: invalid.test' "$base/api/v1/health")" == 421 ]]
[[ "$(status "$base/api/v1/notifications/")" == 401 ]]
[[ "$(status "$base/docs")" == 404 ]]

without_cert="$(curl --noproxy '*' -sS --max-time 10 \
    --resolve "$domain:$https_port:127.0.0.1" --cacert "$scratch/tls/clients-ca.pem" \
    -o /dev/null -w '%{http_code}' "$base/api/v1/health" 2>/dev/null || true)"
[[ "$without_cert" != 200 ]]
redirect="$(curl --noproxy '*' -sS --resolve "$domain:$http_port:127.0.0.1" \
    -o /dev/null -w '%{http_code}' "http://$domain:$http_port/api/v1/health")"
[[ "$redirect" == 308 ]]
dd if=/dev/zero of="$scratch/oversized" bs=1M count=12 status=none
[[ "$(status --header 'Content-Type: application/octet-stream' \
    --data-binary "@$scratch/oversized" "$base/api/v1/auth/sms/challenges")" == 413 ]]

# Проверяем реальные привязки портов контейнеров API и БД.
for service in api db; do
    container_id="$(compose ps -q "$service")"
    if [[ -z "$container_id" ]]; then
        echo "Smoke: контейнер $service не найден" >&2
        exit 1
    fi

    docker inspect --format '{{json .HostConfig.PortBindings}}' "$container_id" |
        python3 -c '
import json
import sys

service = sys.argv[1]
bindings = json.load(sys.stdin) or {}
published = {port: values for port, values in bindings.items() if values}
if published:
    print(f"Smoke: у {service} опубликованы порты: {published}", file=sys.stderr)
    sys.exit(1)
print(f"Smoke: у {service} нет опубликованных портов", file=sys.stderr)
' "$service"
done

compose stop db
[[ "$(status "$base/api/v1/health")" == 200 ]]
[[ "$(status "$base/api/v1/ready")" == 503 ]]
compose start db
wait_ready
compose restart documents
compose up -d --no-deps --force-recreate api
wait_ready
wait_health
echo "Smoke: HTTPS/mTLS, изоляция, лимит тела, миграция, workers и восстановление проверены."
