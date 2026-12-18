"""Проверка локального Compose-стенда через HTTPS и терминал оператора."""

import argparse
import getpass
import ssl
import subprocess
import time
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import httpx

from tests.media.helpers import jpeg

STACK = [
    "docker", "compose", "--project-name", "fixsnap-staging",
    "--env-file", ".env.staging", "-f", "compose.staging.yaml",
]


def compose(*args: str) -> None:
    subprocess.run([*STACK, *args], check=True)


def request(client, method, path, *, token=None, expected=200, **kwargs):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = client.request(method, path, headers=headers, **kwargs)
    if response.status_code != expected:
        raise RuntimeError(f"{method} {path}: HTTP {response.status_code}, ожидался {expected}")
    return response


def otp(alias):
    print(f"В другом терминале выполните: docker @stack exec api python -m "
          f"app.scripts.test_otp read --alias {alias}", flush=True)
    return getpass.getpass(f"Код {alias}: ")


def login(client, alias, phone):
    auth = "auth/sms"
    issued = request(client, "POST", f"{auth}/challenges", expected=201, json={"phone": phone})
    return request(client, "POST", f"{auth}/verify", json={
        "challenge_id": issued.json()["challenge_id"], "code": otp(alias),
    }).json()["access_token"]


def prepare_act(client, owner, tenant, tenant_phone):
    created = request(client, "POST", "properties", token=owner, expected=201, json={
        "city": "Тестовый город", "address_line": f"Тестовый адрес {uuid4().hex[:8]}",
        "timezone": "Europe/Moscow",
    }).json()
    contract = f"contracts/{created['contract_id']}"
    request(client, "PATCH", contract, token=owner, json={
        "starts_on": "2026-01-01", "ends_on": "2027-01-01", "deposit_minor": 0,
    })
    invitation = request(client, "POST", f"{contract}/invitations", token=owner, expected=201,
                         json={"recipient_phone": tenant_phone}).json()
    request(client, "POST", "invitations/accept", token=tenant, json={"token": invitation["token"]})

    inventory = f"{contract}/inventory"
    room = request(client, "POST", f"{inventory}/rooms", token=owner, expected=201, json={
        "expected_revision": created["inventory_revision"], "name": "Кухня",
    }).json()
    room_path = f"{inventory}/rooms/{room['room']['id']}"
    item = request(client, "POST", f"{room_path}/items", token=owner, expected=201, json={
        "expected_revision": room["inventory_revision"], "name": "Стол", "condition": "GOOD",
    }).json()
    source = jpeg()
    upload = request(
        client, "POST", f"{room_path}/photos", token=owner, expected=201,
        files={"file": ("room.jpg", source, "image/jpeg")},
        data={
            "client_upload_id": str(uuid4()), "source": "CAMERA",
            "expected_revision": str(item["inventory_revision"]),
        },
    ).json()
    photo = f"media/{upload['photo']['id']}/content"
    if request(client, "GET", photo, token=owner).content != source:
        raise RuntimeError("Оригинал фотографии изменился")

    review = f"{inventory}/review"
    submitted = request(client, "POST", f"{review}/submit", token=owner, expected=201,
                        json={"expected_revision": upload["inventory_revision"]}).json()
    review_id = submitted["review_id"]
    item_id = item["item"]["id"]
    confirmed = request(client, "POST", f"{review}/items/{item_id}/confirm", token=tenant, json={
        "review_id": review_id, "expected_revision": submitted["inventory_revision"],
    }).json()
    act = request(client, "POST", f"{contract}/acts/move-in/prepare", token=owner, json={
        "review_id": review_id, "expected_revision": confirmed["inventory_revision"],
    }).json()["act"]
    return contract, act, photo, source


