#!/usr/bin/env bash
set -Eeuo pipefail

if [[ ${1:-} != --confirm-demo-reset ]]; then
  echo 'Использование: bash ops/scripts/reset-demo.sh --confirm-demo-reset' >&2
  exit 2
fi

project=${FIXSNAP_DEMO_PROJECT:-fixsnap-demo}
compose_file=${FIXSNAP_DEMO_COMPOSE_FILE:-backend/compose.yaml}
env_file=${FIXSNAP_DEMO_ENV_FILE:-backend/.env.demo}
if [[ ! -f "$env_file" ]]; then
  echo "Нет $env_file. Создайте его из backend/.env.demo.example" >&2
  exit 2
fi

# Удаляем только явно именованный локальный demo project.
docker compose -p "$project" --env-file "$env_file" -f "$compose_file" --profile test down --volumes --remove-orphans
rm -rf "${FIXSNAP_DEMO_STORAGE:-/tmp/fixsnap-demo-storage}"
echo "Demo project $project stopped and its volumes/storage removed"
