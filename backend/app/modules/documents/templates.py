from hashlib import sha256

FONT_SHA = "797e35f7f5d6020a5c6ea13b42ecd668bcfb3bbc4baa0e74773527e5b6cb3174"


def fingerprint(version):
    return sha256(
        f"{version}|ru-RU|renderer-1|{FONT_SHA}|ReportLab5.1.0|Pillow12.3.0".encode()
    ).hexdigest()


TEMPLATES = {
    "move-in-v1": ("MOVE_IN", fingerprint("move-in-v1")),
    "move-out-v1": ("MOVE_OUT", fingerprint("move-out-v1")),
}
