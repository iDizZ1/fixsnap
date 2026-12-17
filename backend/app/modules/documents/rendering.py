"""Вёрстка акта из проверенных данных без сети и доступа к БД."""

from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from importlib.resources import files
from io import BytesIO
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate

from app.modules.documents.exceptions import GenerationError
from app.modules.documents.templates import FONT_SHA

LABELS = {
    "name": "Название", "category": "Категория", "condition": "Состояние",
    "comment": "Комментарий", "agreed_comment": "Согласованный комментарий",
    "review_status": "Согласование", "origin": "Источник", "tenant": "Позиция арендатора",
    "owner": "Ответ владельца", "baseline": "Исходное состояние", "result": "Результат",
    "proposed_changes": "Предложенные изменения", "decision": "Решение",
    "city": "Город", "address_line": "Адрес", "area_m2": "Площадь, м²",
    "residential_room_count": "Количество комнат", "timezone": "Часовой пояс",
    "starts_on": "Начало аренды", "ends_on": "Окончание аренды", "deposit_minor": "Депозит",
    "currency": "Валюта", "kind": "Тип", "item_id": "ID предмета", "room_id": "ID комнаты",
    "planned_checkout_on": "Плановая дата выезда", "original_ends_on": "Срок по договору",
    "agreed_claim_minor": "Согласованные требования", "disputed_claim_minor": "Спорные требования",
    "owner_claim_minor": "Требования владельца", "pending_claim_minor": "На рассмотрении",
    "refund_minor": "Расчётный возврат", "applied_deduction_minor": "Согласованное удержание",
    "agreed_excess_minor": "Превышение над депозитом", "owner_position": "Позиция владельца",
    "tenant_position": "Позиция арендатора", "findings": "Замечание", "history": "Обслуживание",
    "inspections": "Осмотр", "reference_photo": "До", "photo": "После",
    "target_snapshot": "На момент заезда", "disagreement_reason": "Причина разногласия",
    "tenant_review": "Оценка арендатора", "owner_review": "Оценка владельца",
    "state": "Статус", "observed_condition": "Состояние при осмотре",
    "classification": "Классификация", "reason": "Основание", "note": "Примечание",
    "observed_at": "Дата наблюдения", "occurred_at": "Дата", "evidence": "Доказательство",
    "deduction_minor": "Удержание", "history_ref": "Основание", "change_reason": "Изменение",
    "claim_minor": "Требование", "proposed_minor": "Предложение", "amount_minor": "Сумма",
    "current_photo": "Фото осмотра", "baseline_photo": "Исходное фото",
    "repairs": "Ремонт", "comparison_status": "Сравнение", "pair": "Ракурс",
    "sealed_at": "Зафиксировано", "status": "Статус", "item": "Предмет", "room": "Комната",
    "report_sha256": "SHA-256 отчёта", "angle_key": "Ракурс",
    "description": "Описание", "decided_at": "Дата решения", "photos": "Фото",
}
VALUES = {
    "CONFIRMED": "Подтверждено", "DISPUTED": "Оспорено", "DISAGREEMENT": "Разногласие",
    "EXISTING_ITEM": "Исходная опись", "TENANT_ADDITION": "Добавлено арендатором",
    "ACCEPT_CHANGE": "Принять изменение", "KEEP_AS_IS": "Оставить без изменений",
    "EXCELLENT": "Отличное", "GOOD": "Хорошее", "WORN": "Изношено",
    "DAMAGED": "Повреждено", "NOT_WORKING": "Не работает", "MISSING": "Отсутствует",
    "AGREE": "Согласие", "DISPUTE": "Возражение", "DAMAGE": "Повреждение",
    "WEAR": "Износ", "PREVIOUSLY_RESOLVED": "Ранее урегулировано",
    "FALSE_POSITIVE": "Не подтвердилось", "CHANGES_REVIEWED": "Изменения рассмотрены",
    "NOT_COMPARABLE": "Сравнение невозможно",
    "AGREED": "Согласовано", "NO_CHANGE": "Без изменений", "REFERENCE": "С исходным фото",
    "NO_BASELINE": "Без исходного фото", "CURRENT_ONLY": "Только текущее состояние",
    "CHANGES_FOUND": "Есть изменения", "MAINTENANCE": "Обслуживание",
}
ROLES = {"OWNER": "Владелец", "TENANT": "Арендатор"}


def load_font():
    resource = files(__package__).joinpath("fonts", "Roboto-Regular.ttf")
    if not resource.is_file():
        resource = files("font_roboto").joinpath("files", "Roboto-Regular.ttf")
    raw = resource.read_bytes()
    if sha256(raw).hexdigest() != FONT_SHA:
        raise GenerationError("FONT_MISMATCH")
    font = TTFont("Roboto", BytesIO(raw))
    pdfmetrics.registerFont(font)
    return font.face.charToGlyph


