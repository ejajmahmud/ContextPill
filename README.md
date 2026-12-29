# ContextPill

> Local-first Windows companion that turns WhatsApp Desktop client messages into a polished `.docx` transcript and an agent-friendly Markdown/JSON package.

![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)

---

## Why ContextPill?

Client feedback in WhatsApp is messy: scattered messages, screenshots, voice notes, and buried requirements. **ContextPill** captures the exact range you need, lets you review and curate it, and exports a clean, self-contained package ready for both **human stakeholders** (`.docx`) and **AI coding agents** (Markdown + normalized JSON).

All processing happens **100% locally**—no database decryption, no WhatsApp server access, and no cloud uploads.

---

## Features

| Feature | Description |
| --- | --- |
| **Companion Capture Action** | Right-click the oldest required message in WhatsApp Desktop and click the adjacent **Make context pill** overlay. |
| **Smart Range Scrolling & Deduplication** | Scrolls from the selected message to the latest rendered message and deduplicates using SHA-256 content hashes. |
| **Import / Paste Fallback** | Paste WhatsApp `.txt` exports or raw lines when a WhatsApp build exposes limited Accessibility metadata. |
| **Review & Curate UI** | Inspect, edit, exclude individual messages, and attach extra images before exporting. |
| **Multi-Format Export** | Generates a styled `.docx` transcript (embedded images + metadata table), agent-ready Markdown, normalized JSON, and an `assets/` folder. |
| **Typed Attachment Records** | Captures visible images, stickers, video thumbnails, and document cards; preserves audio, voice notes, contacts, locations, polls, and links as typed records. |
| **System Tray & Autostart** | Runs quietly in the Windows notification area with optional **Start with Windows** toggle in Settings. |
| **Standalone Windows Build** | Packages cleanly into `dist\ContextPill\ContextPill.exe` via PyInstaller (`build.ps1`). |

---

## Architecture

```mermaid
flowchart LR
    A[WhatsApp Desktop] -->|UI Automation / Overlay| B[capture.py]
    C[.txt Export / Paste] --> D[parser.py]
    B --> E[models.py\nContextPill / Message / Attachment]
    D --> E
    E --> F[app.py\nReview UI + System Tray]
    F --> G[exporters.py]
    G --> H[transcript.docx]
    G --> I[context.md]
    G --> J[context.json]
    G --> K[assets/]
```

### Project Layout

```text
ContextPill/
├── contextpill/
│   ├── __init__.py
│   ├── app.py          # Desktop UI, system tray, and workflows
│   ├── capture.py      # Windows UI Automation & companion capture overlay
│   ├── exporters.py    # DOCX, Markdown, JSON, and assets bundle exporters
│   ├── models.py       # Dataclasses: ContextPill, Message, Attachment
│   ├── parser.py       # WhatsApp .txt export & clipboard line parser
│   └── settings.py     # Persistent settings & Windows startup helper
├── tests/
│   ├── test_export.py  # Export bundle & formatting tests
│   └── test_parser.py  # Parser unit tests
├── build.ps1           # PyInstaller build script
├── ContextPill.spec    # PyInstaller spec file
├── requirements.txt    # Python dependencies
├── run_contextpill.py  # Entry point
├── ROADMAP.md          # Project plan & milestones
└── CONTRIBUTING.md     # Guide for contributors
```

---

## Quick Start

### 1. Install dependencies

```powershell
git clone https://github.com/ejajmahmud/ContextPill.git
cd ContextPill
pip install -r requirements.txt
```

### 2. Run ContextPill

```powershell
python run_contextpill.py
```

1. Keep ContextPill running and open the relevant conversation in **WhatsApp Desktop**.
2. Right-click the oldest required message and choose the adjacent **Make context pill** action.
3. ContextPill scrolls from that message to the latest rendered message and deduplicates the range.
4. Review, edit, exclude messages, or attach images.
5. Choose a **Markdown template** in the Document section, then click **Export package**.

The default **Raw transcript** keeps the original format. Choose **Bug report**
for editable reproduction, expected and actual result sections; **Feature spec / amendments**
for a review checklist using the source messages; or **Design QA** for visual
feedback grouped with its message attachments. The presets preserve the included
messages and notes without inferring requirements. The selection only changes
the Markdown file, not the DOCX or JSON.

### Import / Paste Fallback

When the current WhatsApp build does not expose full message metadata through Windows Accessibility, use **Import / paste chat**. It accepts WhatsApp `.txt` exports and lines such as:

```text
[10:14 AM] Client name: Please reduce the space above the title.
```

---

## Output Package

Each export creates a self-contained folder containing:

- A formatted `.docx` transcript with a metadata table and embedded images
- A Markdown summary tailored for **Codex** or **Claude Code**
- A normalized `.json` payload (`ContextPill` schema)
- An `assets/` directory containing copied image attachments

---

## Testing

```powershell
python -m pytest -q
```

## Build the Windows Executable

```powershell
.\build.ps1
```

The standalone executable is written to:

```text
dist\ContextPill\ContextPill.exe
```

---

## Privacy & Current Capture Boundary

- **100% local:** ContextPill never decrypts WhatsApp databases, accesses WhatsApp servers, or uploads conversations.
- **Companion overlay:** The adjacent action is a secure companion overlay rather than a modification of WhatsApp's private context menu.
- **UI Automation limits:** Text and attachment metadata depend on what the installed WhatsApp build exposes through Windows UI Automation. Original binary downloads remain subject to WhatsApp's visible download controls.

---

## Roadmap

See [ROADMAP.md](ROADMAP.md) for planned features, milestones, and contributor-friendly tasks.

## Contributing

Developers are welcome to contribute! If you have a better idea, suggestions for more features, proposals for a different tech stack, or improvements of any kind, feel free to open an issue or submit a pull request. Please read [CONTRIBUTING.md](CONTRIBUTING.md) before getting started.

## License

Licensed under the [MIT License](LICENSE).
