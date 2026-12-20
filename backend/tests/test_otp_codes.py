from app.modules.auth.otp_codes import select_random_code


def test_random_code_retries_previous_value():
    candidates = iter(("000123", "000123", "000456"))
    assert select_random_code(lambda: next(candidates), lambda value: value == "000123") == "000456"


def test_random_code_without_previous_uses_first_value():
    assert select_random_code(lambda: "000012", lambda _: False) == "000012"
