from app.core.exceptions import AppError, ConflictError, NotFoundError


class InvalidInvitationError(NotFoundError):
    code = "INVALID_INVITATION"
    default_message = "Приглашение недействительно"


class InvitationExpiredError(AppError):
    status_code = 410
    code = "INVITATION_EXPIRED"
    default_message = "Приглашение устарело"


class InvitationAlreadyExistsError(ConflictError):
    code = "INVITATION_ALREADY_EXISTS"
    default_message = "У договора уже есть действующее приглашение"


class TenantAlreadyExistsError(ConflictError):
    code = "TENANT_ALREADY_EXISTS"
    default_message = "У договора уже есть арендатор"


class InvitationAlreadyAcceptedError(ConflictError):
    code = "INVITATION_ALREADY_ACCEPTED"
    default_message = "Приглашение уже принято"
