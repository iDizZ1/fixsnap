from app.core.exceptions import ConflictError


class SubmissionBlockedError(ConflictError):
    code = "INVENTORY_NOT_READY_FOR_REVIEW"
    default_message = "Опись не готова к отправке на проверку"


class RoundConflictError(ConflictError):
    code = "REVIEW_ROUND_CONFLICT"
    default_message = "Раунд согласования больше не действует"


class ItemAlreadyDecidedError(ConflictError):
    code = "REVIEW_ITEM_ALREADY_DECIDED"
    default_message = "Текущее решение по предмету не допускает эту команду"


class RoomHasDisputesError(ConflictError):
    code = "REVIEW_ROOM_HAS_DISPUTES"
    default_message = "В комнате остались открытые споры"
