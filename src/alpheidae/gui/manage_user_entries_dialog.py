"""Manage User Entries dialog (v1.6 Item 10 follow-on).

Lists, exports, deletes, and opens-in-editor user-saved gun and armor YAML
files from `<user_data_root>/guns/` and `<user_data_root>/armors/`.

Edit-in-app is intentionally not implemented — the historian can use the
"Open in editor" action which launches the system default text editor on
the YAML file. After saving, F5 (Data → Reload Data) refreshes the
in-memory registry.

With gratitude to Nathan Okun for sharing his work.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from alpheidae.data.packaging import on_disk_path, user_data_root
from alpheidae.data.user_data_io import list_user_armors, list_user_guns


def _open_in_default_editor(path: Path) -> None:
    """Launch the system default text editor on a YAML file.

    Windows: `os.startfile`. macOS: `open`. Linux: `xdg-open`. Best-effort.

    The editor is another program: installed from the Microsoft Store, this
    one sees its user data under %APPDATA%, but the files are elsewhere on
    disk (`packaging.on_disk_path`), and that is the path the editor needs.
    """
    path = on_disk_path(path)
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class ManageUserEntriesDialog(QDialog):
    """List/export/delete/open-in-editor for user-saved guns and armors.

    `load_warnings` are the problems the loader found in the user data
    (`RegistryBundle.user_data_warnings`). A file listed here may not be in
    the registry at all — it failed to load — and this is where its reason
    is shown next to it. The list is as of the last load: after fixing a
    file, reload (F5) and reopen this dialog.
    """

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        load_warnings: Sequence[str] = (),
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Manage User Entries")
        self.resize(640, 520)
        self.setSizeGripEnabled(True)

        layout = QVBoxLayout(self)
        self._root = user_data_root()

        header = QLabel(
            f"User data directory:\n  {on_disk_path(self._root)}\n\n"
            "Use the buttons below to manage your saved guns and armors. "
            "Editing in-app is via the system editor; after saving, press "
            "F5 in the main window to reload."
        )
        header.setWordWrap(True)
        layout.addWidget(header)

        self._warnings_box = QPlainTextEdit()
        self._warnings_box.setReadOnly(True)
        self._warnings_box.setMaximumHeight(110)
        self._warnings_box.setVisible(bool(load_warnings))
        if load_warnings:
            warnings_label = QLabel(
                f"{len(load_warnings)} problem(s) found when the user data "
                "was last loaded. An entry named here is not used, or not "
                "used as written, until it is fixed:"
            )
            warnings_label.setWordWrap(True)
            # A text colour is only ever set together with its own background
            # (red on the window colour is unreadable on a dark theme).
            warnings_label.setStyleSheet(
                "background:#fee; color:#900; border:1px solid #c66; "
                "padding:6px; font-weight:600;"
            )
            layout.addWidget(warnings_label)
            self._warnings_box.setPlainText("\n".join(f"• {w}" for w in load_warnings))
        layout.addWidget(self._warnings_box)

        self._tabs = QTabWidget()
        self._guns_list = QListWidget()
        self._armors_list = QListWidget()
        self._tabs.addTab(self._build_pane(self._guns_list, "guns"), "Guns")
        self._tabs.addTab(self._build_pane(self._armors_list, "armors"), "Armors")
        layout.addWidget(self._tabs, 1)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        button_box.accepted.connect(self.accept)
        layout.addWidget(button_box)

        self._refresh_lists()

    def _build_pane(self, list_widget: QListWidget, kind: str) -> QWidget:
        """Build the per-tab pane with a list and action buttons."""
        pane = QWidget()
        outer = QVBoxLayout(pane)
        outer.addWidget(list_widget, 1)

        buttons = QHBoxLayout()
        open_btn = QPushButton("Open in editor")
        export_btn = QPushButton("Export…")
        delete_btn = QPushButton("Delete")
        refresh_btn = QPushButton("Refresh")

        open_btn.clicked.connect(lambda: self._on_open(list_widget))
        export_btn.clicked.connect(lambda: self._on_export(list_widget))
        delete_btn.clicked.connect(lambda: self._on_delete(list_widget, kind))
        refresh_btn.clicked.connect(self._refresh_lists)

        buttons.addWidget(open_btn)
        buttons.addWidget(export_btn)
        buttons.addWidget(delete_btn)
        buttons.addStretch()
        buttons.addWidget(refresh_btn)
        outer.addLayout(buttons)
        return pane

    def _refresh_lists(self) -> None:
        """Re-scan user_data_root and repopulate both lists."""
        self._guns_list.clear()
        for path in list_user_guns(self._root):
            item = QListWidgetItem(path.stem)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            self._guns_list.addItem(item)
        self._armors_list.clear()
        for path in list_user_armors(self._root):
            item = QListWidgetItem(path.stem)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            self._armors_list.addItem(item)

    def _selected_path(self, list_widget: QListWidget) -> Path | None:
        item = list_widget.currentItem()
        if item is None:
            QMessageBox.information(self, "No selection", "Select an entry first.")
            return None
        return Path(item.data(Qt.ItemDataRole.UserRole))

    def _on_open(self, list_widget: QListWidget) -> None:
        path = self._selected_path(list_widget)
        if path is None:
            return
        try:
            _open_in_default_editor(path)
        except OSError as e:
            QMessageBox.critical(
                self, "Open failed",
                f"Could not open {path}:\n{e}",
            )

    def _on_export(self, list_widget: QListWidget) -> None:
        path = self._selected_path(list_widget)
        if path is None:
            return
        target_str, _ = QFileDialog.getSaveFileName(
            self, "Export YAML", path.name, "YAML (*.yaml *.yml);;All Files (*)",
        )
        if not target_str:
            return
        target = Path(target_str)
        try:
            shutil.copyfile(path, target)
        except OSError as e:
            QMessageBox.critical(self, "Export failed", str(e))
            return
        QMessageBox.information(self, "Exported", f"Wrote:\n{target}")

    def _on_delete(self, list_widget: QListWidget, kind: str) -> None:
        path = self._selected_path(list_widget)
        if path is None:
            return
        confirm = QMessageBox.question(
            self, "Confirm delete",
            f"Delete user-saved {kind[:-1]} {path.stem!r}?\n\n"
            f"File: {path}\n\n"
            "This cannot be undone (the YAML will be removed from disk). "
            "The curated registry entries are unaffected. After deletion "
            "press F5 in the main window to refresh dropdowns.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            path.unlink()
        except OSError as e:
            QMessageBox.critical(self, "Delete failed", str(e))
            return
        self._refresh_lists()