def sign(client, contract, act, token, alias):
    path = f"{contract}/acts/{act['id']}"
    body = {"expected_sha256": act["sha256"]}
    challenge = request(client, "POST", f"{path}/signature-challenges",
                        token=token, expected=201, json=body).json()
    request(client, "POST", f"{path}/sign", token=token, json={
        **body, "challenge_id": challenge["challenge_id"], "code": otp(alias), "accepted": True,
    })


def wait_for_api(client):
    for _ in range(30):
        try:
            if client.get("ready").status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(1)
    raise RuntimeError("API не стал готов после запуска")


def wait_for_document(client, path, owner):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        document = request(client, "GET", path, token=owner).json()
        if document["state"] == "READY":
            return document["pdf_sha256"]
        if document["state"] == "FAILED":
            raise RuntimeError("Документ в состоянии FAILED. Проверьте очередь.")
        time.sleep(2)
    raise RuntimeError("Документ не перешёл в READY")


def verify_files(client, owner, tenant, outsider, contract, photo, source, pdf, digest):
    for token in (owner, tenant):
        request(client, "GET", contract, token=token)
        image = request(client, "GET", photo, token=token)
        document = request(client, "GET", pdf, token=token)
        if (
            image.content != source
            or sha256(document.content).hexdigest() != digest
            or "no-store" not in document.headers.get("Cache-Control", "")
            or "attachment" not in document.headers.get("Content-Disposition", "")
        ):
            raise RuntimeError("Проверьте байты и приватные заголовки файлов")
    for path in (contract, photo, pdf):
        request(client, "GET", path, token=outsider, expected=404)


def smoke(client, args):
    wait_for_api(client)
    owner = login(client, "owner", args.owner_phone)
    tenant = login(client, "tenant", args.tenant_phone)
    outsider = login(client, "outsider", args.outsider_phone)
    for token, name in ((owner, "Тестовый Владелец"), (tenant, "Тестовый Арендатор")):
        request(client, "PATCH", "users/me", token=token, json={"full_name": name})
    contract, act, photo, source = prepare_act(client, owner, tenant, args.tenant_phone)
    sign(client, contract, act, owner, "owner")
    document_list = f"{contract}/documents?act_revision_id={act['id']}"
    compose("stop", "documents")
    try:
        sign(client, contract, act, tenant, "tenant")
        documents = request(client, "GET", document_list, token=owner).json()["items"]
        if len(documents) != 1 or documents[0]["state"] != "QUEUED":
            raise RuntimeError("После второй подписи ожидалась ровно одна задача QUEUED")
        path = f"{contract}/documents/{documents[0]['id']}"
        print("Очередь: QUEUED", flush=True)
    finally:
        compose("start", "documents")
    pdf = f"{path}/content"
    digest = wait_for_document(client, path, owner)
    print("Очередь: READY", flush=True)
    verify_files(client, owner, tenant, outsider, contract, photo, source, pdf, digest)

    compose("stop", "db")
    try:
        request(client, "GET", "health")
        request(client, "GET", "ready", expected=503)
    finally:
        compose("up", "-d", "--wait", "db")

    compose("down")
    compose("up", "-d", "--wait", "api", "documents", "proxy")
    wait_for_api(client)
    verify_files(client, owner, tenant, outsider, contract, photo, source, pdf, digest)
    documents = request(client, "GET", document_list, token=owner).json()["items"]
    if len(documents) != 1 or documents[0]["state"] != "READY":
        raise RuntimeError("Состояние очереди изменилось при пересоздании контейнеров")
    print("Фото, PDF, пользователи и права проверены после пересоздания контейнеров.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ca", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--owner-phone", default="+12025550101")
    parser.add_argument("--tenant-phone", default="+12025550102")
    parser.add_argument("--outsider-phone", default="+12025550103")
    args = parser.parse_args()
    trust = ssl.create_default_context(cafile=str(args.ca))
    with httpx.Client(
        base_url=f"https://127.0.0.1:{args.port}/api/v1/", verify=trust, trust_env=False,
        timeout=15,
    ) as client:
        smoke(client, args)


if __name__ == "__main__":
    main()
