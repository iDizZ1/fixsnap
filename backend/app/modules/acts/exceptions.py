from app.core.exceptions import BusinessValidationError, InvalidStateError


class ActNotReadyError(InvalidStateError):
    code = "ACT_NOT_READY"
    default_message = "Договор или опись не готовы к подписанию акта"


class ActRevisionConflictError(InvalidStateError):
    code = "ACT_REVISION_CONFLICT"
    default_message = "Редакция акта устарела. Получите актуальную редакцию"


class ActFrozenError(InvalidStateError):
    code = "ACT_FROZEN"
    default_message = "Акт уже имеет действующую подпись. Изменение описи запрещено"


class CurrentContractExistsError(InvalidStateError):
    code = "CURRENT_CONTRACT_EXISTS"
    default_message = "У квартиры уже есть действующий договор"


class InvalidSignatureCodeError(BusinessValidationError):
    code = "INVALID_SIGNATURE_CODE"
    default_message = "Код подписи недействителен или истёк"
