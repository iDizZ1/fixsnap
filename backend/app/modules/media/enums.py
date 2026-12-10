from enum import StrEnum


class PhotoSource(StrEnum):
    CAMERA = "CAMERA"
    GALLERY = "GALLERY"


class TargetKind(StrEnum):
    ROOM = "ROOM"
    ITEM = "ITEM"


class UploadState(StrEnum):
    PENDING = "PENDING"
    READY = "READY"
    CLEANUP_PENDING = "CLEANUP_PENDING"
    DELETED = "DELETED"


class WriteOutcome(StrEnum):
    UNCONFIRMED = "UNCONFIRMED"
    CONFIRMED = "CONFIRMED"
    UNKNOWN = "UNKNOWN"
    REJECTED = "REJECTED"
    KEY_CONFLICT = "KEY_CONFLICT"
