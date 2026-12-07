from enum import StrEnum


class InvitationStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class InvitationRateScope(StrEnum):
    ISSUE_USER = "ISSUE_USER"
    ISSUE_CONTRACT = "ISSUE_CONTRACT"
    REDEEM_USER = "REDEEM_USER"
    REDEEM_PHONE = "REDEEM_PHONE"
    REDEEM_IP = "REDEEM_IP"
