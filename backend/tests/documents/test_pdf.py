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
