"""Проверка API из контейнера; не требует curl и не выводит URL/секреты."""

import json
from urllib.request import ProxyHandler, Request, build_opener

from app.core.deployment import DeploymentSettings


def main() -> int:
    try:
        request = Request("http://127.0.0.1:8000/api/v1/ready",
                          headers={"Host": DeploymentSettings().host})
        with build_opener(ProxyHandler({})).open(request, timeout=4) as response:
            payload = json.load(response)
            return 0 if response.status == 200 and payload["status"] == "ok" else 1
    except Exception:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
