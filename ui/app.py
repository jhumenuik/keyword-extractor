"""Keyword Extractor — Modern Desktop UI.

Built with CustomTkinter, following the pattern used by the other Aztek
Python tools (schema-toolkit, pagespeed-insights, seo-upgrade-automation).

Launch with:  python run_gui.py   or   python -m ui.app
"""

from __future__ import annotations

import contextlib
import json
import logging
import queue
import threading
from argparse import Namespace
from pathlib import Path
from tkinter import filedialog
from typing import Any

import customtkinter as ctk

logger = logging.getLogger(__name__)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ---------------------------------------------------------------------------
# Log handler bridging Python logging → Tk textbox (thread-safe via queue)
# ---------------------------------------------------------------------------


class QueueLogHandler(logging.Handler):
    def __init__(self, q: queue.Queue[str]) -> None:
        super().__init__()
        self._queue = q

    def emit(self, record: logging.LogRecord) -> None:
        with contextlib.suppress(queue.Full):
            self._queue.put_nowait(self.format(record))


# ---------------------------------------------------------------------------
# OAuth fallback — forces the installed-app flow when secret.json is in the
# Google Cloud Console "installed"/"web" nested format or refresh.json is
# missing/invalid. Uses the existing OAuthClient so refresh.json is written
# in the flat format expected by load_credentials on subsequent runs.
# ---------------------------------------------------------------------------


