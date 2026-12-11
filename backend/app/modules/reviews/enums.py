from enum import StrEnum


class RoundState(StrEnum):
    OPEN = "OPEN"
    RETURNED = "RETURNED"


class ReviewStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    DISPUTED = "DISPUTED"
    DISAGREEMENT = "DISAGREEMENT"


class ReviewOrigin(StrEnum):
    EXISTING_ITEM = "EXISTING_ITEM"
    TENANT_ADDITION = "TENANT_ADDITION"


class Resolution(StrEnum):
    ACCEPT_CHANGE = "ACCEPT_CHANGE"
    KEEP_AS_IS = "KEEP_AS_IS"
