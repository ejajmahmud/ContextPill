from __future__ import annotations

from datetime import datetime
from pathlib import Path
import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .capture import CaptureError, WhatsAppAccessibilityCapture
from .exporters import export_package
from .models import Attachment, ContextPill, Message, local_timezone
from .parser import parse_chat_text
from .settings import load_settings, save_settings, set_start_with_windows, timezone_override


APP_BG = "#f4f7f6"
GREEN = "#146c52"


class ContextPillApp(tk.Tk):
    def __init__(self, background: bool = False):
        super().__init__()
        self.title("ContextPill")
        self.geometry("1050x720")
        self.minsize(860, 580)
        self.configure(bg=APP_BG)
        self.pill = ContextPill("Client amendments", "WhatsApp conversation")
        self.settings = load_settings()
        self.overlay = None
        self.launcher = None
        self._right_click_position = None
        self._hook_events = queue.SimpleQueue()
        self._right_button_down = False
        self._capture_generation = 0
        self._closing = False
        self._build_styles()
        self._build_ui()
        self._refresh()
        self.after(30, self._poll_native_right_click)
        self.after(250, self._poll_whatsapp_launcher)
        self._start_tray_icon()
        self.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        if background:
            self.withdraw()

    def _build_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=APP_BG)
        style.configure("TLabel", background=APP_BG, font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=APP_BG, foreground=GREEN, font=("Segoe UI Semibold", 22))
        style.configure("Accent.TButton", background=GREEN, foreground="white", font=("Segoe UI Semibold", 10), padding=9)
        style.map("Accent.TButton", background=[("active", "#0e5943")])
        style.configure("Treeview", rowheight=34, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10))

    def _build_ui(self):
        header = ttk.Frame(self, padding=(22, 18, 22, 8))
        header.pack(fill="x")
        ttk.Label(header, text="ContextPill", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="WhatsApp → clean development context", foreground="#65716d").pack(side="left", padx=18, pady=(8, 0))
        ttk.Button(header, text="Export package", style="Accent.TButton", command=self.export).pack(side="right")

        toolbar = ttk.Frame(self, padding=(22, 8))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Capture visible WhatsApp", command=self.capture).pack(side="left", padx=(0, 8))
        ttk.Button(toolbar, text="Import / paste chat", command=self.import_text).pack(side="left", padx=(0, 8))
        ttk.Button(toolbar, text="Add message", command=self.add_message).pack(side="left", padx=(0, 8))
        ttk.Button(toolbar, text="Attach image", command=self.attach_image).pack(side="left", padx=(0, 8))
        ttk.Button(toolbar, text="Remove", command=self.remove_selected).pack(side="left")
        ttk.Button(toolbar, text="Settings", command=self.open_settings).pack(side="right")

        details = ttk.LabelFrame(self, text="Document", padding=12)
        details.pack(fill="x", padx=22, pady=6)
        ttk.Label(details, text="Title").grid(row=0, column=0, sticky="w")
        ttk.Label(details, text="Project").grid(row=0, column=2, sticky="w", padx=(16, 0))
        self.title_var = tk.StringVar(value=self.pill.title)
        self.project_var = tk.StringVar()
        ttk.Entry(details, textvariable=self.title_var).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(3, 0))
        ttk.Entry(details, textvariable=self.project_var).grid(row=1, column=2, columnspan=2, sticky="ew", padx=(16, 0), pady=(3, 0))
        details.columnconfigure(1, weight=1)
        details.columnconfigure(3, weight=1)

        content = ttk.Frame(self, padding=(22, 6, 22, 0))
        content.pack(fill="both", expand=True)
        columns = ("include", "time", "sender", "message", "media")
        self.tree = ttk.Treeview(content, columns=columns, show="headings", selectmode="extended")
        self.tree.heading("include", text="Use")
        self.tree.heading("time", text="Time")
        self.tree.heading("sender", text="Sender")
        self.tree.heading("message", text="Message")
        self.tree.heading("media", text="Media")
        self.tree.column("include", width=45, anchor="center", stretch=False)
        self.tree.column("time", width=135, stretch=False)
        self.tree.column("sender", width=150, stretch=False)
        self.tree.column("message", width=500)
        self.tree.column("media", width=70, anchor="center", stretch=False)
        scroll = ttk.Scrollbar(content, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self.edit_selected)
        self.tree.bind("<space>", self.toggle_selected)

        footer = ttk.Frame(self, padding=(22, 10, 22, 16))
        footer.pack(fill="x")
        self.status = ttk.Label(footer, text="Ready", foreground="#65716d")
        self.status.pack(side="left")
        ttk.Label(footer, text="Double-click to edit · Space to include/exclude", foreground="#65716d").pack(side="right")

    def _sync_details(self):
        self.pill.title = self.title_var.get().strip() or "Context pill"
        self.pill.project = self.project_var.get().strip()
        self.pill.timezone = timezone_override(self.settings) or local_timezone()

    def _refresh(self):
        self.tree.delete(*self.tree.get_children())
        for index, message in enumerate(self.pill.messages):
            display_time = message.timestamp
            try:
                display_time = datetime.fromisoformat(message.timestamp).strftime("%d %b %I:%M %p")
            except ValueError:
                pass
            preview = message.text.replace("\n", " ")
            self.tree.insert("", "end", iid=str(index), values=("✓" if message.included else "—", display_time,
                             message.sender, preview, len(message.attachments)))
        self.status.configure(text=f"{len(self.pill.messages)} messages · {sum(len(m.attachments) for m in self.pill.messages)} attachments · local only")

    def _poll_native_right_click(self):
        """Detect right-clicks inside WhatsApp using native Win32 state on Tk's thread."""
        if self._closing:
            return
        if not self.settings.get("show_right_click_action", True):
            self.after(60, self._poll_native_right_click)
            return
        try:
            import win32api
            import win32con
            import win32gui
            down = bool(win32api.GetAsyncKeyState(win32con.VK_RBUTTON) & 0x8000)
            if down and not self._right_button_down:
                x, y = win32api.GetCursorPos()
                point_window = win32gui.WindowFromPoint((x, y))
                root_window = win32gui.GetAncestor(point_window, win32con.GA_ROOT)
                root_title = win32gui.GetWindowText(root_window)
                root_class = win32gui.GetClassName(root_window)
                foreground_title = win32gui.GetWindowText(win32gui.GetForegroundWindow())
                if "whatsapp" in f"{root_title} {root_class} {foreground_title}".lower():
                    self._right_click_position = (int(x), int(y))
                    self.after(120, lambda x=x, y=y: self._show_context_action(x, y))
            self._right_button_down = down
        except Exception as exc:
            self.status.configure(text=f"Right-click integration unavailable: {exc}")
        self.after(30, self._poll_native_right_click)

    def _whatsapp_window_rect(self):
        try:
            import win32gui
            matches = []
            def visit(hwnd, _extra):
                if not win32gui.IsWindowVisible(hwnd):
                    return
                title = win32gui.GetWindowText(hwnd)
                if "whatsapp" in title.lower():
                    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                    if right - left > 400 and bottom - top > 300:
                        matches.append((left, top, right, bottom))
            win32gui.EnumWindows(visit, None)
            return max(matches, key=lambda rect: (rect[2] - rect[0]) * (rect[3] - rect[1])) if matches else None
        except Exception:
            return None

    def _poll_whatsapp_launcher(self):
        """Keep a visible Grammarly-style launcher attached to WhatsApp."""
        if self._closing:
            return
        rect = self._whatsapp_window_rect()
        if rect and self.settings.get("show_right_click_action", True):
            if not self.launcher or not self.launcher.winfo_exists():
                launcher = tk.Toplevel(self)
                self.launcher = launcher
                launcher.overrideredirect(True)
                launcher.attributes("-topmost", True)
                launcher.configure(bg="#d7efe5")
                button = tk.Button(
                    launcher, text="💊", command=self.capture_latest_visible,
                    bg=GREEN, fg="white", activebackground="#0e5943", activeforeground="white",
                    relief="flat", width=3, height=1, font=("Segoe UI Emoji", 14), cursor="hand2",
                )
                button.pack(padx=2, pady=2)
            left, top, right, bottom = rect
            self.launcher.geometry(f"56x48+{max(left + 8, right - 68)}+{max(top + 70, bottom - 80)}")
            self.launcher.deiconify()
            self.launcher.lift()
        elif self.launcher and self.launcher.winfo_exists():
            self.launcher.withdraw()
        self.after(250, self._poll_whatsapp_launcher)

    def capture_latest_visible(self):
        """Guaranteed fallback entry point that never depends on a mouse hook."""
        if self.launcher and self.launcher.winfo_exists():
            self.launcher.withdraw()
        self._run_capture_async(
            lambda: WhatsAppAccessibilityCapture().capture_visible(),
            "Reading visible WhatsApp messages…",
        )

    def _run_capture_async(self, operation, status_text: str, timeout_seconds: int = 20):
        """Run slow UI Automation away from Tk and keep the application responsive."""
        self._capture_generation += 1
        generation = self._capture_generation
        self.status.configure(text=status_text)
        self.update_idletasks()

        def worker():
            try:
                import pythoncom
                pythoncom.CoInitialize()
                try:
                    result = operation()
                finally:
                    pythoncom.CoUninitialize()
                self.after(0, lambda result=result: self._complete_async_capture(generation, result))
            except Exception as exc:
                reason = str(exc) or exc.__class__.__name__
                self.after(0, lambda reason=reason: self._fail_async_capture(generation, reason))

        threading.Thread(target=worker, daemon=True, name=f"ContextPillCapture-{generation}").start()
        self.after(timeout_seconds * 1000, lambda: self._timeout_async_capture(generation))

    def _complete_async_capture(self, generation: int, captured: ContextPill):
        if generation != self._capture_generation:
            return
        self.show_window()
        self._accept_capture(captured)

    def _fail_async_capture(self, generation: int, reason: str):
        if generation != self._capture_generation:
            return
        self._capture_generation += 1
        self._capture_failed(reason)

    def _timeout_async_capture(self, generation: int):
        if generation != self._capture_generation:
            return
        self._capture_generation += 1
        self.status.configure(text="WhatsApp inspection timed out; the application remains responsive")
        messagebox.showwarning(
            "WhatsApp did not respond",
            "WhatsApp's accessibility interface did not answer within 20 seconds. "
            "ContextPill stopped waiting; use Import / paste chat for this WhatsApp build.",
            parent=self,
        )

    def _start_tray_icon(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
        except Exception:
            return
        image = Image.new("RGBA", (64, 64), (20, 108, 82, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((7, 18, 57, 46), radius=14, fill=(255, 255, 255, 255))
        draw.line((32, 19, 32, 45), fill=(20, 108, 82, 255), width=4)
        def show(_icon=None, _item=None):
            self.after(0, self.show_window)
        def exit_app(_icon=None, _item=None):
            self.after(0, self.quit_completely)
        menu = pystray.Menu(
            pystray.MenuItem("Open ContextPill", show, default=True),
            pystray.MenuItem("Exit", exit_app),
        )
        self._tray = pystray.Icon("ContextPill", image, "ContextPill — watching WhatsApp right-clicks", menu)
        threading.Thread(target=self._tray.run, daemon=True).start()

    def show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()

    def hide_to_tray(self):
        if self.settings.get("run_in_background", True):
            self.withdraw()
        else:
            self.quit_completely()

    def quit_completely(self):
        self._closing = True
        try:
            self._tray.stop()
        except Exception:
            pass
        self.destroy()

    def open_settings(self):
        dialog = tk.Toplevel(self)
        dialog.title("ContextPill settings")
        dialog.geometry("480x365")
        dialog.transient(self)
        dialog.grab_set()
        background = tk.BooleanVar(value=self.settings.get("run_in_background", True))
        startup = tk.BooleanVar(value=self.settings.get("start_with_windows", False))
        overlay = tk.BooleanVar(value=self.settings.get("show_right_click_action", True))
        timezone = tk.StringVar(value=timezone_override(self.settings))
        ttk.Label(dialog, text="Integration", font=("Segoe UI Semibold", 15)).pack(anchor="w", padx=20, pady=(18, 10))
        ttk.Checkbutton(dialog, text="Keep running in the notification area when closed", variable=background).pack(anchor="w", padx=20, pady=6)
        ttk.Checkbutton(dialog, text="Start ContextPill with Windows", variable=startup).pack(anchor="w", padx=20, pady=6)
        ttk.Checkbutton(dialog, text="Show Make context pill beside WhatsApp right-clicks", variable=overlay).pack(anchor="w", padx=20, pady=6)
        ttk.Label(dialog, text="Export timezone label (blank = system local)").pack(anchor="w", padx=20, pady=(10, 2))
        ttk.Entry(dialog, textvariable=timezone).pack(fill="x", padx=20, pady=(0, 3))
        ttk.Label(dialog, text="Label only; message timestamps are not converted.", foreground="#65716d").pack(anchor="w", padx=20)
        ttk.Label(dialog, text="Message content stays on this computer.", foreground="#65716d").pack(anchor="w", padx=20, pady=8)
        def save():
            self.settings.update(run_in_background=background.get(), start_with_windows=startup.get(), show_right_click_action=overlay.get(), timezone_override=timezone.get().strip())
            try:
                set_start_with_windows(startup.get())
                save_settings(self.settings)
            except OSError as exc:
                messagebox.showerror("Settings", f"Settings could not be saved: {exc}", parent=dialog)
                return
            dialog.destroy()
        ttk.Button(dialog, text="Save", style="Accent.TButton", command=save).pack(side="right", padx=20, pady=12)

    def _show_context_action(self, x: int, y: int):
        if self.overlay and self.overlay.winfo_exists():
            self.overlay.destroy()
        overlay = tk.Toplevel(self)
        self.overlay = overlay
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.configure(bg="#d7efe5")
        button = tk.Button(overlay, text="💊  Make context pill", command=self.capture_selected_range,
                           bg=GREEN, fg="white", activebackground="#0e5943", activeforeground="white",
                           relief="flat", padx=15, pady=9, font=("Segoe UI Semibold", 10), cursor="hand2")
        button.pack(padx=2, pady=2)
        screen_w, screen_h = overlay.winfo_screenwidth(), overlay.winfo_screenheight()
        pos_x = min(x + 12, screen_w - 210)
        pos_y = min(y + 12, screen_h - 60)
        overlay.geometry(f"+{max(0, pos_x)}+{max(0, pos_y)}")
        overlay.after(8000, lambda: overlay.destroy() if overlay.winfo_exists() else None)

    def capture_selected_range(self):
        position = self._right_click_position
        if self.overlay and self.overlay.winfo_exists():
            self.overlay.destroy()
        if not position:
            return
        self._run_capture_async(
            lambda: WhatsAppAccessibilityCapture().capture_from_point_to_latest(*position),
            "Collecting selected message through the latest message…",
            timeout_seconds=30,
        )

    def _accept_capture(self, captured: ContextPill):
        self.pill = captured
        self.title_var.set(captured.title)
        self.project_var.set("")
        self._refresh()
        self.status.configure(text=f"Captured {len(captured.messages)} messages through latest")

    def _capture_failed(self, reason: str):
        messagebox.showwarning("Capture needs attention", reason)
        self.status.configure(text="Capture could not complete; import/paste remains available")

    def capture(self):
        self._run_capture_async(
            lambda: WhatsAppAccessibilityCapture().capture_visible(),
            "Reading visible WhatsApp messages…",
        )

    def import_text(self):
        dialog = tk.Toplevel(self)
        dialog.title("Import or paste WhatsApp messages")
        dialog.geometry("760x510")
        ttk.Label(dialog, text="Paste an exported chat or use: [10:14 AM] Sender: Message", font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=16, pady=(16, 8))
        text = tk.Text(dialog, wrap="word", font=("Segoe UI", 10), undo=True)
        text.pack(fill="both", expand=True, padx=16)
        actions = ttk.Frame(dialog, padding=16)
        actions.pack(fill="x")
        def load_file():
            path = filedialog.askopenfilename(filetypes=[("Chat text", "*.txt"), ("All files", "*.*")])
            if path:
                text.delete("1.0", "end")
                text.insert("1.0", Path(path).read_text(encoding="utf-8-sig", errors="replace"))
        def use_text():
            conversation = simpledialog.askstring("Conversation", "Conversation/client name:", parent=dialog) or "Imported conversation"
            self.pill = parse_chat_text(text.get("1.0", "end"), conversation)
            self.title_var.set("Client amendments")
            self.project_var.set("")
            self._refresh()
            dialog.destroy()
        ttk.Button(actions, text="Load .txt", command=load_file).pack(side="left")
        ttk.Button(actions, text="Add to review", style="Accent.TButton", command=use_text).pack(side="right")

    def add_message(self):
        sender = simpledialog.askstring("Sender", "Sender name:", parent=self)
        if not sender:
            return
        text = simpledialog.askstring("Message", "Message text:", parent=self) or ""
        self.pill.messages.append(Message(sender, datetime.now().astimezone().isoformat(timespec="minutes"), text))
        self._refresh()

    def _selected_indices(self):
        return sorted((int(item) for item in self.tree.selection()), reverse=True)

    def attach_image(self):
        selected = self._selected_indices()
        if len(selected) != 1:
            messagebox.showinfo("Select one message", "Select exactly one message before attaching images.")
            return
        paths = filedialog.askopenfilenames(filetypes=[("All attachments", "*.*"), ("Images", "*.png *.jpg *.jpeg *.webp *.gif *.bmp")])
        for path in paths:
            suffix = Path(path).suffix.lower()
            kind = "image" if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"} else "document"
            self.pill.messages[selected[0]].attachments.append(Attachment(path, kind=kind, caption=Path(path).name))
        self._refresh()

    def remove_selected(self):
        for index in self._selected_indices():
            del self.pill.messages[index]
        self._refresh()

    def toggle_selected(self, _event=None):
        for index in self._selected_indices():
            self.pill.messages[index].included = not self.pill.messages[index].included
        self._refresh()

    def edit_selected(self, _event=None):
        selected = self._selected_indices()
        if len(selected) != 1:
            return
        message = self.pill.messages[selected[0]]
        sender = simpledialog.askstring("Edit sender", "Sender:", initialvalue=message.sender, parent=self)
        if sender is None:
            return
        text = simpledialog.askstring("Edit message", "Message:", initialvalue=message.text, parent=self)
        message.sender, message.text = sender, text if text is not None else message.text
        self._refresh()

    def export(self):
        self._sync_details()
        if not self.pill.included_messages():
            messagebox.showwarning("Nothing to export", "Add or include at least one message.")
            return
        directory = filedialog.askdirectory(title="Choose where to save the ContextPill package")
        if not directory:
            return
        try:
            package = export_package(self.pill, Path(directory))
        except Exception as exc:
            messagebox.showerror("Export failed", f"The package could not be created:\n\n{exc}")
            return
        self.status.configure(text=f"Exported to {package}")
        if messagebox.askyesno("ContextPill created", f"DOCX, Markdown, JSON and assets are ready.\n\n{package}\n\nOpen the folder?"):
            os.startfile(package)


def main():
    import sys
    app = ContextPillApp(background="--background" in sys.argv)
    app.mainloop()


if __name__ == "__main__":
    main()