def render_pdf(data, manifest, assets, destination, max_pages=1000):
    glyphs = load_font()
    zone = ZoneInfo(data["property"]["timezone"])
    doc = SimpleDocTemplate(
        str(destination), pagesize=A4, invariant=1, title="FixSnap",
        leftMargin=44, rightMargin=44, topMargin=52, bottomMargin=50,
    )
    story = []

    def stamp(value):
        return datetime.fromisoformat(value).astimezone(zone).isoformat(timespec="seconds")

    def line(value, heading=False):
        style = ParagraphStyle(
            "Акт", fontName="Roboto", fontSize=14 if heading else 10,
            keepWithNext=heading, leading=20 if heading else 14, spaceBefore=10 if heading else 2,
            textColor="#135962" if heading else "#182A37", splitLongWords=True,
        )
        safe = "".join(c if c in " \n" or glyphs.get(ord(c)) else f"[U+{ord(c):04X}]"
                       for c in str(value))
        story.append(Paragraph(escape(safe).replace("\n", "<br/>"), style))

    photo_numbers = {p["id"]: i for i, (_, p, _) in enumerate(assets, 1)}

    def details(obj, prefix=""):
        if "sha256" in obj and "content_type" in obj:
            line(prefix.removesuffix(" · ") + f" — фото № {photo_numbers[obj['id']]}")
            if obj.get("capture_note"):
                line("Комментарий к фото — " + obj["capture_note"])
            return
        for key, value in sorted(obj.items()):
            if key.endswith("_id") or key in {
                "storage_key", "content_path", "room_snapshot", "sort_order", "id",
                "capture_generation", "generation", "has_photo", "capture_required",
                "version", "submission_number",
            }:
                continue
            label = prefix + LABELS.get(key, key)
            if isinstance(value, dict):
                details(value, label + " · ")
            elif isinstance(value, list):
                for i, element in enumerate(value, 1):
                    if isinstance(element, dict):
                        details(element, f"{label} {i} · ")
                    else:
                        line(f"{label} {i} — {element}")
            else:
                if value is None or value == "":
                    value = "Не указано"
                elif key.endswith("_minor"):
                    value = f"{Decimal(value) / 100:.2f} ₽"
                elif key.endswith("_at"):
                    value = stamp(value)
                elif isinstance(value, bool):
                    value = "Да" if value else "Нет"
                elif key in {"state", "status", "review_status", "origin", "condition",
                             "observed_condition", "decision", "kind", "result",
                             "comparison_status", "classification"}:
                    value = VALUES.get(value, value)
                line(f"{label} — {value}")

    line("Акт заезда" if data["kind"] == "MOVE_IN" else "Акт выезда", True)
    line(f"Договор {manifest['contract_id']} · Редакция № {manifest['revision_number']}")
    line(f"{manifest['act_revision_id']} · Подписан {stamp(manifest['signed_at'])}")
    line("Квартира и условия аренды", True)
    details(data["property"])
    details(data["contract"])
    people = {p["role"]: p for p in data["participants"]}
    for role, p in people.items():
        line(ROLES[role], True)
        line(" · ".join(p.get(k) or "Не указано" for k in ("full_name", "phone_e164", "email")))
    if data["kind"] == "MOVE_IN":
        review = data["review"]
        if any(item["review_status"] == "DISAGREEMENT" for item in review["items"]):
            line("Подписан с разногласиями", True)
        for room in review["rooms_snapshot"]:
            line("Комната · " + room["name"], True)
            details(room)
            for item in review["items"]:
                if item["room_id"] == room["room_id"]:
                    disputed = item["review_status"] == "DISAGREEMENT"
                    line("Разногласие" if disputed else "Предмет", True)
                    details(item)
    else:
        line("Основание · акт заезда", True)
        line(data["move_in_revision_id"])
        line(data["move_in_sha256"])
        details({key: data["checkout"][key]
                 for key in ("original_ends_on", "planned_checkout_on")})
        if data["has_disagreements"]:
            line("Подписан с разногласиями", True)
        for number, pair in enumerate(data["pairs"], 1):
            line(f"Сравнение {number} · {pair['target_snapshot']['room']['name']}", True)
            if not pair["reference_photo"]:
                line("Нет исходного снимка для сравнения")
            details(pair)
        line("Расчёт депозита", True)
        line(f"Версия правил {data['settlement_policy_version']}")
        details(data["settlement"])
        line("Расчётный возврат не подтверждает перевод средств. "
             "Превышение указано для информации и не устанавливает долг.")
    line("Подтверждение кодом в FixSnap", True)
    line(data["consent_text"])
    for s in manifest["signatures"]:
        role = s["role"]
        line(f"{ROLES[role]} · {people[role]['full_name']} · {stamp(s['signed_at'])}")
    line("Сведения о документе", True)
    line(f"ID {manifest['document_id']} · {manifest['template_version']}")
    line("Сформирован " + stamp(manifest["issued_at"]))
    line("SHA-256 редакции")
    line(manifest["source_snapshot_sha256"])
    for index, (path, p, labels) in enumerate(assets, 1):
        story.append(PageBreak())
        line(f"Фото № {index}", True)
        for label in dict.fromkeys(labels):
            line(label)
        line(p["id"])
        line("SHA-256 оригинала")
        line(p["sha256"])
        story.append(Image(str(path), width=470, height=550, kind="proportional", lazy=2))

    def footer(canvas, page):
        if page.page > max_pages:
            raise GenerationError("PAGE_LIMIT")
        canvas.setFont("Roboto", 9)
        canvas.drawString(50, 26, "FixSnap   /   " + manifest["template_version"])
        canvas.drawRightString(545, 26, str(page.page))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page
