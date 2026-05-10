"""PyQt6 desktop profile manager for CloakBrowser."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Any

DEFAULT_CHECK_URL = "https://detectbrowser.net/"

from .profiles import Profile, ProfileStore, get_profile_workspace

try:
    from PyQt6.QtCore import Qt, pyqtSignal
    from PyQt6.QtGui import QColor
    from PyQt6.QtWidgets import (
        QApplication,
        QCheckBox,
        QComboBox,
        QDialog,
        QFileDialog,
        QFormLayout,
        QFrame,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QInputDialog,
        QSpinBox,
        QStackedWidget,
        QTableWidget,
        QTableWidgetItem,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:  # pragma: no cover
    _PYQT6_IMPORT_ERROR = exc
else:
    _PYQT6_IMPORT_ERROR = None


class _MissingPyQt6:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError("PyQt6 is required for the profile GUI. Install with: pip install cloakbrowser[gui]")


if _PYQT6_IMPORT_ERROR is not None:  # pragma: no cover
    ProfileManagerApp = _MissingPyQt6

    def run_profile_gui(workspace: str | None = None) -> None:
        raise RuntimeError("PyQt6 is required for the profile GUI. Install with: pip install cloakbrowser[gui]") from _PYQT6_IMPORT_ERROR
else:

    class ProfileDialog(QDialog):
        def __init__(self, parent: QWidget | None = None, profile: Profile | None = None, require_id: bool = False, proxies: list[Any] | None = None) -> None:
            super().__init__(parent)
            self.setWindowTitle("Edit Profile" if profile else "Create Profile")
            self.id = QLineEdit(profile.id if profile and require_id else "")
            self.id.setEnabled(profile is None)
            self.name = QLineEdit(profile.name if profile else "")
            self.proxy = QLineEdit(profile.proxy or "" if profile else "")
            self.timezone = QLineEdit(profile.timezone or "" if profile else "")
            self.locale = QLineEdit(profile.locale or "" if profile else "")
            self.platform = QComboBox()
            self.platform.addItems(["windows", "macos", "linux"])
            self.platform.setCurrentText(profile.platform if profile else "windows")
            self.fingerprint_profile = QComboBox()
            self.fingerprint_profile.addItem("Default", None)
            from .fingerprints import list_fingerprint_presets

            for preset in list_fingerprint_presets():
                self.fingerprint_profile.addItem(preset.name, preset.id)
            if profile and profile.fingerprint_profile:
                index = self.fingerprint_profile.findData(profile.fingerprint_profile)
                if index >= 0:
                    self.fingerprint_profile.setCurrentIndex(index)
            self.proxy_id = QComboBox()
            self.proxy_id.addItem("No saved proxy", None)
            for proxy in proxies or []:
                self.proxy_id.addItem(f"{proxy.id} — {proxy.name}", proxy.id)
            if profile and profile.proxy_id:
                index = self.proxy_id.findData(profile.proxy_id)
                if index >= 0:
                    self.proxy_id.setCurrentIndex(index)
            self.geoip_mode = QComboBox()
            self.geoip_mode.addItems(["manual", "proxy", "proxy-save", "public", "public-save"])
            self.geoip_mode.setCurrentText(profile.geoip_mode if profile else "manual")
            self.tags = QLineEdit(profile.tags or "" if profile else "")
            self.headless = QCheckBox("Launch headless by default")
            self.headless.setChecked(profile.headless if profile else False)
            self.humanize = QCheckBox("Humanize mouse, keyboard, and scroll")
            self.humanize.setChecked(profile.humanize if profile else True)
            self.notes = QTextEdit(profile.notes or "" if profile else "")
            self.notes.setFixedHeight(80)

            form = QFormLayout()
            if require_id or profile is None:
                form.addRow("ID", self.id)
            form.addRow("Name", self.name)
            form.addRow("Proxy", self.proxy)
            form.addRow("Timezone", self.timezone)
            form.addRow("Locale", self.locale)
            form.addRow("Platform", self.platform)
            form.addRow("Fingerprint", self.fingerprint_profile)
            form.addRow("Saved proxy", self.proxy_id)
            form.addRow("GeoIP mode", self.geoip_mode)
            form.addRow("Tags", self.tags)
            form.addRow("Headless", self.headless)
            form.addRow("Humanize", self.humanize)
            form.addRow("Notes", self.notes)
            self._finish_layout(form)

        def _finish_layout(self, form: QFormLayout) -> None:
            save = QPushButton("Save")
            cancel = QPushButton("Cancel")
            save.clicked.connect(self.accept)
            cancel.clicked.connect(self.reject)
            buttons = QHBoxLayout()
            buttons.addStretch()
            buttons.addWidget(cancel)
            buttons.addWidget(save)
            layout = QVBoxLayout()
            layout.addLayout(form)
            layout.addLayout(buttons)
            self.setLayout(layout)
            self.resize(560, 390)

        def values(self) -> dict[str, Any]:
            return {
                "profile_id": self.id.text().strip() or None,
                "name": self.name.text().strip(),
                "proxy": self.proxy.text().strip() or None,
                "timezone": self.timezone.text().strip() or None,
                "locale": self.locale.text().strip() or None,
                "platform": self.platform.currentText(),
                "fingerprint_profile": self.fingerprint_profile.currentData(),
                "proxy_id": self.proxy_id.currentData(),
                "geoip_mode": self.geoip_mode.currentText(),
                "tags": self.tags.text().strip() or None,
                "headless": self.headless.isChecked(),
                "humanize": self.humanize.isChecked(),
                "notes": self.notes.toPlainText().strip() or None,
            }


    class ProxyDialog(QDialog):
        def __init__(self, parent: QWidget | None = None, proxy: Any | None = None) -> None:
            super().__init__(parent)
            self.setWindowTitle("Edit Proxy" if proxy else "Add Proxy")
            self.id = QLineEdit(proxy.id if proxy else "")
            self.id.setEnabled(proxy is None)
            self.name = QLineEdit(proxy.name if proxy else "")
            self.server = QLineEdit(proxy.server if proxy else "")
            self.username = QLineEdit(proxy.username or "" if proxy else "")
            self.password = QLineEdit(proxy.password or "" if proxy else "")
            self.country = QLineEdit(proxy.country or "" if proxy else "")
            self.timezone = QLineEdit(proxy.timezone or "" if proxy else "")
            self.locale = QLineEdit(proxy.locale or "" if proxy else "")
            self.notes = QTextEdit(proxy.notes or "" if proxy else "")
            self.notes.setFixedHeight(70)

            form = QFormLayout()
            form.addRow("ID", self.id)
            form.addRow("Name", self.name)
            form.addRow("Server", self.server)
            form.addRow("Username", self.username)
            form.addRow("Password", self.password)
            form.addRow("Country", self.country)
            form.addRow("Timezone", self.timezone)
            form.addRow("Locale", self.locale)
            form.addRow("Notes", self.notes)

            save = QPushButton("Save")
            cancel = QPushButton("Cancel")
            save.clicked.connect(self.accept)
            cancel.clicked.connect(self.reject)
            buttons = QHBoxLayout()
            buttons.addStretch()
            buttons.addWidget(cancel)
            buttons.addWidget(save)
            layout = QVBoxLayout()
            layout.addLayout(form)
            layout.addLayout(buttons)
            self.setLayout(layout)
            self.resize(560, 360)

        def values(self) -> dict[str, Any]:
            return {
                "proxy_id": self.id.text().strip() or None,
                "name": self.name.text().strip(),
                "server": self.server.text().strip(),
                "username": self.username.text().strip() or None,
                "password": self.password.text().strip() or None,
                "country": self.country.text().strip() or None,
                "timezone": self.timezone.text().strip() or None,
                "locale": self.locale.text().strip() or None,
                "notes": self.notes.toPlainText().strip() or None,
            }


    class BulkCreateDialog(QDialog):
        def __init__(self, parent: QWidget | None = None, proxies: list[Any] | None = None) -> None:
            super().__init__(parent)
            self.setWindowTitle("Bulk Create Profiles")
            self.count = QSpinBox()
            self.count.setRange(1, 10000)
            self.count.setValue(10)
            self.name_prefix = QLineEdit("Profile")
            self.id_prefix = QLineEdit("profile")
            self.proxy = QLineEdit()
            self.timezone = QLineEdit()
            self.locale = QLineEdit()
            self.platform = QComboBox()
            self.platform.addItems(["windows", "macos", "linux"])
            self.fingerprint_profile = QComboBox()
            self.fingerprint_profile.addItem("Default", None)
            from .fingerprints import list_fingerprint_presets

            for preset in list_fingerprint_presets():
                self.fingerprint_profile.addItem(preset.name, preset.id)
            self.proxy_id = QComboBox()
            self.proxy_id.addItem("No saved proxy", None)
            for proxy in proxies or []:
                self.proxy_id.addItem(f"{proxy.id} — {proxy.name}", proxy.id)
            self.tags = QLineEdit()
            self.headless = QCheckBox("Launch headless by default")
            self.humanize = QCheckBox("Humanize mouse, keyboard, and scroll")
            self.humanize.setChecked(True)
            self.notes = QTextEdit()
            self.notes.setFixedHeight(80)

            form = QFormLayout()
            form.addRow("Count", self.count)
            form.addRow("Name prefix", self.name_prefix)
            form.addRow("ID prefix", self.id_prefix)
            form.addRow("Proxy", self.proxy)
            form.addRow("Timezone", self.timezone)
            form.addRow("Locale", self.locale)
            form.addRow("Platform", self.platform)
            form.addRow("Fingerprint", self.fingerprint_profile)
            form.addRow("Saved proxy", self.proxy_id)
            form.addRow("Tags", self.tags)
            form.addRow("Headless", self.headless)
            form.addRow("Humanize", self.humanize)
            form.addRow("Notes", self.notes)

            create = QPushButton("Create")
            cancel = QPushButton("Cancel")
            create.clicked.connect(self.accept)
            cancel.clicked.connect(self.reject)
            buttons = QHBoxLayout()
            buttons.addStretch()
            buttons.addWidget(cancel)
            buttons.addWidget(create)
            layout = QVBoxLayout()
            layout.addLayout(form)
            layout.addLayout(buttons)
            self.setLayout(layout)
            self.resize(560, 430)

        def values(self) -> dict[str, Any]:
            return {
                "count": self.count.value(),
                "name_prefix": self.name_prefix.text().strip(),
                "id_prefix": self.id_prefix.text().strip() or None,
                "proxy": self.proxy.text().strip() or None,
                "timezone": self.timezone.text().strip() or None,
                "locale": self.locale.text().strip() or None,
                "platform": self.platform.currentText(),
                "fingerprint_profile": self.fingerprint_profile.currentData(),
                "proxy_id": self.proxy_id.currentData(),
                "tags": self.tags.text().strip() or None,
                "headless": self.headless.isChecked(),
                "humanize": self.humanize.isChecked(),
                "notes": self.notes.toPlainText().strip() or None,
            }


    class ProfileManagerApp(QMainWindow):
        launch_finished = pyqtSignal(str, object)
        launch_failed = pyqtSignal(str, str)

        def __init__(self, workspace: str | None = None) -> None:
            super().__init__()
            self.setWindowTitle("CloakBrowser Profile Manager")
            self.store = ProfileStore(workspace or get_profile_workspace())
            self.contexts: dict[str, Any] = {}
            self.rows: dict[int, str] = {}
            self._build_ui()
            self._connect_signals()
            self.refresh_profiles()

        def _build_ui(self) -> None:
            self.workspace_label = QLabel(str(self.store.root))
            self.open_workspace_button = QPushButton("Open Workspace")
            self.create_button = QPushButton("Create")
            self.bulk_button = QPushButton("Bulk Create")
            self.load_dir_button = QPushButton("Load Folder")
            self.proxy_button = QPushButton("Proxy Manager")
            self.diagnose_button = QPushButton("Diagnose")
            self.check_button = QPushButton("Check Fingerprint")
            self.edit_button = QPushButton("Edit")
            self.delete_button = QPushButton("Delete")
            self.launch_button = QPushButton("Launch")
            self.stop_button = QPushButton("Stop")
            self.refresh_button = QPushButton("Refresh")
            self.import_profiles_button = QPushButton("Import Profiles")
            self.export_profiles_button = QPushButton("Export Profiles")
            self.export_selected_button = QPushButton("Export Selected")
            self.export_selected_page_button = QPushButton("Export Selected")
            self.import_proxies_button = QPushButton("Import Proxies")
            self.export_proxies_button = QPushButton("Export Proxies")
            self.sync_geo_button = QPushButton("Sync TZ/Locale")
            self.ua_diagnose_button = QPushButton("UA Diagnose")
            self.audio_diagnose_button = QPushButton("Audio Diagnose")
            self.webgl_diagnose_button = QPushButton("WebGL Diagnose")
            self.proxy_page_button = QPushButton("Open Proxy Manager")
            self.proxy_refresh_button = QPushButton("Refresh")
            self.check_page_button = QPushButton("Check Fingerprint")
            self.sync_geo_page_button = QPushButton("Sync TZ/Locale")
            self.diagnose_page_button = QPushButton("Diagnose")

            self.url = QLineEdit(DEFAULT_CHECK_URL)
            self.url.setPlaceholderText("URL to open on launch")
            self.search = QLineEdit()
            self.search.setPlaceholderText("Search profiles by ID, name, proxy, fingerprint, tags...")
            self.platform_filter = QComboBox()
            self.platform_filter.addItems(["All platforms", "windows", "macos", "linux"])
            self.status_filter = QComboBox()
            self.status_filter.addItems(["All statuses", "Running", "Stopped"])
            self.geoip = QCheckBox("GeoIP")
            self.selected_count_label = QLabel("No profiles selected")
            self.selected_count_label.setObjectName("muted")

            self.stat_total = QLabel("0")
            self.stat_running = QLabel("0")
            self.stat_proxies = QLabel("0")
            self.stat_workspace = QLabel("Ready")

            self.table = QTableWidget(0, 10)
            self.table.setHorizontalHeaderLabels(["", "Name", "ID", "Proxy", "Platform", "Fingerprint", "Tags", "Geo", "Status", "Actions"])
            self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
            self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.table.setAlternatingRowColors(False)
            self.table.verticalHeader().setVisible(False)
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
            self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
            self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
            self.table.horizontalHeader().setSectionResizeMode(9, QHeaderView.ResizeMode.ResizeToContents)
            self.table.setColumnWidth(1, 220)
            self.table.setColumnWidth(2, 150)

            self.proxy_table = QTableWidget(0, 7)
            self.proxy_table.setHorizontalHeaderLabels(["ID", "Name", "Server", "Exit IP", "TZ", "Locale", "Status"])
            self.proxy_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.proxy_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.proxy_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.proxy_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

            self.sidebar = QListWidget()
            self.sidebar.setFixedWidth(190)
            for label in ("Profiles", "Proxies", "Checks", "Import / Export", "Settings"):
                self.sidebar.addItem(QListWidgetItem(label))
            self.sidebar.setCurrentRow(0)

            self.pages = QStackedWidget()
            self.pages.setMinimumWidth(980)
            self.pages.addWidget(self._build_profiles_page())
            self.pages.addWidget(self._build_proxies_page())
            self.pages.addWidget(self._build_checks_page())
            self.pages.addWidget(self._build_import_export_page())
            self.pages.addWidget(self._build_settings_page())

            self.status = QLabel("Ready")
            self.status.setObjectName("muted")
            shell = QHBoxLayout()
            shell.setContentsMargins(0, 0, 0, 0)
            shell.setSpacing(18)
            shell.addWidget(self.sidebar, 0)
            shell.addWidget(self.pages, 1)
            root_layout = QVBoxLayout()
            root_layout.setContentsMargins(18, 18, 18, 12)
            root_layout.setSpacing(12)
            root_layout.addLayout(shell, 1)
            root_layout.addWidget(self.status)
            root = QWidget()
            root.setLayout(root_layout)
            self.setCentralWidget(root)
            self._apply_style()
            self.resize(1360, 780)

        def _apply_style(self) -> None:
            self.setStyleSheet(
                """
                QMainWindow, QWidget { background: #0f172a; color: #dbeafe; font-size: 13px; }
                QListWidget { background: #020617; color: #94a3b8; border: 0; padding: 16px 8px; font-size: 14px; }
                QListWidget::item { padding: 14px 14px; border-radius: 12px; margin: 4px; }
                QListWidget::item:selected { background: #2563eb; color: white; }
                QListWidget::item:hover { background: #1e293b; color: #e2e8f0; }
                QPushButton { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 9px; padding: 8px 12px; font-weight: 600; }
                QPushButton:hover { background: #27364a; border-color: #60a5fa; }
                QLineEdit, QTextEdit, QComboBox { background: #111827; color: #e5e7eb; border: 1px solid #334155; border-radius: 9px; padding: 8px; }
                QCheckBox { padding: 6px; color: #cbd5e1; }
                QTableWidget { background: #111827; color: #e5e7eb; border: 1px solid #263244; border-radius: 14px; gridline-color: transparent; selection-background-color: #475569; selection-color: #ffffff; alternate-background-color: #0f1a2e; }
                QTableWidget::item { padding: 8px; border: 0; }
                QTableWidget::item:selected { background: #475569; color: #ffffff; }
                QHeaderView::section { background: #172033; color: #93c5fd; border: 0; border-bottom: 1px solid #263244; padding: 12px; font-weight: 800; }
                QLabel { color: #e5e7eb; }
                QFrame#topBar, QFrame#card, QFrame#panel { background: #111827; border: 1px solid #263244; border-radius: 16px; }
                QLabel#pageTitle { font-size: 25px; font-weight: 800; color: #f8fafc; }
                QLabel#sectionTitle { font-size: 16px; font-weight: 800; color: #f8fafc; }
                QLabel#muted { color: #94a3b8; }
                QLabel#statValue { font-size: 25px; font-weight: 900; color: #f8fafc; }
                QLabel#statLabel { color: #93c5fd; font-weight: 700; }
                QLabel#badgeRunning { background: #064e3b; color: #a7f3d0; border-radius: 10px; padding: 5px 10px; font-weight: 800; }
                QLabel#badgeStopped { background: #334155; color: #cbd5e1; border-radius: 10px; padding: 5px 10px; font-weight: 800; }
                QPushButton#primaryButton { background: #2563eb; color: white; border-color: #2563eb; }
                QPushButton#primaryButton:hover { background: #1d4ed8; }
                QPushButton#dangerButton { color: #fecaca; border-color: #7f1d1d; background: #2a1216; }
                """
            )

        def _card(self, label: str, value: QLabel, hint: str) -> QFrame:
            card = QFrame()
            card.setObjectName("card")
            title = QLabel(label)
            title.setObjectName("statLabel")
            value.setObjectName("statValue")
            note = QLabel(hint)
            note.setObjectName("muted")
            layout = QVBoxLayout()
            layout.addWidget(title)
            layout.addWidget(value)
            layout.addWidget(note)
            card.setLayout(layout)
            return card

        def _panel(self) -> QFrame:
            panel = QFrame()
            panel.setObjectName("panel")
            return panel

        def _build_profiles_page(self) -> QWidget:
            self.create_button.setObjectName("primaryButton")
            self.launch_button.setObjectName("primaryButton")
            self.delete_button.setObjectName("dangerButton")

            title = QLabel("Profiles")
            title.setObjectName("pageTitle")
            subtitle = QLabel("Manage local browser profiles, launch checks, and keep profile metadata organized.")
            subtitle.setObjectName("muted")

            top_bar = QFrame()
            top_bar.setObjectName("topBar")
            top_layout = QHBoxLayout()
            title_block = QVBoxLayout()
            title_block.addWidget(title)
            title_block.addWidget(subtitle)
            top_layout.addLayout(title_block, 1)
            top_layout.addWidget(QLabel("Workspace"))
            top_layout.addWidget(self.workspace_label, 1)
            top_layout.addWidget(self.open_workspace_button)
            top_bar.setLayout(top_layout)

            stats = QHBoxLayout()
            stats.addWidget(self._card("Total profiles", self.stat_total, "Saved in this workspace"))
            stats.addWidget(self._card("Running", self.stat_running, "Opened from this GUI"))
            stats.addWidget(self._card("Proxies", self.stat_proxies, "Saved proxy records"))
            stats.addWidget(self._card("Workspace", self.stat_workspace, "Local storage status"))

            table_panel = self._panel()
            table_layout = QVBoxLayout()
            list_header = QHBoxLayout()
            table_title = QLabel("Browser profiles")
            table_title.setObjectName("sectionTitle")
            list_header.addWidget(table_title)
            list_header.addStretch()
            for button in (self.create_button, self.bulk_button, self.load_dir_button, self.refresh_button):
                list_header.addWidget(button)

            filters = QHBoxLayout()
            filters.addWidget(self.search, 1)
            filters.addWidget(self.platform_filter)
            filters.addWidget(self.status_filter)
            filters.addWidget(QLabel("Launch URL"))
            filters.addWidget(self.url, 1)
            filters.addWidget(self.geoip)

            bulk_actions = QHBoxLayout()
            bulk_actions.addWidget(self.selected_count_label)
            bulk_actions.addStretch()
            for button in (self.launch_button, self.stop_button, self.sync_geo_button, self.export_selected_button, self.check_button, self.edit_button, self.delete_button):
                bulk_actions.addWidget(button)

            table_layout.addLayout(list_header)
            table_layout.addLayout(filters)
            table_layout.addLayout(bulk_actions)
            table_layout.addWidget(self.table)
            table_panel.setLayout(table_layout)

            layout = QVBoxLayout()
            layout.addWidget(top_bar)
            layout.addLayout(stats)
            layout.addWidget(table_panel, 1)
            page = QWidget()
            page.setLayout(layout)
            return page

        def _build_proxies_page(self) -> QWidget:
            title = QLabel("Proxies")
            title.setObjectName("pageTitle")
            hint = QLabel("Manage saved proxies, check exit IP, and assign them from the profile editor.")
            hint.setObjectName("muted")
            toolbar = QHBoxLayout()
            toolbar.addWidget(self.proxy_page_button)
            toolbar.addWidget(self.proxy_refresh_button)
            toolbar.addStretch()
            panel = self._panel()
            panel_layout = QVBoxLayout()
            panel_layout.addLayout(toolbar)
            panel_layout.addWidget(self.proxy_table)
            panel.setLayout(panel_layout)
            layout = QVBoxLayout()
            layout.addWidget(title)
            layout.addWidget(hint)
            layout.addWidget(panel, 1)
            page = QWidget()
            page.setLayout(layout)
            return page

        def _build_checks_page(self) -> QWidget:
            title = QLabel("Fingerprint Checks")
            title.setObjectName("pageTitle")
            hint = QLabel("Select a profile, then launch a check page, sync proxy timezone/locale, or view local diagnostics.")
            hint.setObjectName("muted")
            toolbar = QHBoxLayout()
            toolbar.addWidget(self.check_page_button)
            toolbar.addWidget(self.sync_geo_page_button)
            toolbar.addWidget(self.diagnose_page_button)
            toolbar.addWidget(self.audio_diagnose_button)
            toolbar.addWidget(self.webgl_diagnose_button)
            toolbar.addStretch()
            panel = self._panel()
            panel_layout = QVBoxLayout()
            panel_title = QLabel("Runtime diagnostics")
            panel_title.setObjectName("sectionTitle")
            panel_layout.addWidget(panel_title)
            panel_layout.addWidget(QLabel(f"Default check URL: {DEFAULT_CHECK_URL}"))
            panel_layout.addWidget(QLabel("Audio fingerprint warning is tracked separately and can be measured from this page."))
            panel_layout.addLayout(toolbar)
            panel_layout.addStretch()
            panel.setLayout(panel_layout)
            layout = QVBoxLayout()
            layout.addWidget(title)
            layout.addWidget(hint)
            layout.addWidget(panel, 1)
            page = QWidget()
            page.setLayout(layout)
            return page

        def _build_import_export_page(self) -> QWidget:
            title = QLabel("Import / Export")
            title.setObjectName("pageTitle")
            hint = QLabel("CSV workflows for moving profiles and proxy metadata between workspaces.")
            hint.setObjectName("muted")
            panel = self._panel()
            panel_layout = QVBoxLayout()
            panel_title = QLabel("Workspace transfer")
            panel_title.setObjectName("sectionTitle")
            panel_layout.addWidget(panel_title)
            for button in (self.import_profiles_button, self.export_profiles_button, self.export_selected_page_button, self.import_proxies_button, self.export_proxies_button):
                panel_layout.addWidget(button)
            panel_layout.addStretch()
            panel.setLayout(panel_layout)
            layout = QVBoxLayout()
            layout.addWidget(title)
            layout.addWidget(hint)
            layout.addWidget(panel, 1)
            page = QWidget()
            page.setLayout(layout)
            return page

        def _build_settings_page(self) -> QWidget:
            title = QLabel("Settings")
            title.setObjectName("pageTitle")
            panel = self._panel()
            panel_layout = QVBoxLayout()
            panel_title = QLabel("Local workspace")
            panel_title.setObjectName("sectionTitle")
            note = QLabel("Workspace data is stored in profiles.db plus data/<profile-id>/ under the selected workspace.")
            branch = QLabel("Use the feature/profile-manager-gui branch for local profile manager work.")
            note.setObjectName("muted")
            branch.setObjectName("muted")
            panel_layout.addWidget(panel_title)
            panel_layout.addWidget(note)
            panel_layout.addWidget(branch)
            panel_layout.addStretch()
            panel.setLayout(panel_layout)
            layout = QVBoxLayout()
            layout.addWidget(title)
            layout.addWidget(panel, 1)
            page = QWidget()
            page.setLayout(layout)
            return page

        def _connect_signals(self) -> None:
            self.sidebar.currentRowChanged.connect(self.pages.setCurrentIndex)
            self.open_workspace_button.clicked.connect(self.open_workspace)
            self.create_button.clicked.connect(self.create_profile)
            self.bulk_button.clicked.connect(self.bulk_create_profiles)
            self.load_dir_button.clicked.connect(self.load_profile_folder)
            self.proxy_button.clicked.connect(self.manage_proxies)
            self.proxy_page_button.clicked.connect(self.manage_proxies)
            self.table.itemChanged.connect(self.update_selection_display)
            self.table.itemSelectionChanged.connect(self.update_selection_display)
            self.table.cellClicked.connect(self.select_profile_row)
            self.diagnose_button.clicked.connect(self.diagnose_profile)
            self.diagnose_page_button.clicked.connect(self.diagnose_profile)
            self.ua_diagnose_button.clicked.connect(self.diagnose_profile)
            self.audio_diagnose_button.clicked.connect(self.audio_diagnose_profile)
            self.webgl_diagnose_button.clicked.connect(self.webgl_diagnose_profile)
            self.check_button.clicked.connect(self.check_fingerprint)
            self.check_page_button.clicked.connect(self.check_fingerprint)
            self.edit_button.clicked.connect(self.edit_profile)
            self.delete_button.clicked.connect(self.delete_profile)
            self.launch_button.clicked.connect(self.launch_selected_profile)
            self.stop_button.clicked.connect(self.stop_selected_profile)
            self.sync_geo_button.clicked.connect(self.sync_selected_profile_geo)
            self.sync_geo_page_button.clicked.connect(self.sync_selected_profile_geo)
            self.refresh_button.clicked.connect(self.refresh_profiles)
            self.proxy_refresh_button.clicked.connect(self.refresh_profiles)
            self.search.textChanged.connect(self.refresh_profiles)
            self.platform_filter.currentTextChanged.connect(self.refresh_profiles)
            self.status_filter.currentTextChanged.connect(self.refresh_profiles)
            self.import_profiles_button.clicked.connect(self.import_profiles_csv)
            self.export_profiles_button.clicked.connect(self.export_profiles_csv)
            self.export_selected_button.clicked.connect(self.export_selected_profiles_csv)
            self.export_selected_page_button.clicked.connect(self.export_selected_profiles_csv)
            self.import_proxies_button.clicked.connect(self.import_proxies_csv)
            self.export_proxies_button.clicked.connect(self.export_proxies_csv)
            self.launch_finished.connect(self._on_launch_finished)
            self.launch_failed.connect(self._on_launch_failed)

        def open_workspace(self) -> None:
            path = QFileDialog.getExistingDirectory(self, "Open Profile Workspace", str(self.store.root))
            if not path:
                return
            self.store = ProfileStore(path)
            self.workspace_label.setText(str(self.store.root))
            self.contexts.clear()
            self.refresh_profiles()

        def refresh_profiles(self) -> None:
            all_profiles = self.store.list_profiles()
            profiles = list(all_profiles)
            query = self.search.text().strip().lower()
            if query:
                profiles = [profile for profile in profiles if self._profile_matches_search(profile, query)]
            platform = self.platform_filter.currentText()
            if platform != "All platforms":
                profiles = [profile for profile in profiles if profile.platform == platform]
            status_filter = self.status_filter.currentText()
            if status_filter != "All statuses":
                want_running = status_filter == "Running"
                profiles = [profile for profile in profiles if (profile.id in self.contexts) == want_running]
            self.rows.clear()
            self.table.blockSignals(True)
            self.table.setRowCount(len(profiles))
            for row, profile in enumerate(profiles):
                self.rows[row] = profile.id
                status = "Running" if profile.id in self.contexts else "Stopped"
                proxy_label = profile.proxy_id or profile.proxy or "-"
                geo_label = " / ".join(value for value in (profile.timezone, profile.locale) if value) or "-"
                values = [
                    profile.name,
                    profile.id,
                    proxy_label,
                    profile.platform,
                    profile.fingerprint_profile or "Default",
                    profile.tags or "-",
                    geo_label,
                ]

                check_item = QTableWidgetItem()
                check_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                check_item.setCheckState(Qt.CheckState.Unchecked)
                check_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, 0, check_item)

                for offset, value in enumerate(values, start=1):
                    item = QTableWidgetItem(value)
                    if offset in (4, 8):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    if offset == 1:
                        item.setToolTip(profile.notes or profile.user_data_dir)
                    self.table.setItem(row, offset, item)

                status_label = QLabel(status)
                status_label.setObjectName("badgeRunning" if status == "Running" else "badgeStopped")
                status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                status_wrapper = QWidget()
                status_layout = QHBoxLayout()
                status_layout.setContentsMargins(0, 0, 0, 0)
                status_layout.addWidget(status_label)
                status_wrapper.setLayout(status_layout)
                self.table.setCellWidget(row, 8, status_wrapper)

                action_widget = QWidget()
                action_layout = QHBoxLayout()
                action_layout.setContentsMargins(0, 0, 0, 0)
                action_layout.setSpacing(6)
                open_button = QPushButton("Open" if status == "Stopped" else "Stop")
                edit_button = QPushButton("Edit")
                diagnose_button = QPushButton("Check")
                open_button.clicked.connect(lambda _checked=False, pid=profile.id: self.toggle_profile_from_row(pid))
                edit_button.clicked.connect(lambda _checked=False, pid=profile.id: self.edit_profile_from_row(pid))
                diagnose_button.clicked.connect(lambda _checked=False, pid=profile.id: self.diagnose_profile_by_id(pid))
                action_layout.addWidget(open_button)
                action_layout.addWidget(edit_button)
                action_layout.addWidget(diagnose_button)
                action_widget.setLayout(action_layout)
                self.table.setCellWidget(row, 9, action_widget)
                self.table.setRowHeight(row, 50)
            self.table.blockSignals(False)
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
            self.update_selection_display()
            self.refresh_proxy_table()
            self.stat_total.setText(str(len(all_profiles)))
            self.stat_running.setText(str(sum(1 for profile in all_profiles if profile.id in self.contexts)))
            self.stat_proxies.setText(str(len(self.store.list_proxies())))
            self.stat_workspace.setText("Active")
            self.update_selection_display()
            self.set_status(f"Loaded {len(profiles)} profile(s)")

        def checked_profile_ids(self) -> list[str]:
            profile_ids: list[str] = []
            for row, profile_id in self.rows.items():
                item = self.table.item(row, 0)
                if item and item.checkState() == Qt.CheckState.Checked:
                    profile_ids.append(profile_id)
            if profile_ids:
                return profile_ids
            return [self.rows[index.row()] for index in self.table.selectionModel().selectedRows() if index.row() in self.rows]

        def select_profile_row(self, row: int, _column: int) -> None:
            if row in self.rows:
                self.table.setCurrentCell(row, 1)
                self.table.selectRow(row)
                self.update_selection_display()

        def update_selection_display(self) -> None:
            selected_rows = {index.row() for index in self.table.selectionModel().selectedRows()}
            current_row = self.table.currentRow()
            if current_row in self.rows:
                selected_rows.add(current_row)
            checked_rows = {
                row for row in self.rows
                if (item := self.table.item(row, 0)) and item.checkState() == Qt.CheckState.Checked
            }
            active_rows = selected_rows | checked_rows
            selected_background = "#475569"
            selected_foreground = "#ffffff"
            for row in self.rows:
                is_active = row in active_rows
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    if item:
                        if is_active:
                            item.setBackground(QColor(selected_background))
                            item.setForeground(QColor(selected_foreground))
                        else:
                            item.setData(Qt.ItemDataRole.BackgroundRole, None)
                            item.setData(Qt.ItemDataRole.ForegroundRole, None)
                    widget = self.table.cellWidget(row, col)
                    if widget:
                        if is_active:
                            widget.setAutoFillBackground(True)
                            widget.setStyleSheet(
                                f"QWidget {{ background-color: {selected_background}; border: 0; margin: 0; padding: 0; }} "
                                "QPushButton { background: #334155; color: #f8fafc; "
                                "border: 1px solid #64748b; border-radius: 8px; padding: 6px 10px; }"
                            )
                        else:
                            widget.setAutoFillBackground(False)
                            widget.setStyleSheet(
                                "QWidget { background-color: transparent; border: 0; margin: 0; padding: 0; } "
                                "QPushButton { background: #1e293b; color: #e2e8f0; "
                                "border: 1px solid #334155; border-radius: 8px; padding: 6px 10px; }"
                            )
                        for child in widget.findChildren(QLabel):
                            child.setStyleSheet("background-color: transparent; color: #ffffff; border-radius: 0; padding: 0; font-weight: 800;" if is_active else "")
            count = len(self.checked_profile_ids())
            self.selected_count_label.setText(f"{count} selected" if count else "No profiles selected")
            if count:
                self.set_status(f"Selected {count} profile(s)")

        def _profile_matches_search(self, profile: Profile, query: str) -> bool:
            values = (
                profile.id,
                profile.name,
                profile.fingerprint_profile or "",
                profile.proxy_id or "",
                profile.proxy or "",
                profile.timezone or "",
                profile.locale or "",
                profile.platform,
                profile.tags or "",
                profile.notes or "",
            )
            return any(query in str(value).lower() for value in values)

        def refresh_proxy_table(self) -> None:
            proxies = self.store.list_proxies()
            self.proxy_table.setRowCount(len(proxies))
            for row, proxy in enumerate(proxies):
                values = [
                    proxy.id,
                    proxy.name,
                    proxy.server,
                    proxy.exit_ip or "-",
                    proxy.timezone or "-",
                    proxy.locale or "-",
                    proxy.status or "-",
                ]
                for col, value in enumerate(values):
                    self.proxy_table.setItem(row, col, QTableWidgetItem(value))

        def create_profile(self) -> None:
            dialog = ProfileDialog(self, require_id=True, proxies=self.store.list_proxies())
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            values = dialog.values()
            try:
                profile = self.store.create_profile(**values)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Created profile {profile.id}")

        def bulk_create_profiles(self) -> None:
            dialog = BulkCreateDialog(self, proxies=self.store.list_proxies())
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            try:
                profiles = self.store.bulk_create_profiles(**dialog.values())
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Created {len(profiles)} profiles")

        def load_profile_folder(self) -> None:
            path = QFileDialog.getExistingDirectory(self, "Load Existing Profile Folder", str(self.store.root))
            if not path:
                return
            dialog = ProfileDialog(self, require_id=True, proxies=self.store.list_proxies())
            dialog.id.setText(Path(path).name)
            dialog.name.setText(Path(path).name)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            values = dialog.values()
            profile_id = values.pop("profile_id")
            try:
                profile = self.store.load_existing_profile_dir(path, profile_id=profile_id, **values)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Loaded profile folder as {profile.id}")

        def edit_profile(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            self._edit_profile(profile)

        def edit_profile_from_row(self, profile_id: str) -> None:
            try:
                profile = self.store.get_profile(profile_id)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self._edit_profile(profile)

        def _edit_profile(self, profile: Profile) -> None:
            dialog = ProfileDialog(self, profile, proxies=self.store.list_proxies())
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            values = dialog.values()
            values.pop("profile_id", None)
            try:
                updated = self.store.update_profile(profile.id, **values)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Updated profile {updated.id}")

        def delete_profile(self) -> None:
            profile_ids = self.checked_profile_ids()
            if not profile_ids:
                profile = self.selected_profile()
                if profile is None:
                    return
                profile_ids = [profile.id]
            label = ", ".join(profile_ids[:5])
            if len(profile_ids) > 5:
                label += f", +{len(profile_ids) - 5} more"
            confirm = QMessageBox.question(self, "Delete profile", f"Delete {len(profile_ids)} profile(s) from the manager?\n{label}")
            if confirm != QMessageBox.StandardButton.Yes:
                return
            delete_data = QMessageBox.question(self, "Delete profile data", "Also delete cookies, localStorage, cache, and profile data folders?") == QMessageBox.StandardButton.Yes
            deleted_ids: list[str] = []
            try:
                for profile_id in profile_ids:
                    deleted = self.store.delete_profile(profile_id, delete_data=delete_data)
                    deleted_ids.append(deleted.id)
                    self.contexts.pop(deleted.id, None)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Deleted {len(deleted_ids)} profile(s)")

        def launch_selected_profile(self) -> None:
            profile_ids = self.checked_profile_ids()
            if profile_ids:
                for profile_id in profile_ids:
                    self.launch_profile_by_id(profile_id)
                return
            profile = self.selected_profile()
            if profile is None:
                return
            self.launch_profile_by_id(profile.id)

        def launch_profile_by_id(self, profile_id: str) -> None:
            if profile_id in self.contexts:
                self.set_status(f"Profile {profile_id} is already running")
                return
            url = self.url.text().strip() or None
            geoip = True if self.geoip.isChecked() else None
            self.set_status(f"Launching {profile_id}...")
            thread = threading.Thread(target=self._launch_profile_worker, args=(profile_id, url, geoip), daemon=True)
            thread.start()

        def toggle_profile_from_row(self, profile_id: str) -> None:
            if profile_id in self.contexts:
                self.stop_profile_by_id(profile_id)
            else:
                self.launch_profile_by_id(profile_id)

        def _launch_profile_worker(self, profile_id: str, url: str | None, geoip: bool | None) -> None:
            context = None
            try:
                from .browser import launch_persistent_context

                profile = self.store.get_profile(profile_id)
                overrides = {}
                if geoip is not None:
                    overrides["geoip"] = geoip
                kwargs = self.store.build_profile_launch_kwargs(profile, **overrides)
                context = launch_persistent_context(profile.user_data_dir, **kwargs)
                if url:
                    self._open_url_in_existing_page(context, url)
                self.launch_finished.emit(profile_id, context)
            except Exception as exc:
                if context is not None:
                    try:
                        context.close()
                    except Exception:
                        pass
                self.launch_failed.emit(profile_id, str(exc))

        def _open_url_in_existing_page(self, context: Any, url: str) -> None:
            pages = list(getattr(context, "pages", []) or [])
            blank_pages = [page for page in pages if getattr(page, "url", "") in ("", "about:blank")]
            page = context.new_page()
            page.goto(url)
            for blank_page in blank_pages:
                if blank_page is not page:
                    try:
                        blank_page.close()
                    except Exception:
                        pass

        def stop_selected_profile(self) -> None:
            profile_ids = self.checked_profile_ids()
            if profile_ids:
                for profile_id in profile_ids:
                    self.stop_profile_by_id(profile_id)
                return
            profile = self.selected_profile()
            if profile is None:
                return
            self.stop_profile_by_id(profile.id)

        def stop_profile_by_id(self, profile_id: str) -> None:
            context = self.contexts.pop(profile_id, None)
            if context is None:
                self.set_status(f"Profile {profile_id} is not running in this GUI session")
                return
            try:
                context.close()
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Stopped profile {profile_id}")

        def sync_selected_profile_geo(self) -> None:
            profile_ids = self.checked_profile_ids()
            if not profile_ids:
                profile = self.selected_profile()
                if profile is None:
                    return
                profile_ids = [profile.id]
            synced_count = 0
            try:
                for profile_id in profile_ids:
                    self.store.sync_profile_geo(profile_id)
                    synced_count += 1
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Synced timezone/locale for {synced_count} profile(s)")

        def import_profiles_csv(self) -> None:
            path, _ = QFileDialog.getOpenFileName(self, "Import Profiles CSV", str(self.store.root), "CSV files (*.csv);;All files (*)")
            if not path:
                return
            try:
                profiles = self.store.import_profiles_csv(path)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Imported {len(profiles)} profile(s)")

        def export_profiles_csv(self) -> None:
            path, _ = QFileDialog.getSaveFileName(self, "Export Profiles CSV", str(self.store.root / "profiles.csv"), "CSV files (*.csv);;All files (*)")
            if not path:
                return
            try:
                self.store.export_profiles_csv(path)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.set_status(f"Exported profiles to {path}")

        def export_selected_profiles_csv(self) -> None:
            profile_ids = self.checked_profile_ids()
            if not profile_ids:
                self.set_status("Select profiles to export first")
                return
            path, _ = QFileDialog.getSaveFileName(self, "Export Selected Profiles CSV", str(self.store.root / "selected-profiles.csv"), "CSV files (*.csv);;All files (*)")
            if not path:
                return
            fields = ["id", "name", "proxy_id", "proxy", "timezone", "locale", "platform", "fingerprint_profile", "headless", "humanize", "tags", "notes", "data_path"]
            try:
                import csv

                with Path(path).open("w", newline="", encoding="utf-8") as fh:
                    writer = csv.DictWriter(fh, fieldnames=fields)
                    writer.writeheader()
                    for profile_id in profile_ids:
                        data = self.store.get_profile(profile_id).to_dict()
                        writer.writerow({field: data.get(field) for field in fields})
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.set_status(f"Exported {len(profile_ids)} selected profile(s) to {path}")

        def import_proxies_csv(self) -> None:
            path, _ = QFileDialog.getOpenFileName(self, "Import Proxies CSV", str(self.store.root), "CSV files (*.csv);;All files (*)")
            if not path:
                return
            try:
                proxies = self.store.import_proxies_csv(path)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Imported {len(proxies)} proxy/proxies")

        def export_proxies_csv(self) -> None:
            path, _ = QFileDialog.getSaveFileName(self, "Export Proxies CSV", str(self.store.root / "proxies.csv"), "CSV files (*.csv);;All files (*)")
            if not path:
                return
            include = QMessageBox.question(self, "Export proxy passwords", "Include proxy passwords in the CSV export?") == QMessageBox.StandardButton.Yes
            try:
                self.store.export_proxies_csv(path, include_passwords=include)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.set_status(f"Exported proxies to {path}")

        def manage_proxies(self) -> None:
            dialog = QDialog(self)
            dialog.setWindowTitle("Proxy Manager")
            table = QTableWidget(0, 7)
            table.setHorizontalHeaderLabels(["ID", "Name", "Server", "Exit IP", "TZ", "Locale", "Status"])
            table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            proxy_ids: dict[int, str] = {}

            def refresh_proxy_rows() -> None:
                proxies = self.store.list_proxies()
                proxy_ids.clear()
                table.setRowCount(len(proxies))
                for row, proxy in enumerate(proxies):
                    proxy_ids[row] = proxy.id
                    values = [
                        proxy.id,
                        proxy.name,
                        proxy.server,
                        proxy.exit_ip or "-",
                        proxy.timezone or "-",
                        proxy.locale or "-",
                        proxy.status or "-",
                    ]
                    for col, value in enumerate(values):
                        table.setItem(row, col, QTableWidgetItem(value))

            def selected_proxy_id() -> str | None:
                row = table.currentRow()
                if row < 0 or row not in proxy_ids:
                    QMessageBox.information(dialog, "Proxy Manager", "Select a proxy first")
                    return None
                return proxy_ids[row]

            def add_proxy() -> None:
                proxy_dialog = ProxyDialog(dialog)
                if proxy_dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                try:
                    self.store.create_proxy(**proxy_dialog.values())
                except Exception as exc:
                    QMessageBox.critical(dialog, "Proxy Manager", str(exc))
                    return
                refresh_proxy_rows()
                self.refresh_profiles()

            def edit_proxy() -> None:
                proxy_id = selected_proxy_id()
                if not proxy_id:
                    return
                proxy = self.store.get_proxy(proxy_id)
                proxy_dialog = ProxyDialog(dialog, proxy)
                if proxy_dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                values = proxy_dialog.values()
                values.pop("proxy_id", None)
                try:
                    self.store.update_proxy(proxy_id, **values)
                except Exception as exc:
                    QMessageBox.critical(dialog, "Proxy Manager", str(exc))
                    return
                refresh_proxy_rows()
                self.refresh_profiles()

            def check_proxy() -> None:
                proxy_id = selected_proxy_id()
                if not proxy_id:
                    return
                try:
                    proxy = self.store.check_proxy(proxy_id, save=True)
                except Exception as exc:
                    QMessageBox.critical(dialog, "Proxy Manager", str(exc))
                    return
                refresh_proxy_rows()
                self.set_status(f"Checked proxy {proxy.id}: {proxy.status}")

            def delete_proxy() -> None:
                proxy_id = selected_proxy_id()
                if not proxy_id:
                    return
                confirm = QMessageBox.question(dialog, "Delete proxy", f"Delete proxy '{proxy_id}' and unassign it from profiles?")
                if confirm != QMessageBox.StandardButton.Yes:
                    return
                try:
                    self.store.delete_proxy(proxy_id)
                except Exception as exc:
                    QMessageBox.critical(dialog, "Proxy Manager", str(exc))
                    return
                refresh_proxy_rows()
                self.refresh_profiles()

            add_button = QPushButton("Add")
            edit_button = QPushButton("Edit")
            check_button = QPushButton("Check")
            delete_button = QPushButton("Delete")
            close_button = QPushButton("Close")
            add_button.clicked.connect(add_proxy)
            edit_button.clicked.connect(edit_proxy)
            check_button.clicked.connect(check_proxy)
            delete_button.clicked.connect(delete_proxy)
            close_button.clicked.connect(dialog.accept)
            toolbar = QHBoxLayout()
            for button in (add_button, edit_button, check_button, delete_button):
                toolbar.addWidget(button)
            toolbar.addStretch()
            toolbar.addWidget(close_button)
            layout = QVBoxLayout()
            layout.addLayout(toolbar)
            layout.addWidget(table)
            dialog.setLayout(layout)
            dialog.resize(980, 560)
            refresh_proxy_rows()
            dialog.exec()

        def diagnose_profile(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            self.show_profile_diagnostics(profile)

        def diagnose_profile_by_id(self, profile_id: str) -> None:
            try:
                profile = self.store.get_profile(profile_id)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.show_profile_diagnostics(profile)

        def show_profile_diagnostics(self, profile: Profile) -> None:
            try:
                kwargs = self.store.build_profile_launch_kwargs(profile)
            except Exception as exc:
                self.show_error(str(exc))
                return
            from .user_agent import get_chromium_version_for_user_agent

            lines = [
                f"ID: {profile.id}",
                f"Name: {profile.name}",
                f"Fingerprint: {profile.fingerprint_profile or '-'}",
                f"Platform: {profile.platform}",
                f"Proxy ID: {profile.proxy_id or '-'}",
                f"Proxy: {kwargs.get('proxy') or profile.proxy or '-'}",
                f"Timezone: {kwargs.get('timezone') or profile.timezone or '-'}",
                f"Locale: {kwargs.get('locale') or profile.locale or '-'}",
                f"Viewport: {kwargs.get('viewport') if 'viewport' in kwargs else 'natural'}",
                f"Headless: {kwargs.get('headless')}",
                f"Chromium: {get_chromium_version_for_user_agent()}",
                f"User-Agent: {kwargs.get('user_agent') or '-'}",
                f"Runtime patch: {'enabled' if kwargs.get('platform_init_script') else 'disabled'}",
                "Client Hints Headers:",
                *(f"  {key}: {value}" for key, value in (kwargs.get("extra_http_headers") or {}).items()),
                "Args:",
                *(f"  {arg}" for arg in kwargs.get("args", [])),
            ]
            storage = self._measure_profile_storage(profile)
            if storage:
                lines.extend(["", "Storage diagnostics:", *(f"  {key}: {value}" for key, value in storage.items())])
            QMessageBox.information(self, "Profile diagnostics", "\n".join(lines))

        def _measure_profile_storage(self, profile: Profile) -> dict[str, Any] | None:
            context = None
            try:
                from .browser import launch_persistent_context

                kwargs = self.store.build_profile_launch_kwargs(profile)
                context = launch_persistent_context(profile.user_data_dir, **kwargs)
                pages = list(getattr(context, "pages", []) or [])
                page = pages[0] if pages else context.new_page()
                page.goto("about:blank")
                return page.evaluate(
                    """async () => {
                      const result = {
                        cookieEnabled: navigator.cookieEnabled,
                        language: navigator.language,
                        languages: Array.from(navigator.languages || []),
                        maxTouchPoints: navigator.maxTouchPoints,
                        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
                        userAgent: navigator.userAgent,
                      };
                      try {
                        localStorage.setItem('__cloakbrowser_storage_test__', 'ok');
                        result.localStorage = localStorage.getItem('__cloakbrowser_storage_test__') === 'ok' ? 'ok' : 'mismatch';
                        localStorage.removeItem('__cloakbrowser_storage_test__');
                      } catch (error) {
                        result.localStorage = `error: ${error && error.message ? error.message : error}`;
                      }
                      try {
                        const estimate = await navigator.storage.estimate();
                        result.storageUsage = estimate.usage;
                        result.storageQuota = estimate.quota;
                        result.storageUsageDetails = JSON.stringify(estimate.usageDetails || {});
                      } catch (error) {
                        result.storageEstimate = `error: ${error && error.message ? error.message : error}`;
                      }
                      try {
                        result.storagePersisted = navigator.storage && navigator.storage.persisted ? await navigator.storage.persisted() : 'unsupported';
                      } catch (error) {
                        result.storagePersisted = `error: ${error && error.message ? error.message : error}`;
                      }
                      result.fileSystem = await new Promise((resolve) => {
                        try {
                          if (!window.webkitRequestFileSystem) {
                            resolve('unsupported');
                            return;
                          }
                          window.webkitRequestFileSystem(window.TEMPORARY, 1024, () => resolve('ok'), (error) => resolve(`error: ${error && error.name ? error.name : error}`));
                        } catch (error) {
                          resolve(`error: ${error && error.message ? error.message : error}`);
                        }
                      });
                      result.indexedDB = await new Promise((resolve) => {
                        try {
                          const request = indexedDB.open('__cloakbrowser_storage_test__', 1);
                          request.onerror = () => resolve(`error: ${request.error && request.error.message ? request.error.message : request.error}`);
                          request.onsuccess = () => {
                            request.result.close();
                            indexedDB.deleteDatabase('__cloakbrowser_storage_test__');
                            resolve('ok');
                          };
                        } catch (error) {
                          resolve(`error: ${error && error.message ? error.message : error}`);
                        }
                      });
                      return result;
                    }"""
                )
            except Exception as exc:
                return {"error": str(exc)}
            finally:
                if context is not None:
                    try:
                        context.close()
                    except Exception:
                        pass

        def audio_diagnose_profile(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            self.set_status(f"Measuring audio fingerprint for {profile.id}...")
            try:
                from .browser import launch_persistent_context

                kwargs = self.store.build_profile_launch_kwargs(profile)
                context = launch_persistent_context(profile.user_data_dir, **kwargs)
                try:
                    page = context.new_page()
                    page.goto("about:blank")
                    result = page.evaluate(
                        """async () => {
                          const ctx = new OfflineAudioContext(1, 5000, 44100);
                          const osc = ctx.createOscillator();
                          const compressor = ctx.createDynamicsCompressor();
                          osc.type = 'triangle';
                          osc.frequency.value = 10000;
                          osc.connect(compressor);
                          compressor.connect(ctx.destination);
                          osc.start(0);
                          const buffer = await ctx.startRendering();
                          const data = buffer.getChannelData(0);
                          let denseSum = 0;
                          let nonZeroSamples = 0;
                          let minSample = Infinity;
                          let maxSample = -Infinity;
                          for (let i = 0; i < data.length; i++) {
                            const value = data[i];
                            denseSum += Math.abs(value);
                            if (value !== 0) nonZeroSamples += 1;
                            if (value < minSample) minSample = value;
                            if (value > maxSample) maxSample = value;
                          }
                          return { sampleRate: ctx.sampleRate, length: data.length, denseSum, nonZeroSamples, minSample, maxSample, status: denseSum > 0 && nonZeroSamples > 0 ? 'ok' : 'zero-output' };
                        }"""
                    )
                finally:
                    context.close()
            except Exception as exc:
                self.show_error(str(exc))
                return
            QMessageBox.information(self, "Audio diagnostics", "\n".join(f"{key}: {value}" for key, value in result.items()))
            self.set_status(f"Measured audio fingerprint for {profile.id}")

        def webgl_diagnose_profile(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            self.set_status(f"Measuring WebGL for {profile.id}...")
            try:
                from .browser import launch_persistent_context

                kwargs = self.store.build_profile_launch_kwargs(profile)
                context = launch_persistent_context(profile.user_data_dir, **kwargs)
                try:
                    page = context.new_page()
                    page.goto("about:blank")
                    result = page.evaluate(
                        """async () => {
                          const canvas = document.createElement('canvas');
                          const gl = canvas.getContext('webgl2') || canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
                          if (!gl) return {webgl: 'unavailable'};
                          const debug = gl.getExtension('WEBGL_debug_renderer_info');
                          const shaderPrecision = (type, precision) => {
                            const value = gl.getShaderPrecisionFormat(type, precision);
                            return value ? {rangeMin: value.rangeMin, rangeMax: value.rangeMax, precision: value.precision} : null;
                          };
                          const result = {
                            contextType: gl.constructor && gl.constructor.name,
                            version: gl.getParameter(gl.VERSION),
                            shadingLanguageVersion: gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
                            vendor: gl.getParameter(gl.VENDOR),
                            renderer: gl.getParameter(gl.RENDERER),
                            unmaskedVendor: debug ? gl.getParameter(debug.UNMASKED_VENDOR_WEBGL) : 'unavailable',
                            unmaskedRenderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : 'unavailable',
                            maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
                            maxViewportDims: Array.from(gl.getParameter(gl.MAX_VIEWPORT_DIMS) || []),
                            maxVertexAttribs: gl.getParameter(gl.MAX_VERTEX_ATTRIBS),
                            maxVaryingVectors: gl.getParameter(gl.MAX_VARYING_VECTORS),
                            maxFragmentUniformVectors: gl.getParameter(gl.MAX_FRAGMENT_UNIFORM_VECTORS),
                            maxVertexUniformVectors: gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS),
                            aliasedLineWidthRange: Array.from(gl.getParameter(gl.ALIASED_LINE_WIDTH_RANGE) || []),
                            aliasedPointSizeRange: Array.from(gl.getParameter(gl.ALIASED_POINT_SIZE_RANGE) || []),
                            highFloatFragment: shaderPrecision(gl.FRAGMENT_SHADER, gl.HIGH_FLOAT),
                            highFloatVertex: shaderPrecision(gl.VERTEX_SHADER, gl.HIGH_FLOAT),
                            extensionCount: (gl.getSupportedExtensions() || []).length,
                            extensions: (gl.getSupportedExtensions() || []).join(', '),
                            webgpu: navigator.gpu ? 'available' : 'not support',
                            screen: `${screen.width}x${screen.height}`,
                            dpr: devicePixelRatio,
                          };
                          if (navigator.gpu && navigator.gpu.requestAdapter) {
                            try {
                              const adapter = await navigator.gpu.requestAdapter();
                              result.webgpuAdapter = adapter ? 'available' : 'none';
                            } catch (error) {
                              result.webgpuAdapter = `error: ${error && error.message ? error.message : error}`;
                            }
                          }
                          return result;
                        }"""
                    )
                finally:
                    context.close()
            except Exception as exc:
                self.show_error(str(exc))
                return
            QMessageBox.information(self, "WebGL diagnostics", "\n".join(f"{key}: {value}" for key, value in result.items()))
            self.set_status(f"Measured WebGL for {profile.id}")

        def check_fingerprint(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            url, ok = QInputDialog.getText(self, "Check Fingerprint", "Check URL", text=DEFAULT_CHECK_URL)
            if not ok:
                return
            self.url.setText(url.strip())
            self.launch_selected_profile()

        def selected_profile(self) -> Profile | None:
            row = self.table.currentRow()
            if row < 0 or row not in self.rows:
                self.set_status("Select a profile first")
                return None
            try:
                return self.store.get_profile(self.rows[row])
            except Exception as exc:
                self.show_error(str(exc))
                return None

        def _on_launch_finished(self, profile_id: str, context: Any) -> None:
            self.contexts[profile_id] = context
            self.refresh_profiles()
            self.set_status(f"Launched profile {profile_id}")

        def _on_launch_failed(self, profile_id: str, message: str) -> None:
            self.contexts.pop(profile_id, None)
            self.refresh_profiles()
            self.show_error(message)

        def set_status(self, message: str) -> None:
            self.status.setText(message)

        def show_error(self, message: str) -> None:
            self.set_status(f"Error: {message}")
            QMessageBox.critical(self, "CloakBrowser", message)

        def closeEvent(self, event: Any) -> None:
            for context in list(self.contexts.values()):
                try:
                    context.close()
                except Exception:
                    pass
            self.contexts.clear()
            event.accept()


    def run_profile_gui(workspace: str | None = None) -> None:
        app = QApplication.instance() or QApplication(sys.argv)
        window = ProfileManagerApp(workspace)
        window.show()
        app.exec()
