from enum import StrEnum


class ChallengePurpose(StrEnum):
    LOGIN = "LOGIN"


class DeliveryChannel(StrEnum):
    SMS = "SMS"
    TELEGRAM = "TELEGRAM"


class DeliveryStatus(StrEnum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"


class RateLimitScope(StrEnum):
    SEND_PHONE = "SEND_PHONE"
    SEND_IP = "SEND_IP"
    VERIFY_PHONE = "VERIFY_PHONE"
    VERIFY_IP = "VERIFY_IP"
