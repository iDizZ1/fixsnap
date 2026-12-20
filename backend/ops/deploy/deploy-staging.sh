#!/usr/bin/env bash
# Только доверенный runner закрытого стенда. Не выводить env/учётные данные.
set -euo pipefail
: "${FIXSNAP_IMAGE:?Нужен image digest}"
: "${RELEASE_SHA:?Нужен SHA релиза}"
: "${BACKUP_ACK:?Нужно подтвердить резервную копию}"
: "${STAGING_HEALTH_URL:?Нужен HTTPS URL readiness}"
: "${STAGING_CA_FILE:?Нужен CA сервера}"
: "${STAGING_CLIENT_CERT_FILE:?Нужен сертификат клиента}"
: "${STAGING_CLIENT_KEY_FILE:?Нужен ключ клиента}"
[[ "$RELEASE_SHA" =~ ^[0-9a-f]{40}$ ]] || { echo 'Некорректный SHA' >&2; exit 2; }
[[ "$FIXSNAP_IMAGE" =~ ^ghcr\.io/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$ ]] || {
    echo 'Нужен образ GHCR по digest' >&2; exit 2;
}
[[ "$BACKUP_ACK" == verified ]] || { echo 'Требуется подтверждение backup' >&2; exit 2; }
[[ "$STAGING_HEALTH_URL" =~ ^https://[a-zA-Z0-9.-]+(:[0-9]+)?/api/v1/ready$ ]] || {
    echo 'Некорректный адрес readiness' >&2; exit 2;
}
for file in "$STAGING_CA_FILE" "$STAGING_CLIENT_CERT_FILE" "$STAGING_CLIENT_KEY_FILE"; do
    [[ -f "$file" && -r "$file" ]] || { echo 'Нет TLS-файла для smoke' >&2; exit 2; }
done
root="${FIXSNAP_DEPLOY_ROOT:-/opt/fixsnap}"
envfile="$root/staging.env"
[[ -f "$envfile" && -r "$envfile" ]] || { echo 'Нет staging.env' >&2; exit 2; }
mkdir -p "$root/releases" "$root/state"
exec 9>"$root/state/deploy.lock"
flock -n 9 || { echo 'Другой deploy уже выполняется' >&2; exit 1; }
release="$root/releases/$RELEASE_SHA"
[[ ! -e "$release" ]] || { echo 'Каталог релиза уже существует; проверьте runbook' >&2; exit 1; }
mkdir -m 750 "$release"
cp -a backend/compose.staging.yaml backend/ops "$release/"
# Абсолютный STAGING_TLS_DIR обязателен: Compose читает его в каталоге релиза.
if ! python3 - "$envfile" <<'PY'
import sys
from pathlib import Path
lines = Path(sys.argv[1]).read_text(encoding='utf-8').splitlines()
values = [line.partition('=')[2].strip().strip('"\'') for line in lines
          if line.strip().startswith('STAGING_TLS_DIR=')]
if len(values) != 1 or not Path(values[0]).is_absolute():
    raise SystemExit('STAGING_TLS_DIR должен быть абсолютным путём')
PY
then exit 2; fi
compose() {
    docker compose -p fixsnap-staging --env-file "$envfile" \
        -f "$release/compose.staging.yaml" --profile notification-stub "$@"
}
export FIXSNAP_IMAGE
compose config --quiet
docker pull "$FIXSNAP_IMAGE"
# Перед несовместимыми миграциями восстановление из backup согласовывается оператором.
compose up -d --no-build --no-deps --wait db
compose stop proxy api documents notifications media-cleanup document-cleanup invitations auth-cleanup checkout-reminders
# Разовый запуск под advisory lock; не делать downgrade и не мигрировать автоматически назад.
compose run --rm --no-deps migrate
compose up -d --no-build --no-deps --force-recreate \
    api documents notifications media-cleanup document-cleanup invitations auth-cleanup checkout-reminders proxy
for attempt in $(seq 1 90); do
    if curl --noproxy '*' --silent --show-error --fail --max-time 5 \
        --cacert "$STAGING_CA_FILE" --cert "$STAGING_CLIENT_CERT_FILE" \
        --key "$STAGING_CLIENT_KEY_FILE" "$STAGING_HEALTH_URL" -o /dev/null; then
        ready=1; break
    fi
    sleep 2
done
[[ "${ready:-0}" == 1 ]] || { echo 'HTTPS readiness не прошёл; нужен forward-fix' >&2; exit 1; }
for attempt in $(seq 1 90); do
    all=1
    for service in db api proxy documents notifications media-cleanup document-cleanup invitations auth-cleanup checkout-reminders; do
        id="$(compose ps -q "$service")"
        [[ -n "$id" ]] && [[ "$(docker inspect -f '{{.State.Health.Status}}' "$id")" == healthy ]] || all=0
    done
    [[ "$all" == 1 ]] && break
    sleep 2
done
[[ "${all:-0}" == 1 ]] || { echo 'Не все сервисы healthy; нужен forward-fix' >&2; exit 1; }
# Метаданные не содержат секретов. Текущий release фиксируется только после smoke.
printf '%s\n' "$FIXSNAP_IMAGE" > "$root/state/image.pending"
mv "$root/state/image.pending" "$root/state/image"
printf '%s\n' "$RELEASE_SHA" > "$root/state/release.pending"
mv "$root/state/release.pending" "$root/state/release"
echo "Стенд обновлён; readiness и health сервисов прошли"
