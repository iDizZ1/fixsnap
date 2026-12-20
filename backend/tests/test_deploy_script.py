"""Локальные проверки допуска deploy без Docker daemon."""

import os
import subprocess
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
SCRIPT = BACKEND / "ops/deploy/deploy-staging.sh"


@pytest.mark.parametrize("field,value", [
    ("RELEASE_SHA", "main"),
    ("FIXSNAP_IMAGE", "ghcr.io/a/b:latest"),
    ("BACKUP_ACK", "not-verified"),
    ("STAGING_HEALTH_URL", "http://example.test/api/v1/ready"),
])
def test_invalid_deployment_is_rejected_before_docker(tmp_path, field, value):
    env = {**os.environ, "RELEASE_SHA": "a" * 40,
           "FIXSNAP_IMAGE": "ghcr.io/a/b@sha256:" + "b" * 64,
           "BACKUP_ACK": "verified", "STAGING_HEALTH_URL": "https://example.test/api/v1/ready",
           "STAGING_CA_FILE": "/missing", "STAGING_CLIENT_CERT_FILE": "/missing",
           "STAGING_CLIENT_KEY_FILE": "/missing", "FIXSNAP_DEPLOY_ROOT": str(tmp_path)}
    env[field] = value
    result = subprocess.run(["bash", str(SCRIPT)], cwd=BACKEND.parent, env=env,
                            capture_output=True, text=True, timeout=10, check=False)
    assert result.returncode == 2
    assert not (tmp_path / "releases").exists()


@pytest.mark.parametrize("fail_migration", [False, True])
def test_deploy_runs_one_migration_before_api(tmp_path, fail_migration):
    root = tmp_path / "staging"
    root.mkdir()
    (root / "staging.env").write_text("STAGING_TLS_DIR=/private/tls\n", encoding="utf-8")
    cert = tmp_path / "client.pem"
    cert.write_text("test", encoding="utf-8")
    mock_bin = tmp_path / "bin"
    mock_bin.mkdir()
    log = tmp_path / "docker.log"
    docker = mock_bin / "docker"
    docker.write_text('''#!/bin/bash
printf '%s\\n' "$*" >> "$MOCK_DOCKER_LOG"
if [[ "$1" == inspect ]]; then echo healthy; exit; fi
if [[ "$*" == *"run --rm --no-deps migrate"* && "${MOCK_FAIL_MIGRATION:-0}" == 1 ]]; then exit 1; fi
for ((i=1; i<=$#; i++)); do
  if [[ "${!i}" == ps ]]; then echo container-id; exit; fi
done
exit 0
''', encoding="utf-8")
    docker.chmod(0o755)
    curl = mock_bin / "curl"
    curl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    curl.chmod(0o755)
    env = {**os.environ, "PATH": f"{mock_bin}:{os.environ['PATH']}",
           "MOCK_DOCKER_LOG": str(log), "MOCK_FAIL_MIGRATION": str(int(fail_migration)),
           "RELEASE_SHA": "a" * 40,
           "FIXSNAP_IMAGE": "ghcr.io/a/b@sha256:" + "b" * 64,
           "BACKUP_ACK": "verified", "STAGING_HEALTH_URL": "https://example.test/api/v1/ready",
           "STAGING_CA_FILE": str(cert), "STAGING_CLIENT_CERT_FILE": str(cert),
           "STAGING_CLIENT_KEY_FILE": str(cert), "FIXSNAP_DEPLOY_ROOT": str(root)}
    result = subprocess.run(["bash", str(SCRIPT)], cwd=BACKEND.parent, env=env,
                            capture_output=True, text=True, timeout=15, check=False)
    assert result.returncode == int(fail_migration), result.stderr
    commands = log.read_text(encoding="utf-8").splitlines()
    migrations = [i for i, line in enumerate(commands) if " run --rm --no-deps migrate" in line]
    starts = [i for i, line in enumerate(commands) if "--force-recreate" in line]
    assert len(migrations) == 1
    assert not any("down" in line or "downgrade" in line for line in commands)
    if fail_migration:
        assert not starts
        assert not (root / "state/release").exists()
    else:
        assert len(starts) == 1 and migrations[0] < starts[0]
        assert (root / "state/release").read_text().strip() == "a" * 40
