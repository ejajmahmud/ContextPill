from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
import shutil

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from .models import ContextPill, Message


def safe_name(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", value).strip(" .")
    return value[:100] or "context-pill"


def _shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def _set_cell_margin(cell, top=100, start=140, bottom=100, end=140) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for name, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)


def _format_time(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.strftime("%d %b %Y · %I:%M %p")
    except (ValueError, TypeError):
        return value or "Time unavailable"


def export_docx(pill: ContextPill, path: Path) -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.72)
    section.right_margin = Inches(0.72)
    styles = document.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(10.5)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(pill.title)
    run.bold = True
    run.font.size = Pt(24)
    run.font.color.rgb = RGBColor(27, 94, 74)
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run(pill.project or pill.conversation).bold = True
    subtitle.add_run(f"\n{pill.conversation} · {len(pill.included_messages())} messages")

    meta = document.add_table(rows=0, cols=2)
    meta.autofit = True
    for label, value in (("Conversation", pill.conversation), ("Generated", _format_time(pill.created_at)),
                         ("Timezone", pill.timezone), ("Source", pill.source_app)):
        cells = meta.add_row().cells
        cells[0].text, cells[1].text = label, value
        cells[0].paragraphs[0].runs[0].bold = True
        _shade(cells[0], "E7F4EF")
    document.add_paragraph()

    for index, message in enumerate(pill.included_messages(), 1):
        table = document.add_table(rows=1, cols=1)
        cell = table.cell(0, 0)
        _set_cell_margin(cell)
        _shade(cell, "F2F8F5" if message.direction == "incoming" else "E9F2FF")
        header = cell.paragraphs[0]
        sender = header.add_run(message.sender or "Unknown")
        sender.bold = True
        sender.font.color.rgb = RGBColor(20, 93, 73) if message.direction == "incoming" else RGBColor(32, 83, 150)
        time_run = header.add_run(f"   {_format_time(message.timestamp)}")
        time_run.italic = True
        time_run.font.size = Pt(8.5)
        time_run.font.color.rgb = RGBColor(100, 110, 108)
        if message.text:
            body = cell.add_paragraph(message.text)
            body.paragraph_format.space_after = Pt(4)
        for attachment in message.attachments:
            if not attachment.exists:
                label = attachment.caption or attachment.kind.title()
                cell.add_paragraph(f"[{label} — visible in WhatsApp but original file was not available]")
                continue
            try:
                paragraph = cell.add_paragraph()
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.add_run().add_picture(attachment.path, width=Inches(5.9))
                if attachment.caption:
                    caption = cell.add_paragraph(attachment.caption)
                    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    caption.runs[0].italic = True
            except Exception:
                cell.add_paragraph(f"[{attachment.kind.title()} attachment: {Path(attachment.path).name}]")
        document.add_paragraph().paragraph_format.space_after = Pt(1)

    if pill.notes.strip():
        document.add_heading("Notes", level=1)
        document.add_paragraph(pill.notes.strip())
    footer = document.sections[0].footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Generated locally by ContextPill").font.size = Pt(8)
    path.parent.mkdir(parents=True, exist_ok=True)
    document.save(path)


# Keep the guidance as editable Markdown rather than guessing requirements from
# the conversation. The source messages and their attachments are preserved.
_MARKDOWN_SECTIONS = {
    "Raw transcript": ("## Source transcript", ""),
    "Bug report": (
        "## Reproduction notes", "", "*(Add steps and environment from the source transcript.)*", "",
        "## Expected behavior", "", "*(Describe the expected result.)*", "",
        "## Actual behavior", "", "*(Describe the observed result.)*", "",
        "## Source transcript", "",
    ),
    "Feature spec / amendments": (
        "## Requested changes", "",
        "Review each included message as a potential change. Edit the checklist before implementation.", "",
    ),
    "Design QA": (
        "## Design QA", "",
        "Review the visual feedback below against each attached reference. Add acceptance criteria as needed.", "",
        "## Visual feedback and references", "",
    ),
}
MARKDOWN_TEMPLATES = tuple(_MARKDOWN_SECTIONS)


def _markdown_sections(markdown_template: str) -> tuple[str, ...]:
    try:
        return _MARKDOWN_SECTIONS[markdown_template]
    except KeyError:
        raise ValueError(f"Unknown Markdown template: {markdown_template}") from None


def export_markdown(pill: ContextPill, path: Path, assets_dir: Path, *,
                    markdown_template: str = "Raw transcript") -> None:
    lines = [f"# {pill.title}", "", f"- **Project:** {pill.project or '—'}",
             f"- **Conversation:** {pill.conversation}", f"- **Generated:** {pill.created_at}",
             f"- **Timezone:** {pill.timezone}", ""]
    lines.extend(_markdown_sections(markdown_template))
    assets_dir.mkdir(parents=True, exist_ok=True)
    for index, message in enumerate(pill.included_messages(), 1):
        lines.extend([f"### {message.sender} — {_format_time(message.timestamp)}", ""])
        text = message.text or "*(attachment)*"
        if markdown_template == "Feature spec / amendments":
            # Keep the original wording under its sender and timestamp; the
            # user decides whether each unchecked item is a requirement.
            text = "- [ ] " + text.replace("\n", "\n  ")
        lines.extend([text, ""])
        for attachment_index, attachment in enumerate(message.attachments, 1):
            source = Path(attachment.path)
            if source.is_file():
                target = assets_dir / f"{index:03d}-{attachment_index:02d}-{safe_name(source.name)}"
                shutil.copy2(source, target)
                if attachment.kind in {"image", "sticker", "gif"} or source.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}:
                    lines.extend([f"![{attachment.caption or source.name}](assets/{target.name})", ""])
                else:
                    lines.extend([f"[{attachment.caption or source.name}](assets/{target.name})", ""])
            else:
                lines.extend([f"- **{attachment.kind.title()} attachment:** {attachment.caption or 'Visible in WhatsApp; original unavailable'}", ""])
    if pill.notes.strip():
        lines.extend(["## Notes", "", pill.notes.strip(), ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def export_package(pill: ContextPill, directory: Path, *,
                   markdown_template: str = "Raw transcript") -> Path:
    _markdown_sections(markdown_template)  # Reject invalid choices before writing files.
    package = directory / safe_name(pill.title)
    package.mkdir(parents=True, exist_ok=True)
    stem = safe_name(pill.title)
    export_docx(pill, package / f"{stem}.docx")
    export_markdown(pill, package / f"{stem}.md", package / "assets", markdown_template=markdown_template)
    (package / f"{stem}.json").write_text(pill.to_json(), encoding="utf-8")
    manifest = {
        "messages": len(pill.included_messages()),
        "attachments": sum(len(message.attachments) for message in pill.included_messages()),
        "original_or_captured_files": sum(attachment.exists for message in pill.included_messages() for attachment in message.attachments),
        "metadata_only_attachments": sum(not attachment.exists for message in pill.included_messages() for attachment in message.attachments),
    }
    (package / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return package

