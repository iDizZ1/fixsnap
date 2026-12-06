from enum import StrEnum


class ContractRole(StrEnum):
    OWNER = "OWNER"
    TENANT = "TENANT"


class ContractStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    CHECKOUT = "CHECKOUT"
    ARCHIVED = "ARCHIVED"
    CANCELLED = "CANCELLED"
