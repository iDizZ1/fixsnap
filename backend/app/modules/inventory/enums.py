from enum import StrEnum


class InventoryStatus(StrEnum):
    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    LOCKED = "LOCKED"


class ItemCondition(StrEnum):
    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD"
    WORN = "WORN"
    DAMAGED = "DAMAGED"
    NOT_WORKING = "NOT_WORKING"
    MISSING = "MISSING"
