"""Общие для карточки и команд правила переходов."""

from dataclasses import dataclass

from app.modules.contracts.enums import ContractRole, ContractStatus
from app.modules.inventory.schemas import MAX_REVISION
from app.modules.maintenance.config import MaintenanceSettings
from app.modules.maintenance.enums import (
    Action,
    MaintenanceStatus,
    OwnerResponse,
    RepairOption,
)


@dataclass(frozen=True)
class Choices:
    actions: tuple[Action, ...] = ()
    options: tuple[RepairOption, ...] = ()
    responses: tuple[OwnerResponse, ...] = ()


def choices(
    role: ContractRole, lifecycle: ContractStatus, status: MaintenanceStatus,
    author: bool, urgent: bool, option: RepairOption | None, version: int,
    before: int, after: int, settings: MaintenanceSettings,
) -> Choices:
    tenant = author and role == ContractRole.TENANT
    draft = status == MaintenanceStatus.DRAFT
    if version >= MAX_REVISION:
        return Choices()
    if lifecycle in (ContractStatus.CHECKOUT, ContractStatus.ARCHIVED):
        return Choices((Action.CANCEL,)) if draft and tenant else Choices()
    if lifecycle != ContractStatus.ACTIVE:
        return Choices()
    options = (RepairOption.NOTIFY_OWNER,) if urgent else tuple(RepairOption)
    if draft and tenant:
        actions = [Action.EDIT_DRAFT, Action.CANCEL]
        if before < settings.before_max_photos:
            actions.append(Action.ADD_BEFORE)
        if before:
            actions.append(Action.REMOVE_BEFORE)
            if before <= settings.before_max_photos:
                actions.append(Action.SUBMIT)
        return Choices(tuple(actions), options if Action.SUBMIT in actions else ())
    if status == MaintenanceStatus.OPEN:
        if role == ContractRole.OWNER and option == RepairOption.NOTIFY_OWNER:
            responses = tuple(
                value for value in OwnerResponse
                if not urgent or value != OwnerResponse.SELF_REPAIR_COMPENSATED
            )
            return Choices((Action.COMMENT, Action.RESPOND), responses=responses)
        alternatives = tuple(value for value in options if value != option)
        if tenant and alternatives:
            return Choices((Action.COMMENT, Action.CHOOSE_OPTION), alternatives)
        return Choices((Action.COMMENT,))
    if status == MaintenanceStatus.IN_PROGRESS:
        actions = [Action.COMMENT]
        if after < settings.after_max_photos:
            actions.append(Action.ADD_AFTER)
        if 0 < after <= settings.after_max_photos:
            actions.append(Action.RESOLVE)
        return Choices(tuple(actions))
    if status == MaintenanceStatus.RESOLVED:
        return Choices((Action.COMMENT, Action.CLOSE))
    return Choices()
