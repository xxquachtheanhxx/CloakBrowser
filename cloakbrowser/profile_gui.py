"""PyQt6 desktop profile manager for CloakBrowser."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Any

from .profiles import Profile, ProfileStore, get_profile_workspace

try:
    from PyQt6.QtCore import Qt, pyqtSignal
    from PyQt6.QtWidgets import (
        QApplication,
        QCheckBox,
        QComboBox,
        QDialog,
        QFileDialog,
        QFormLayout,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QSpinBox,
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
        def __init__(self, parent: QWidget | None = None, profile: Profile | None = None, require_id: bool = False) -> None:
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
                "headless": self.headless.isChecked(),
                "humanize": self.humanize.isChecked(),
                "notes": self.notes.toPlainText().strip() or None,
            }


    class BulkCreateDialog(QDialog):
        def __init__(self, parent: QWidget | None = None) -> None:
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
                "headless": self.headless.isChecked(),
                "humanize": self.humanize.isChecked(),
                "notes": self.notes.toPlainText().strip() or None,
            }


    class ProfileManagerApp(QMainWindow):
        launch_finished = pyqtSignal(str)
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
            self.edit_button = QPushButton("Edit")
            self.delete_button = QPushButton("Delete")
            self.launch_button = QPushButton("Launch")
            self.stop_button = QPushButton("Stop")
            self.refresh_button = QPushButton("Refresh")

            workspace_row = QHBoxLayout()
            workspace_row.addWidget(QLabel("Workspace"))
            workspace_row.addWidget(self.workspace_label, 1)
            workspace_row.addWidget(self.open_workspace_button)

            toolbar = QHBoxLayout()
            for button in (self.create_button, self.bulk_button, self.load_dir_button, self.edit_button, self.delete_button, self.launch_button, self.stop_button, self.refresh_button):
                toolbar.addWidget(button)
            toolbar.addStretch()

            self.url = QLineEdit()
            self.url.setPlaceholderText("Optional URL to open on launch")
            self.geoip = QCheckBox("GeoIP at launch")
            launch_options = QHBoxLayout()
            launch_options.addWidget(QLabel("URL"))
            launch_options.addWidget(self.url)
            launch_options.addWidget(self.geoip)

            self.table = QTableWidget(0, 9)
            self.table.setHorizontalHeaderLabels(["ID", "Name", "Data Path", "Proxy", "Platform", "Headless", "Humanize", "Notes", "Status"])
            self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

            self.status = QLabel("Ready")
            layout = QVBoxLayout()
            layout.addLayout(workspace_row)
            layout.addLayout(toolbar)
            layout.addLayout(launch_options)
            layout.addWidget(self.table)
            layout.addWidget(self.status)
            root = QWidget()
            root.setLayout(layout)
            self.setCentralWidget(root)
            self.resize(1280, 700)

        def _connect_signals(self) -> None:
            self.open_workspace_button.clicked.connect(self.open_workspace)
            self.create_button.clicked.connect(self.create_profile)
            self.bulk_button.clicked.connect(self.bulk_create_profiles)
            self.load_dir_button.clicked.connect(self.load_profile_folder)
            self.edit_button.clicked.connect(self.edit_profile)
            self.delete_button.clicked.connect(self.delete_profile)
            self.launch_button.clicked.connect(self.launch_selected_profile)
            self.stop_button.clicked.connect(self.stop_selected_profile)
            self.refresh_button.clicked.connect(self.refresh_profiles)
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
            profiles = self.store.list_profiles()
            self.rows.clear()
            self.table.setRowCount(len(profiles))
            for row, profile in enumerate(profiles):
                self.rows[row] = profile.id
                status = "Running" if profile.id in self.contexts else "Stopped"
                values = [
                    profile.id,
                    profile.name,
                    profile.user_data_dir,
                    profile.proxy or "-",
                    profile.platform,
                    str(profile.headless),
                    str(profile.humanize),
                    profile.notes or "-",
                    status,
                ]
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if col in (5, 6, 8):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, col, item)
            self.set_status(f"Loaded {len(profiles)} profile(s)")

        def create_profile(self) -> None:
            dialog = ProfileDialog(self, require_id=True)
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
            dialog = BulkCreateDialog(self)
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
            dialog = ProfileDialog(self, require_id=True)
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
            dialog = ProfileDialog(self, profile)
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
            profile = self.selected_profile()
            if profile is None:
                return
            confirm = QMessageBox.question(self, "Delete profile", f"Delete profile '{profile.id}' from the manager?")
            if confirm != QMessageBox.StandardButton.Yes:
                return
            delete_data = QMessageBox.question(self, "Delete profile data", "Also delete cookies, localStorage, cache, and profile data folder?") == QMessageBox.StandardButton.Yes
            try:
                deleted = self.store.delete_profile(profile.id, delete_data=delete_data)
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.contexts.pop(deleted.id, None)
            self.refresh_profiles()
            self.set_status(f"Deleted profile {deleted.id}")

        def launch_selected_profile(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            if profile.id in self.contexts:
                self.set_status(f"Profile {profile.id} is already running")
                return
            url = self.url.text().strip() or None
            geoip = self.geoip.isChecked()
            self.set_status(f"Launching {profile.id}...")
            thread = threading.Thread(target=self._launch_profile_worker, args=(profile.id, url, geoip), daemon=True)
            thread.start()

        def _launch_profile_worker(self, profile_id: str, url: str | None, geoip: bool) -> None:
            try:
                from .profiles import build_profile_launch_kwargs
                from .browser import launch_persistent_context

                profile = self.store.get_profile(profile_id)
                kwargs = build_profile_launch_kwargs(profile, geoip=geoip)
                context = launch_persistent_context(profile.user_data_dir, **kwargs)
                if url:
                    pages = context.pages
                    page = pages[0] if pages else context.new_page()
                    page.goto(url)
                self.contexts[profile_id] = context
                self.launch_finished.emit(profile_id)
            except Exception as exc:
                self.launch_failed.emit(profile_id, str(exc))

        def stop_selected_profile(self) -> None:
            profile = self.selected_profile()
            if profile is None:
                return
            context = self.contexts.pop(profile.id, None)
            if context is None:
                self.set_status(f"Profile {profile.id} is not running in this GUI session")
                return
            try:
                context.close()
            except Exception as exc:
                self.show_error(str(exc))
                return
            self.refresh_profiles()
            self.set_status(f"Stopped profile {profile.id}")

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

        def _on_launch_finished(self, profile_id: str) -> None:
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
