import os

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app import icons
from app.theme import set_state
from app.widgets.common import Segmented, chip, icon_bubble, icon_button, label, pill

from app.threads import InstallThread
from model_manager import custom as custom_models
from model_manager import env_manager
from model_manager.catalog import _to_model
from model_manager.status import (
    DOWNLOADED,
    DOWNLOADING,
    ERROR,
    NOT_DOWNLOADED,
    PAUSED,
    READY,
    VERIFYING,
    clear_ready,
    compute_status,
    model_dir,
)
from system.sysinfo import fmt_bytes, gpu_info

STATE_FOR = {NOT_DOWNLOADED: "", DOWNLOADING: "busy", PAUSED: "paused", DOWNLOADED: "verify", VERIFYING: "verify", READY: "ready", ERROR: "error"}


class AddCustomModelDialog(QDialog):
    """Add a model by Hugging Face repo ID or from a local folder."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add custom model")
        self.resize(560, 460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 22, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(label("Add custom model / Nije model add koro", "h2"))
        hint = label(
            "Hugging Face theke model add koro (repo ID dao), ba computer e download kora "
            "model folder select koro. Model ta obosshoi select kora type er hote hobe. "
            "Gated model (terms accept lage) download hobe na. License model page e dekhe nio — "
            "non-commercial model monetized kaj e use kora jabe na. Details: Notes page.",
            "dim", True,
        )
        lay.addWidget(hint)
        form = QFormLayout()
        self.source = QComboBox()
        self.source.addItem("Hugging Face repo ID", "hf")
        self.source.addItem("Local folder (already downloaded)", "local")
        form.addRow("Source", self.source)
        self.repo = QLineEdit()
        self.repo.setPlaceholderText("facebook/mms-tts-ben")
        form.addRow("Repo ID", self.repo)
        folder_row = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Model folder er path")
        btn_browse = QPushButton("Browse...")
        btn_browse.clicked.connect(self._browse)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(btn_browse)
        form.addRow("Folder", folder_row)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Jemon: Amar Bangla Voice")
        form.addRow("Name", self.name)
        self.type_box = QComboBox()
        for key, t in custom_models.CUSTOM_TYPES.items():
            self.type_box.addItem(t["label"], key)
        form.addRow("Model type", self.type_box)
        self.lang_box = QComboBox()
        self.lang_box.addItem("Bangla", "bn")
        self.lang_box.addItem("English", "en")
        form.addRow("Language", self.lang_box)
        self.license_box = QLineEdit()
        self.license_box.setPlaceholderText("Jemon: MIT / Apache-2.0 / CC-BY-NC (model page dekho)")
        form.addRow("License", self.license_box)
        lay.addLayout(form)
        self.source.currentIndexChanged.connect(self._sync_source)
        self._sync_source()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _sync_source(self):
        is_hf = self.source.currentData() == "hf"
        self.repo.setEnabled(is_hf)
        self.folder.setEnabled(not is_hf)

    def _browse(self):
        path = QFileDialog.getExistingDirectory(self, "Choose the downloaded model folder", "")
        if path:
            self.folder.setText(path)
            if not self.name.text().strip():
                self.name.setText(os.path.basename(path.rstrip("/\\")))

    def values(self):
        return {
            "source": self.source.currentData(),
            "repo": self.repo.text().strip(),
            "folder": self.folder.text().strip(),
            "name": self.name.text().strip(),
            "type": self.type_box.currentData(),
            "language": self.lang_box.currentData(),
            "license": self.license_box.text().strip(),
        }


class ModelCard(QFrame):
    def __init__(self, model, owner):
        super().__init__()
        self.setObjectName("card")
        self.model = model
        self.owner = owner
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(14)
        icon_name = "models" if model.kind == "tts" else "transcribe"
        top.addWidget(icon_bubble(icon_name, 22, 44))
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addWidget(label(model.name, "h2"))
        chips = QHBoxLayout()
        chips.setSpacing(6)
        chips.addWidget(chip("Voice" if model.kind == "tts" else "Speech recognition", True))
        chips.addWidget(chip(model.language_label))
        if model.supports_cloning:
            chips.addWidget(chip("Voice cloning"))
        if model.builtin_voices:
            chips.addWidget(chip("Built-in voices"))
        if getattr(model, "custom", False):
            chips.addWidget(chip("Custom"))
        chips.addStretch(1)
        col.addLayout(chips)
        top.addLayout(col, 1)
        self.badge = pill("")
        top.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(top)
        lay.addWidget(label(model.description, "", True))
        specs = QHBoxLayout()
        specs.setSpacing(6)
        for t in (f"~{model.approx_size_gb:g} GB download", f"VRAM ~{model.vram_gb:g} GB", f"RAM ~{model.ram_gb:g} GB", f"License: {model.license}"):
            specs.addWidget(chip(t))
        specs.addStretch(1)
        lay.addLayout(specs)
        if model.notes:
            lay.addWidget(label(model.notes, "dim", True))
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        lay.addWidget(self.bar)
        self.detail = label("", "dim", True)
        self.detail.setVisible(False)
        lay.addWidget(self.detail)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_main = QPushButton("Download")
        self.btn_main.setObjectName("accent")
        self.btn_pause = QPushButton("Pause")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_open = icon_button("folder", "Open folder", object_name="ghost")
        self.btn_delete = icon_button("trash", "Delete...", object_name="danger", color="bad")
        for b in (self.btn_main, self.btn_pause, self.btn_cancel, self.btn_open, self.btn_delete):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.btn_main.clicked.connect(lambda: owner.start_install(model))
        self.btn_pause.clicked.connect(lambda: owner.toggle_pause(model))
        self.btn_cancel.clicked.connect(lambda: owner.cancel(model))
        self.btn_open.clicked.connect(lambda: owner.open_folder(model))
        self.btn_delete.clicked.connect(lambda: owner.delete(model))

    def set_badge(self, status):
        self.badge.setText(status)
        set_state(self.badge, STATE_FOR.get(status, ""))

    def set_state(self, status, busy, paused):
        self.set_badge(status)
        self.btn_pause.setVisible(busy and status == DOWNLOADING)
        self.btn_pause.setText("Resume" if paused else "Pause")
        self.btn_cancel.setVisible(busy)
        self.btn_delete.setEnabled(not busy)
        self.btn_main.setVisible(not busy)
        texts = {READY: "Re-verify", DOWNLOADED: "Install && Verify", PAUSED: "Resume download", ERROR: "Repair / Retry"}
        self.btn_main.setText(texts.get(status, "Download"))
        if status == NOT_DOWNLOADED:
            self.btn_delete.setEnabled(False)


class ModelLibraryPage(QWidget):
    status_changed = Signal()
    model_ready = Signal(str)

    def __init__(self, settings, catalog, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.catalog = catalog
        self.threads = {}
        self.runtime = {}
        self.errors = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        headrow = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Model Library", "title"))
        col.addWidget(label("Download once, generate locally. Every model runs in its own isolated environment.", "subtitle"))
        headrow.addLayout(col, 1)
        self.btn_add_custom = icon_button("plus", "Add custom model", "Hugging Face repo ba local folder theke model add koro", "accent")
        self.btn_add_custom.clicked.connect(self.add_custom_model)
        headrow.addWidget(self.btn_add_custom)
        self.filter = Segmented([("All", "all"), ("Voice", "tts"), ("Subtitles", "asr"), ("Ready", "ready")])
        self.filter.changed.connect(self.apply_filter)
        headrow.addWidget(self.filter)
        outer.addLayout(headrow)
        self.banner = label("", "banner", True)
        self.banner.setVisible(False)
        outer.addWidget(self.banner)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        self.cards_layout = QVBoxLayout(host)
        self.cards_layout.setContentsMargins(0, 0, 8, 0)
        self.cards_layout.setSpacing(14)
        self.cards = {}
        for m in catalog.values():
            card = ModelCard(m, self)
            self.cards[m.id] = card
            self.cards_layout.addWidget(card)
        self.cards_layout.addStretch(1)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(3000)
        self.log_view.setFixedHeight(90)
        self.log_view.setPlaceholderText('Installation log')
        outer.addWidget(self.log_view)
        self.refresh_all()

    def add_custom_model(self):
        dlg = AddCustomModelDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        v = dlg.values()
        try:
            if v["source"] == "hf":
                if not v["repo"]:
                    raise custom_models.CustomModelError("Repo ID dao / enter the Hugging Face repo ID.")
                entry = custom_models.build_entry(v["name"] or v["repo"].split("/")[-1], v["type"], v["language"], repo=v["repo"], license_text=v["license"])
                custom_models.add_custom_entry(self.settings, self.catalog, entry)
            else:
                if not v["folder"]:
                    raise custom_models.CustomModelError("Model folder select koro / choose the model folder.")
                entry = custom_models.build_entry(v["name"], v["type"], v["language"], license_text=v["license"])
                if entry["id"] in self.catalog:
                    raise custom_models.CustomModelError(f"'{entry['name']}' already exists in the library.")
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                try:
                    custom_models.import_local_folder(self.settings, entry, v["folder"])
                finally:
                    QApplication.restoreOverrideCursor()
                custom_models.add_custom_entry(self.settings, self.catalog, entry)
        except custom_models.CustomModelError as e:
            QMessageBox.warning(self, "Model add kora gelo na", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Model add kora gelo na", f"{type(e).__name__}: {e}")
            return
        model = _to_model(entry)
        model.custom = True
        self.catalog[model.id] = model
        card = ModelCard(model, self)
        self.cards[model.id] = card
        self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)
        self.append_log(f"[{model.id}] Custom model added. Ekhon Download / Install & Verify dao.")
        self.refresh(model)
        self.apply_filter()
        self.status_changed.emit()

    def apply_filter(self, value=None):
        value = value or self.filter.value()
        for m in self.catalog.values():
            card = self.cards[m.id]
            if value == "all":
                show = True
            elif value == "ready":
                show = compute_status(self.settings, m) == READY
            else:
                show = m.kind == value
            card.setVisible(show)

    def append_log(self, text):
        self.log_view.appendPlainText(text)

    def update_banner(self):
        device = self.settings.get("device")
        if device == "cpu":
            self.banner.setText("CPU-only mode is on. Models are installed without GPU libraries and run on the processor. Generation is slower than real time.")
            self.banner.setVisible(True)
        elif gpu_info() is None:
            self.banner.setText("No NVIDIA GPU was detected (it may be switched off). To skip the large CUDA downloads, open Settings, choose CPU only, and save before downloading models.")
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)

    def refresh_all(self):
        self.update_banner()
        for m in self.catalog.values():
            self.refresh(m)
        self.apply_filter()

    def refresh(self, model):
        rt = self.runtime.get(model.id, {})
        thread = self.threads.get(model.id)
        busy = thread is not None and thread.isRunning()
        status = rt.get("status") or compute_status(self.settings, model)
        paused = bool(rt.get("paused"))
        if paused and busy:
            status = DOWNLOADING
        card = self.cards[model.id]
        card.set_state(status, busy, paused)
        detail = rt.get("detail") or self.errors.get(model.id, "")
        card.detail.setText(detail)
        card.detail.setVisible(bool(detail))
        if not busy:
            card.bar.setVisible(False)

    def start_install(self, model):
        if model.id in self.threads and self.threads[model.id].isRunning():
            return
        self.errors.pop(model.id, None)
        clear_ready(model_dir(self.settings, model))
        t = InstallThread(self.settings, model, self)
        t.progress.connect(self.on_progress)
        t.stage.connect(self.on_stage)
        t.log.connect(lambda mid, s: self.append_log(f"[{mid}] {s}"))
        t.succeeded.connect(self.on_success)
        t.failed.connect(self.on_failed)
        t.cancelled.connect(self.on_cancelled)
        self.threads[model.id] = t
        self.runtime[model.id] = {"status": DOWNLOADING, "detail": "Starting..."}
        t.start()
        self.refresh(model)

    def on_stage(self, mid, stage):
        rt = self.runtime.setdefault(mid, {})
        rt["status"] = DOWNLOADING if stage == "Downloading" else VERIFYING
        rt["detail"] = stage + "..."
        card = self.cards[mid]
        if stage != "Downloading":
            card.bar.setRange(0, 0)
            card.bar.setVisible(True)
        self.refresh(self.catalog[mid])

    def on_progress(self, mid, d):
        card = self.cards[mid]
        rt = self.runtime.setdefault(mid, {})
        total = max(d["total"], 1)
        card.bar.setVisible(True)
        card.bar.setRange(0, 1000)
        card.bar.setValue(int(1000 * d["done"] / total))
        if d["phase"] == "verify":
            rt["status"] = VERIFYING
            rt["detail"] = f"Verifying {d['file']}"
        else:
            rt["status"] = DOWNLOADING
            speed = f"{fmt_bytes(d['speed'])}/s" if d["speed"] > 0 else "-"
            eta = ""
            if d.get("eta"):
                mins, secs = divmod(int(d["eta"]), 60)
                eta = f"  |  ETA {mins}m {secs:02d}s"
            state = "Paused  |  " if d.get("paused") else ""
            rt["detail"] = f"{state}{d['done'] * 100 // total}%  |  {fmt_bytes(d['done'])} of {fmt_bytes(d['total'])}  |  {speed}  |  {fmt_bytes(d['remaining'])} remaining{eta}"
        card.detail.setText(rt["detail"])
        card.detail.setVisible(True)
        card.set_badge(rt["status"])

    def on_success(self, mid):
        self.runtime.pop(mid, None)
        self.append_log(f"[{mid}] Ready")
        self.refresh(self.catalog[mid])
        self.status_changed.emit()
        self.model_ready.emit(self.catalog[mid].name)

    def on_failed(self, mid, msg):
        self.runtime.pop(mid, None)
        self.errors[mid] = "Error: " + msg
        self.append_log(f"[{mid}] ERROR: {msg}")
        self.refresh(self.catalog[mid])
        card = self.cards[mid]
        card.set_badge(ERROR)
        self.status_changed.emit()

    def on_cancelled(self, mid):
        self.runtime.pop(mid, None)
        self.append_log(f"[{mid}] Cancelled")
        self.refresh(self.catalog[mid])
        self.status_changed.emit()

    def toggle_pause(self, model):
        t = self.threads.get(model.id)
        if not t or not t.isRunning():
            return
        rt = self.runtime.setdefault(model.id, {})
        if t.control.paused:
            t.control.resume()
            rt["paused"] = False
        else:
            t.control.pause()
            rt["paused"] = True
        self.refresh(model)

    def cancel(self, model):
        t = self.threads.get(model.id)
        if t and t.isRunning():
            t.cancel()
            self.runtime.setdefault(model.id, {})["detail"] = "Cancelling..."
            self.refresh(model)

    def open_folder(self, model):
        d = model_dir(self.settings, model)
        d.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def delete(self, model):
        box = QMessageBox(self)
        box.setWindowTitle("Delete model")
        box.setText(f"What should be deleted for {model.name}?")
        b_all = box.addButton("Model files and environment", QMessageBox.ButtonRole.DestructiveRole)
        b_env = box.addButton("Environment only (keep downloaded files)", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is b_all:
            env_manager.delete_model_files(self.settings, model)
            removed = env_manager.delete_env(self.settings, model, self.catalog)
            if getattr(model, "custom", False):
                custom_models.remove_custom_entry(self.settings, model.id)
                self.catalog.pop(model.id, None)
                card = self.cards.pop(model.id, None)
                if card is not None:
                    self.cards_layout.removeWidget(card)
                    card.deleteLater()
                self.errors.pop(model.id, None)
                self.status_changed.emit()
                return
        elif clicked is b_env:
            removed = env_manager.delete_env(self.settings, model, self.catalog)
        else:
            return
        if not removed:
            self.append_log(f"[{model.id}] The Python environment is shared with other installed models, so it was kept")
        self.errors.pop(model.id, None)
        self.refresh(model)
        self.status_changed.emit()

    def any_busy(self):
        return any(t.isRunning() for t in self.threads.values())

    def shutdown(self):
        for t in self.threads.values():
            if t.isRunning():
                t.cancel()
                t.wait(5000)
