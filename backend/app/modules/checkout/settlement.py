from app.core.exceptions import BusinessValidationError
from app.modules.inventory.schemas import MAX_REVISION


def calculate_deposit_refund(deposit_minor, findings):
    """Актуальные требования в копейках. Спор не уменьшает возврат."""
    agreed = disputed = pending = counter = 0
    if type(deposit_minor) is not int or not 0 <= deposit_minor <= MAX_REVISION:
        raise BusinessValidationError("Некорректный депозит")
    for finding in findings:
        if finding.state in ("SUPERSEDED", "PENDING_OWNER"):
            continue
        amount = finding.owner_position["deduction_minor"]
        if type(amount) is not int or amount < 0:
            raise BusinessValidationError("Некорректная сумма")
        counter += (finding.tenant_position or {}).get("proposed_minor", 0)
        if finding.state == "AGREED":
            agreed += amount
        elif finding.state == "DISAGREEMENT":
            disputed += amount
        else:
            pending += amount
    total = agreed + disputed + pending
    if max(total, counter) > MAX_REVISION:
        raise BusinessValidationError("Превышена допустимая сумма")
    applied = min(agreed, deposit_minor)
    return dict(currency="RUB", deposit_minor=deposit_minor, owner_claim_minor=total,
                agreed_claim_minor=agreed, disputed_claim_minor=disputed,
                pending_claim_minor=pending, applied_deduction_minor=applied,
                refund_minor=deposit_minor - applied, agreed_excess_minor=agreed - applied)
