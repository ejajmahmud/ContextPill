from pathlib import Path
from zipfile import ZipFile

from contextpill.exporters import export_package
from contextpill.models import ContextPill, Message


def test_export_package(tmp_path: Path):
    pill = ContextPill("Homepage amendments", "Client group", [Message("Client", "2026-12-10T10:14:00+06:00", "Change CTA")])
    package = export_package(pill, tmp_path)
    assert (package / "Homepage amendments.docx").is_file()
    assert (package / "Homepage amendments.md").is_file()
    assert (package / "Homepage amendments.json").is_file()
    assert (package / "manifest.json").is_file()
    with ZipFile(package / "Homepage amendments.docx") as archive:
        assert "word/document.xml" in archive.namelist()


def test_raw_markdown_remains_default(tmp_path: Path):
    from contextpill.exporters import export_markdown

    pill = ContextPill("Homepage", "Client group", [Message("Client", "2026-12-10T10:14:00+06:00", "Change CTA")],
                       created_at="2026-12-10T11:00:00+06:00", timezone="Asia/Dhaka", notes="Keep original.")
    output = tmp_path / "raw.md"
    export_markdown(pill, output, tmp_path / "assets")
    assert output.read_text(encoding="utf-8") == (
        "# Homepage\n\n- **Project:** —\n- **Conversation:** Client group\n"
        "- **Generated:** 2026-12-10T11:00:00+06:00\n- **Timezone:** Asia/Dhaka\n\n"
        "## Source transcript\n\n### Client — 10 Dec 2026 · 10:14 AM\n\n"
        "Change CTA\n\n## Notes\n\nKeep original.\n"
    )


def test_all_markdown_presets_include_source_context(tmp_path: Path):
    from PIL import Image
    from contextpill.models import Attachment
    import json

    screenshot = tmp_path / "feedback.png"
    Image.new("RGB", (20, 20), "white").save(screenshot)
    pill = ContextPill("Homepage", "Client group", [
        Message("Client", "2026-12-10T10:14:00+06:00", "The button overlaps the heading.\nUse more spacing.",
                attachments=[Attachment(str(screenshot), caption="Screenshot")]),
        Message("Client", "2026-12-10T10:15:00+06:00", "Excluded from Markdown", included=False),
        Message("Client", "2026-12-10T10:16:00+06:00", "", attachments=[
            Attachment("", kind="image", caption="Missing original")
        ]),
    ], notes="Review before publishing.")
    original = pill.to_json()
    cases = {
        "Bug report": ["## Reproduction notes", "## Expected behavior", "## Actual behavior",
                       "## Source transcript"],
        "Feature spec / amendments": ["## Requested changes", "- [ ] The button overlaps the heading.\n  Use more spacing.",
                                      "- [ ] *(attachment)*"],
        "Design QA": ["## Design QA", "## Visual feedback and references"],
    }
    for template, expected in cases.items():
        package = export_package(pill, tmp_path / template.replace("/", "-"), markdown_template=template)
        text = (package / "Homepage.md").read_text(encoding="utf-8")
        for heading in expected:
            assert heading in text
        if template != "Feature spec / amendments":
            assert "The button overlaps the heading.\nUse more spacing." in text
        assert "![Screenshot](assets/001-01-feedback.png)" in text
        assert "Missing original" in text
        assert "Review before publishing." in text
        assert "Excluded from Markdown" not in text
        assert (package / "assets/001-01-feedback.png").read_bytes() == screenshot.read_bytes()
        assert (package / "Homepage.json").read_text(encoding="utf-8") == original
        manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
        assert manifest["messages"] == 2
        assert manifest["attachments"] == 2
        assert (package / "Homepage.docx").is_file()
        assert pill.to_json() == original


def test_unknown_template_rejected_before_creating_package(tmp_path: Path):
    import pytest

    pill = ContextPill("Homepage", "Client group", [Message("Client", "", "Feedback")])
    with pytest.raises(ValueError, match="Unknown Markdown template"):
        export_package(pill, tmp_path, markdown_template="unknown")
    assert not (tmp_path / "Homepage").exists()


def test_review_export_uses_selected_markdown_template(tmp_path: Path, monkeypatch):
    from types import SimpleNamespace
    from contextpill import app

    pill = ContextPill("Homepage", "Client group", [Message("Client", "", "Feedback")])
    review = SimpleNamespace(
        pill=pill,
        markdown_template_var=SimpleNamespace(get=lambda: "Design QA"),
        _sync_details=lambda: None,
        status=SimpleNamespace(configure=lambda **kwargs: None),
    )
    monkeypatch.setattr(app.filedialog, "askdirectory", lambda **kwargs: str(tmp_path))
    monkeypatch.setattr(app.messagebox, "askyesno", lambda *args: False)

    def fail_export(*args):
        raise AssertionError(args)

    monkeypatch.setattr(app.messagebox, "showerror", fail_export)
    app.ContextPillApp.export(review)
    assert "## Design QA" in (tmp_path / "Homepage/Homepage.md").read_text(encoding="utf-8")
