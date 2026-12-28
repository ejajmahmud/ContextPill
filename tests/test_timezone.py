from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace

from docx import Document

from contextpill import models, settings
from contextpill.app import ContextPillApp
from contextpill.exporters import export_package
from contextpill.models import ContextPill, Message


def test_defaults_to_local_system_timezone(monkeypatch):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls):
            return cls(2026, 12, 10, 10, tzinfo=timezone(timedelta(hours=-5), "TEST-05"))

        def astimezone(self):
            return self

    monkeypatch.setattr(models, "datetime", FixedDateTime)
    pill = ContextPill("Example", "Synthetic chat")
    assert pill.timezone == "TEST-05"


def test_legacy_settings_default_to_automatic(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "APP_DIR", tmp_path)
    monkeypatch.setattr(settings, "SETTINGS_PATH", path)
    path.write_text('{"run_in_background": false}', encoding="utf-8")

    preferences = settings.load_settings()
    assert preferences["timezone_override"] == ""
    assert preferences["run_in_background"] is False

    preferences["timezone_override"] = "UTC"
    settings.save_settings(preferences)
    assert settings.load_settings()["timezone_override"] == "UTC"


def test_override_is_used_at_export_without_changing_message_timestamp(tmp_path):
    timestamp = "2026-12-10T10:14:00+06:00"
    pill = ContextPill("Example", "Synthetic chat", [Message("Client", timestamp, "Change CTA")])
    app = SimpleNamespace(
        pill=pill,
        settings={"timezone_override": "UTC+06:00"},
        title_var=SimpleNamespace(get=lambda: "Example"),
        project_var=SimpleNamespace(get=lambda: ""),
    )
    ContextPillApp._sync_details(app)
    assert pill.timezone == "UTC+06:00"

    package = export_package(pill, tmp_path)
    assert "- **Timezone:** UTC+06:00" in (package / "Example.md").read_text(encoding="utf-8")
    doc = Document(package / "Example.docx")
    metadata = {row.cells[0].text: row.cells[1].text for row in doc.tables[0].rows}
    assert metadata["Timezone"] == "UTC+06:00"
    data = json.loads((package / "Example.json").read_text(encoding="utf-8"))
    assert data["timezone"] == "UTC+06:00"
    assert data["messages"][0]["timestamp"] == timestamp

    app.settings["timezone_override"] = "   "
    ContextPillApp._sync_details(app)
    assert pill.timezone == models.local_timezone()
    assert pill.messages[0].timestamp == timestamp


def test_explicit_model_timezone_is_preserved():
    assert ContextPill("Example", "Synthetic chat", timezone="Asia/Dhaka").timezone == "Asia/Dhaka"


def test_invalid_timezone_override_falls_back_to_automatic():
    for preferences in ({}, {"timezone_override": None}, {"timezone_override": 27}):
        assert settings.timezone_override(preferences) == ""


def test_settings_dialog_saves_timezone_override(tmp_path, monkeypatch):
    from unittest.mock import Mock
    from contextpill import app as app_module

    monkeypatch.setattr(settings, "APP_DIR", tmp_path)
    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "settings.json")
    ui = SimpleNamespace(settings=settings.load_settings())
    dialog = Mock()
    monkeypatch.setattr(app_module.tk, "Toplevel", Mock(return_value=dialog))
    monkeypatch.setattr(app_module.tk, "BooleanVar", lambda value: Mock(get=lambda: value))
    variable = Mock(get=lambda: "  UTC+05:00  ")
    textbox = Mock(return_value=variable)
    monkeypatch.setattr(app_module.tk, "StringVar", textbox)
    for widget in ("Label", "Entry", "Checkbutton", "Button"):
        monkeypatch.setattr(app_module.ttk, widget, Mock())
    monkeypatch.setattr(app_module, "set_start_with_windows", Mock())

    ContextPillApp.open_settings(ui)
    textbox.assert_called_once_with(value="")
    app_module.ttk.Button.call_args.kwargs["command"]()

    assert settings.load_settings()["timezone_override"] == "UTC+05:00"
    dialog.destroy.assert_called_once()
