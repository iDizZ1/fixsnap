from enum import StrEnum


class PhotoSource(StrEnum):
    CAMERA = "CAMERA"
    GALLERY = "GALLERY"


class TargetKind(StrEnum):
    ROOM = "ROOM"
    ITEM = "ITEM"


class UploadContext(StrEnum):
    INSPECTION = "INSPECTION"
    MAINT_BEFORE = "MAINT_BEFORE"
    MAINT_AFTER = "MAINT_AFTER"
    ORIGINAL = "ORIGINAL"
    REVIEW_DISPUTE = "REVIEW_DISPUTE"
    REVIEW_ADDITION = "REVIEW_ADDITION"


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
