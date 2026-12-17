from hashlib import sha256


def fingerprint(version):
    return sha256(f"{version}|ru-RU|renderer-1|Roboto-0.0.1".encode()).hexdigest()


TEMPLATES = {"move-in-v1": ("MOVE_IN", fingerprint("move-in-v1"))}