def _run_oauth_flow(
    login_customer_id: str | None,
    secret_path: Path = Path("secret.json"),
    refresh_path: Path = Path("refresh.json"),
) -> Any:
    from src.credentials import (
        CredentialError,
        CredentialSet,
        OAuthClient,
        _get_developer_token,
    )

    if not secret_path.exists():
        raise CredentialError(
            f"Missing credential file: {secret_path}\n"
            "  Download OAuth client credentials from Google Cloud Console."
        )

    # If refresh.json is stale/malformed, remove it so OAuth re-runs cleanly.
    if refresh_path.exists():
        try:
            data = json.loads(refresh_path.read_text(encoding="utf-8"))
            if not data.get("refresh_token"):
                refresh_path.unlink()
        except (json.JSONDecodeError, OSError):
            with contextlib.suppress(OSError):
                refresh_path.unlink()

    oauth = OAuthClient(secret_path, refresh_path)
    creds = oauth.get_credentials()

    # secret.json may be nested under "installed" / "web" (Google's default
    # download format). Flatten so developer_token lookup works either way.
    try:
        raw = json.loads(secret_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CredentialError(f"Invalid JSON in {secret_path}: {exc.msg}") from exc

    flat: dict[str, Any] = {}
    for nested_key in ("installed", "web"):
        if isinstance(raw.get(nested_key), dict):
            flat.update(raw[nested_key])
    flat.update({k: v for k, v in raw.items() if k not in ("installed", "web")})

    developer_token = _get_developer_token(flat)

    if not creds.refresh_token:
        raise CredentialError(
            "OAuth completed but no refresh_token was returned.\n"
            "  Revoke prior access for this client and retry, or ensure "
            "access_type=offline + prompt=consent is granted."
        )

    return CredentialSet(
        client_id=creds.client_id,
        client_secret=creds.client_secret,
        developer_token=developer_token,
        refresh_token=creds.refresh_token,
        login_customer_id=login_customer_id,
    )


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------


class KeywordExtractorApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Aztek Keyword Extractor")
        self.geometry("920x760")
        self.minsize(780, 640)

        self._running = False
        self._log_queue: queue.Queue[str] = queue.Queue(maxsize=10_000)

        self._build()
        self._poll_log_queue()

    # -- UI construction ----------------------------------------------------

    def _build(self) -> None:
        # Header
        ctk.CTkLabel(
            self,
            text="Keyword Extractor",
            font=ctk.CTkFont(size=26, weight="bold"),
        ).pack(anchor="w", padx=30, pady=(24, 2))

        ctk.CTkLabel(
            self,
            text="Crawl a domain and pull keyword ideas from Google Ads.",
            font=ctk.CTkFont(size=13),
            text_color="gray60",
        ).pack(anchor="w", padx=30, pady=(0, 18))

        # Domain + Customer ID row
        top = ctk.CTkFrame(self, corner_radius=12)
        top.pack(fill="x", padx=30)

        self._fields: dict[str, ctk.CTkEntry] = {}

        for label, key, placeholder, _width in [
            ("Domain", "domain", "https://example.com", 0),
            ("Customer ID", "customer_id", "1234567890", 0),
            (
                "Login Customer ID (optional)",
                "login_customer_id",
                "MCC ID — leave blank if none",
                0,
            ),
        ]:
            row = ctk.CTkFrame(top, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=(14, 0))
            ctk.CTkLabel(row, text=label, width=220, anchor="w", font=ctk.CTkFont(size=12)).pack(
                side="left"
            )
            entry = ctk.CTkEntry(row, placeholder_text=placeholder, height=34)
            entry.pack(side="left", fill="x", expand=True)
            self._fields[key] = entry

        ctk.CTkLabel(top, text="", height=6).pack()

        # Settings row
        settings = ctk.CTkFrame(self, corner_radius=12)
        settings.pack(fill="x", padx=30, pady=(14, 0))

        ctk.CTkLabel(
            settings,
            text="Settings",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(12, 8))

        row = ctk.CTkFrame(settings, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 14))

        self._num_fields: dict[str, ctk.CTkEntry] = {}
        for label, key, default, w in [
            ("Max Pages", "max_pages", "500", 90),
            ("Max Depth", "max_depth", "3", 80),
            ("Location ID", "location_id", "2840", 90),
            ("Language ID", "language_id", "1000", 90),
            ("Sleep (s)", "sleep", "1.0", 80),
            ("Req/min", "requests_per_minute", "60", 80),
        ]:
            col = ctk.CTkFrame(row, fg_color="transparent")
            col.pack(side="left", padx=(0, 16))
            ctk.CTkLabel(col, text=label, font=ctk.CTkFont(size=11), text_color="gray60").pack(
                anchor="w"
            )
            entry = ctk.CTkEntry(col, width=w, height=30)
            entry.insert(0, default)
            entry.pack()
            self._num_fields[key] = entry

        # Checkbox + log level row
        opt_row = ctk.CTkFrame(settings, fg_color="transparent")
        opt_row.pack(fill="x", padx=20, pady=(0, 14))

        self._adult_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            opt_row,
            text="Include adult keywords",
            variable=self._adult_var,
            font=ctk.CTkFont(size=12),
        ).pack(side="left", padx=(0, 24))

        ctk.CTkLabel(
            opt_row, text="Log level", font=ctk.CTkFont(size=11), text_color="gray60"
        ).pack(side="left", padx=(0, 6))
        self._log_level = ctk.CTkOptionMenu(
            opt_row,
            values=["DEBUG", "INFO", "WARNING", "ERROR"],
            width=110,
        )
        self._log_level.set("INFO")
        self._log_level.pack(side="left")

        # Output file row
        out_row = ctk.CTkFrame(self, corner_radius=12)
        out_row.pack(fill="x", padx=30, pady=(14, 0))

        inner = ctk.CTkFrame(out_row, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=14)
        ctk.CTkLabel(
            inner, text="Output CSV", width=100, anchor="w", font=ctk.CTkFont(size=12)
        ).pack(side="left")
        self._output_entry = ctk.CTkEntry(inner, height=32)
        self._output_entry.insert(0, "keyword_opportunities.csv")
        self._output_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(inner, text="Browse…", width=90, height=32, command=self._choose_output).pack(
            side="right"
        )

        # Action row
        action = ctk.CTkFrame(self, fg_color="transparent")
        action.pack(fill="x", padx=30, pady=(16, 0))

        self._run_btn = ctk.CTkButton(
            action,
            text="Run Extraction",
            width=170,
            height=40,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._start,
        )
        self._run_btn.pack(side="left")

        self._status = ctk.CTkLabel(action, text="", font=ctk.CTkFont(size=12), text_color="gray60")
        self._status.pack(side="left", padx=14)

        self._progress = ctk.CTkProgressBar(self, mode="indeterminate", height=3)

        # Log box
        self._log = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=12,
            height=260,
            state="disabled",
        )
        self._log.pack(fill="both", expand=True, padx=30, pady=(12, 24))

    # -- helpers ------------------------------------------------------------

    def _choose_output(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("All files", "*.*")],
            initialfile=self._output_entry.get() or "keyword_opportunities.csv",
        )
        if path:
            self._output_entry.delete(0, "end")
            self._output_entry.insert(0, path)

    def _log_msg(self, msg: str) -> None:
        self._log.configure(state="normal")
        self._log.insert("end", msg + "\n")
        self._log.see("end")
        self._log.configure(state="disabled")

    def _poll_log_queue(self) -> None:
        try:
            while True:
                msg = self._log_queue.get_nowait()
                self._log_msg(msg)
        except queue.Empty:
            pass
        self.after(80, self._poll_log_queue)

    # -- build args & run ---------------------------------------------------

    def _build_args(self) -> Namespace | None:
        try:
            ns = Namespace(
                domain=self._fields["domain"].get().strip(),
                customer_id=self._fields["customer_id"].get().strip() or None,
                login_customer_id=self._fields["login_customer_id"].get().strip() or None,
                max_pages=int(self._num_fields["max_pages"].get()),
                max_depth=int(self._num_fields["max_depth"].get()),
                location_id=int(self._num_fields["location_id"].get()),
                language_id=int(self._num_fields["language_id"].get()),
                sleep=float(self._num_fields["sleep"].get()),
                requests_per_minute=int(self._num_fields["requests_per_minute"].get()),
                include_adult_keywords=self._adult_var.get(),
                output=self._output_entry.get().strip() or "keyword_opportunities.csv",
                user_agent=None,
                log_level=self._log_level.get(),
                cache_file=None,
            )
        except ValueError as exc:
            self._log_msg(f"[Error] Invalid numeric setting: {exc}")
            return None

        if not ns.domain:
            self._log_msg("[Error] Domain is required.")
            return None
        return ns

    def _start(self) -> None:
        if self._running:
            return
        args = self._build_args()
        if args is None:
            return

        self._running = True
        self._run_btn.configure(state="disabled", text="Running…")
        self._status.configure(text="Working…")
        self._progress.pack(fill="x", padx=30, pady=(0, 4))
        self._progress.start()

        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")

        threading.Thread(target=self._run, args=(args,), daemon=True).start()

    def _run(self, args: Namespace) -> None:
        # Attach queue handler to root logger for the duration of the run.
        handler = QueueLogHandler(self._log_queue)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s [%(name)s] %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        root_logger = logging.getLogger()
        prev_level = root_logger.level
        root_logger.setLevel(getattr(logging, args.log_level.upper(), logging.INFO))
        root_logger.addHandler(handler)

        ok = False
        try:
            from src.config import build_config_from_args
            from src.credentials import (
                CredentialError,
                build_client_config,
                load_credentials,
                validate_customer_id,
            )
            from src.orchestrator import run_extraction

            config = build_config_from_args(args)
            config.customer_id = validate_customer_id(config.customer_id)

            try:
                credentials = load_credentials()
            except CredentialError as cred_err:
                self._log_queue.put_nowait(f"[Auth] {cred_err}")
                self._log_queue.put_nowait(
                    "[Auth] Running OAuth flow — a browser window will open to sign in…"
                )
                credentials = _run_oauth_flow(config.login_customer_id)
                self._log_queue.put_nowait("[Auth] OAuth complete — refresh.json saved.")

            client_config = build_client_config(credentials)
            if config.login_customer_id:
                client_config["login_customer_id"] = validate_customer_id(config.login_customer_id)

            self._log_queue.put_nowait(f"[Run] {config.domain} → {config.output}")
            result = run_extraction(config, client_config)

            self._log_queue.put_nowait("")
            self._log_queue.put_nowait("=== Summary ===")
            self._log_queue.put_nowait(f"URLs crawled:   {result.urls_crawled}")
            self._log_queue.put_nowait(f"URLs processed: {result.urls_processed}")
            self._log_queue.put_nowait(f"Keywords:       {result.total_keywords}")
            self._log_queue.put_nowait(f"Errors:         {len(result.errors)}")
            self._log_queue.put_nowait(f"Output:         {result.output_path}")
            ok = not result.partial

        except Exception as exc:  # noqa: BLE001
            self._log_queue.put_nowait(f"[Error] {exc}")
            logger.exception("Extraction failed")
        finally:
            root_logger.removeHandler(handler)
            root_logger.setLevel(prev_level)
            self.after(0, lambda: self._finish(ok))

    def _finish(self, ok: bool) -> None:
        self._running = False
        self._progress.stop()
        self._progress.pack_forget()
        self._run_btn.configure(state="normal", text="Run Extraction")
        self._status.configure(text="Complete" if ok else "Finished with errors")


def main() -> None:
    # Ensure project root is on sys.path when run as a module.
    import sys

    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    app = KeywordExtractorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
