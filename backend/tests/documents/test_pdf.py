from pypdf import PdfReader

from app.modules.documents.rendering import render_pdf


def test_immutable_pdf(tmp_path):
    data = dict(kind="MOVE_IN", property=dict(timezone="Europe/Moscow", city="Орёл"),
                contract=dict(deposit_minor=12345), participants=[],
                review=dict(items=[], rooms_snapshot=[dict(room_id="1", name="Кухня")]),
                consent_text="<a> & " + "Длинный текст " * 500)
    meta = dict(contract_id="1", revision_number=2, act_revision_id="3",
                signed_at="2026-01-01T00:00:00Z", issued_at="2026-01-01T00:01:00Z",
                signatures=[], document_id="4", template_version="move-in-v1",
                source_snapshot_sha256="a" * 64)
    path = tmp_path / "act.pdf"
    pages = render_pdf(data, meta, [], path)
    raw = path.read_bytes()
    reader = PdfReader(path)
    assert pages == len(reader.pages) > 1
    content = "".join(p.extract_text() for p in reader.pages)
    for word in ("Кухня", "123.45", "Орёл", "<a> &", "+03:00"):
        assert word in content
    render_pdf(data, meta, [], path)
    assert raw == path.read_bytes()


def test_dispute_and_settlement(tmp_path):
    filename = tmp_path / "checkout.pdf"
    meta = dict(contract_id="1", revision_number=1, act_revision_id="2",
                signed_at="2026-12-17T09:00:00Z", issued_at="2026-12-17T09:10:00Z",
                signatures=[], document_id="3", template_version="move-out-v1",
                source_snapshot_sha256="a" * 64)
    finding = dict(state="DISAGREEMENT",
                   tenant_position=dict(comment="Обычный износ", proposed_minor=0),
                   owner_position=dict(comment="Скол на двери", deduction_minor=123456))
    pair = dict(target_snapshot=dict(room=dict(name="Кухня")), findings=[finding],
                reference_photo=None)
    data = dict(kind="MOVE_OUT", property=dict(timezone="Europe/Moscow"), participants=[],
                contract=dict(deposit_minor=500000), has_disagreements=True, pairs=[pair],
                move_in_revision_id="4", move_in_sha256="b" * 64, settlement_policy_version=1,
                checkout=dict(original_ends_on="2027-01-01", planned_checkout_on="2026-12-17"),
                settlement=dict(disputed_claim_minor=123456, refund_minor=500000),
                consent_text='<img src="file:///private"/> & <link>текст</link>')
    render_pdf(data, meta, [], filename)
    pdf = PdfReader(filename)
    text = " ".join(" ".join(page.extract_text().split()) for page in pdf.pages)
    for word in ("Подписан с разногласиями", "Скол на двери", "Обычный износ",
                 "Спорные требования — 1234.56", "Расчётный возврат — 5000.00", "<img"):
        assert word in text
    assert not any(page.get("/Annots") for page in pdf.pages)
