import sys
import os
import webbrowser
import tempfile
from PyQt6 import QtCore, QtGui, QtWidgets

from ..worker import StealthWorker
from ..updater import UpdateCheckThread, DownloadUpdateThread, get_resource_path
from ..windows_startup import is_startup_enabled, toggle_startup
from .checkable_combo import CheckableComboBox


class ControlPanel(QtWidgets.QWidget):
    def __init__(self, server=None):
        super().__init__()
        self.server = server
        if self.server:
            self.server.newConnection.connect(self.handle_new_connection)

        self.workers = {}  # {monitor_idx: StealthWorker}
        self.active_monitors = set()
        self.is_boosted = False
        self.is_active = True
        self.is_adjusting = False

        self.settings = QtCore.QSettings("PixelCraft", "DWMfix")
        self.custom_positions = {}
        self.load_settings()

        self.init_ui()
        self.init_tray()

        # Проверка обновлений на старте
        self.version = "1.2.6"
        self.update_thread = UpdateCheckThread(self.version)
        self.update_thread.update_available.connect(self.on_update_available)
        self.update_thread.start()

        # Запуск фикса при старте
        self.start_fix()

    def init_ui(self):
        self.setWindowTitle("DWM Aggressive Fixer")
        self.setFixedSize(320, 435)
        if getattr(self, 'is_ontop', False):
            self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowType.WindowStaysOnTopHint)

        self.setStyleSheet("""
            QWidget { background-color: #0c0c0e; color: #d1d1d1; font-family: 'Segoe UI'; }
            QPushButton {
                background-color: #1a1a1f; border: 1px solid #2a2a2f;
                padding: 10px; border-radius: 6px; font-weight: bold;
            }
            QPushButton:hover { background-color: #24242b; }
            QComboBox {
                background-color: #1a1a1f; border: 1px solid #2a2a2f;
                padding: 8px; border-radius: 6px; font-weight: bold;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #121216;
                border: 1px solid #2a2a2f;
                selection-background-color: #1a1a1f;
                selection-color: #00c8ff;
                outline: none;
            }
            QCheckBox { margin: 5px 0; font-weight: 500; }
            #status_box { background-color: #121216; border-radius: 8px; padding: 12px; margin-bottom: 10px; }
        """)

        layout = QtWidgets.QVBoxLayout()

        self.status_box = QtWidgets.QFrame()
        self.status_box.setObjectName("status_box")
        status_layout = QtWidgets.QVBoxLayout(self.status_box)
        self.status_label = QtWidgets.QLabel("STATUS: INITIALIZING")
        self.status_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        status_layout.addWidget(self.status_label)
        layout.addWidget(self.status_box)

        # Выбор мониторов через CheckableComboBox
        mon_layout = QtWidgets.QHBoxLayout()
        mon_label = QtWidgets.QLabel("Target Monitor:")
        self.mon_combo = CheckableComboBox(self)
        self.update_monitor_list()
        self.mon_combo.itemChecked.connect(self.on_monitor_toggled)
        mon_layout.addWidget(mon_label)
        mon_layout.addWidget(self.mon_combo)
        layout.addLayout(mon_layout)

        self.adjust_check = QtWidgets.QCheckBox("Show && adjust position (drag && drop)")
        self.adjust_check.stateChanged.connect(self.toggle_adjustment)
        layout.addWidget(self.adjust_check)

        self.ontop_check = QtWidgets.QCheckBox("Keep Control Panel on top")
        self.ontop_check.setChecked(getattr(self, 'is_ontop', False))
        self.ontop_check.stateChanged.connect(self.toggle_ontop)
        layout.addWidget(self.ontop_check)

        self.boost_check = QtWidgets.QCheckBox("Boost Mode (use if stutter persists)")
        self.boost_check.setChecked(getattr(self, 'is_boosted', False))
        self.boost_check.stateChanged.connect(self.toggle_boost)
        layout.addWidget(self.boost_check)

        self.startup_check = QtWidgets.QCheckBox("Start with Windows")
        self.startup_check.setChecked(is_startup_enabled())
        self.startup_check.stateChanged.connect(toggle_startup)
        layout.addWidget(self.startup_check)

        self.btn_toggle = QtWidgets.QPushButton("STOP FIX")
        self.btn_toggle.clicked.connect(self.toggle_fix)
        layout.addWidget(self.btn_toggle)

        btn_hide = QtWidgets.QPushButton("HIDE TO TRAY")
        btn_hide.clicked.connect(self.hide_to_tray)
        layout.addWidget(btn_hide)

        btn_test = QtWidgets.QPushButton("TEST SMOOTHNESS")
        btn_test.clicked.connect(self.toggle_test_window)
        layout.addWidget(btn_test)

        # Кнопка Ko-fi (печенька) в правом верхнем углу окна
        self.btn_coffee = QtWidgets.QPushButton(self)
        self.btn_coffee.setToolTip("Support development on Ko-fi")
        self.btn_coffee.setFixedSize(26, 26)
        self.btn_coffee.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.btn_coffee.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.08);
                border-radius: 4px;
            }
        """)

        logo_path = get_resource_path("assets/cookielogo.png")
        if os.path.exists(logo_path):
            self.btn_coffee.setIcon(QtGui.QIcon(logo_path))
            self.btn_coffee.setIconSize(QtCore.QSize(22, 22))

        self.btn_coffee.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://ko-fi.com/pixelcraft404")))

        self.setLayout(layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'btn_coffee'):
            x = self.width() - self.btn_coffee.width() - 10
            y = 10
            self.btn_coffee.move(x, y)
            self.btn_coffee.raise_()

    def init_tray(self):
        self.tray_icon = QtWidgets.QSystemTrayIcon(self)
        pix = QtGui.QPixmap(16, 16)
        pix.fill(QtGui.QColor("#ff4b2b"))
        self.tray_icon.setIcon(QtGui.QIcon(pix))

        menu = QtWidgets.QMenu()
        menu.addAction("Restore Panel").triggered.connect(self.show_and_raise)
        menu.addAction("Stealth Mode").triggered.connect(self.activate_stealth_mode)
        menu.addSeparator()
        menu.addAction("Exit Completely").triggered.connect(QtWidgets.QApplication.quit)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(lambda r: self.show_and_raise() if r == QtWidgets.QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray_icon.show()

    def activate_stealth_mode(self):
        self.tray_icon.hide()
        self.hide()

    def restore_from_stealth(self):
        self.tray_icon.show()
        self.show_and_raise()

    def handle_new_connection(self):
        socket = self.server.nextPendingConnection()
        if socket:
            socket.setParent(self)
            socket.readyRead.connect(lambda s=socket: self.read_socket(s))

    def read_socket(self, socket):
        data = socket.readAll().data()
        if data == b"restore":
            self.restore_from_stealth()
        socket.deleteLater()

    def on_update_available(self, online_ver, download_url):
        reply = QtWidgets.QMessageBox.question(
            self,
            "Update Available",
            f"A new version of DWM Fixer ({online_ver}) is available.\nWould you like to download and install it now?",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
        )
        if reply == QtWidgets.QMessageBox.StandardButton.Yes:
            if not getattr(sys, 'frozen', False):
                QtWidgets.QMessageBox.information(self, "Update", "Auto-update is only supported for the compiled executable version.")
                return
            self.start_update_download(download_url)

    def start_update_download(self, url):
        self.progress_dialog = QtWidgets.QProgressDialog("Downloading update...", "Cancel", 0, 100, self)
        self.progress_dialog.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        self.progress_dialog.setAutoClose(True)
        self.progress_dialog.show()

        self.download_thread = DownloadUpdateThread(url)
        self.download_thread.progress.connect(self.progress_dialog.setValue)
        self.download_thread.finished.connect(self.install_update)
        self.download_thread.error.connect(self.on_update_error)
        self.download_thread.start()

    def on_update_error(self, err_msg):
        if hasattr(self, 'progress_dialog'):
            self.progress_dialog.close()
        QtWidgets.QMessageBox.critical(self, "Update Error", f"Failed to download update:\n{err_msg}")

    def install_update(self, zip_path):
        if hasattr(self, 'progress_dialog'):
            self.progress_dialog.close()

        app_dir = os.path.dirname(sys.executable)
        temp_dir = tempfile.gettempdir()
        extract_dir = os.path.join(temp_dir, "dwmfix_extract")
        bat_path = os.path.join(temp_dir, "dwmfix_updater.bat")

        bat_content = f"""@echo off
timeout /t 2 /nobreak > nul
powershell -Command "Expand-Archive -Path '{zip_path}' -DestinationPath '{extract_dir}' -Force"

if exist "{extract_dir}\\DWMfix" (
    xcopy /y /e /q "{extract_dir}\\DWMfix\\*" "{app_dir}"
) else (
    xcopy /y /e /q "{extract_dir}\\*" "{app_dir}"
)

start "" "{os.path.join(app_dir, "DWMfix.exe")}"
del /f /q "{zip_path}"
rmdir /s /q "{extract_dir}"
(goto) 2>nul & del "%~f0"
"""
        try:
            with open(bat_path, "w", encoding="utf-8") as f:
                f.write(bat_content)

            import subprocess
            subprocess.Popen(
                [bat_path],
                creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS if sys.platform == "win32" else 0
            )
            QtWidgets.QApplication.quit()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Update Error", f"Failed to start updater:\n{str(e)}")

    def hide_to_tray(self):
        self.hide()
        if self.tray_icon.isVisible():
            self.tray_icon.showMessage("DWM Fixer", "Active (Constant Mode)", QtWidgets.QSystemTrayIcon.MessageIcon.Information, 1500)

    def update_monitor_list(self):
        self.mon_combo.clear()
        try:
            screens = QtGui.QGuiApplication.screens()
            model = self.mon_combo.model()
            for i, screen in enumerate(screens):
                rect = screen.geometry()
                ratio = screen.devicePixelRatio()
                w = int(rect.width() * ratio)
                h = int(rect.height() * ratio)
                is_primary = (i == 0)

                label = f"Display {i + 1} ({w}x{h})"
                if is_primary:
                    label += " [Primary]"

                item = QtGui.QStandardItem(label)
                item.setCheckable(True)

                # По умолчанию выбираем второстепенные мониторы. Если монитор один, то выбираем его.
                should_check = not is_primary or len(screens) == 1
                if should_check:
                    item.setCheckState(QtCore.Qt.CheckState.Checked)
                    self.active_monitors.add(i)
                else:
                    item.setCheckState(QtCore.Qt.CheckState.Unchecked)

                model.appendRow(item)
        except Exception:
            model = self.mon_combo.model()
            item = QtGui.QStandardItem("Default Display")
            item.setCheckable(True)
            item.setCheckState(QtCore.Qt.CheckState.Checked)
            model.appendRow(item)
            self.active_monitors.add(0)

    def on_monitor_toggled(self, idx, checked):
        if checked:
            self.active_monitors.add(idx)
            if self.is_active:
                self.start_worker_for_monitor(idx)
        else:
            self.active_monitors.discard(idx)
            self.stop_worker_for_monitor(idx)

    def load_settings(self):
        # Load boost mode
        val_boost = self.settings.value("is_boosted")
        if val_boost is not None:
            self.is_boosted = (val_boost == 'true' or val_boost is True)

        # Load stays on top mode
        val_ontop = self.settings.value("is_ontop")
        if val_ontop is not None:
            self.is_ontop = (val_ontop == 'true' or val_ontop is True)
        else:
            self.is_ontop = False

        for idx in range(10):  # Поддержка до 10 мониторов
            x_val = self.settings.value(f"Positions/{idx}_x")
            y_val = self.settings.value(f"Positions/{idx}_y")
            if x_val is not None and y_val is not None:
                try:
                    self.custom_positions[idx] = QtCore.QPoint(int(x_val), int(y_val))
                except (ValueError, TypeError):
                    pass

    def on_worker_position_changed(self, idx, pos):
        self.custom_positions[idx] = pos
        self.settings.setValue(f"Positions/{idx}_x", pos.x())
        self.settings.setValue(f"Positions/{idx}_y", pos.y())

    def start_worker_for_monitor(self, idx):
        if idx not in self.workers:
            worker = StealthWorker(idx)
            worker.set_boost(self.is_boosted)
            if idx in self.custom_positions:
                worker.custom_pos = self.custom_positions[idx]
                worker.move(self.custom_positions[idx])
            worker.set_draggable(self.is_adjusting)
            worker.positionChanged.connect(self.on_worker_position_changed)
            worker.render_timer.start(16)
            worker.show()
            worker.raise_()
            self.workers[idx] = worker

    def stop_worker_for_monitor(self, idx):
        if idx in self.workers:
            worker = self.workers[idx]
            worker.render_timer.stop()
            worker.hide()
            worker.deleteLater()
            del self.workers[idx]

    def toggle_adjustment(self, state):
        self.is_adjusting = (state == 2)
        for worker in self.workers.values():
            worker.set_draggable(self.is_adjusting)

    def toggle_boost(self, state):
        self.is_boosted = (state == 2)
        self.settings.setValue("is_boosted", self.is_boosted)
        for worker in self.workers.values():
            worker.set_boost(self.is_boosted)

    def show_and_raise(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def toggle_ontop(self, state):
        self.is_ontop = (state == 2)
        self.settings.setValue("is_ontop", self.is_ontop)
        if self.is_ontop:
            self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowType.WindowStaysOnTopHint)
        else:
            self.setWindowFlags(self.windowFlags() & ~QtCore.Qt.WindowType.WindowStaysOnTopHint)
        self.show()

    def toggle_fix(self):
        if self.is_active:
            self.stop_fix()
        else:
            self.start_fix()

    def start_fix(self):
        self.is_active = True
        for idx in self.active_monitors:
            self.start_worker_for_monitor(idx)
        self.status_label.setText("STATUS: ACTIVE")
        self.status_label.setStyleSheet("color: #00c8ff; font-weight: bold;")
        self.btn_toggle.setText("STOP FIX")

    def stop_fix(self):
        self.is_active = False
        for idx in list(self.workers.keys()):
            self.stop_worker_for_monitor(idx)
        self.status_label.setText("STATUS: STOPPED")
        self.status_label.setStyleSheet("color: #ff4444; font-weight: bold;")
        self.btn_toggle.setText("START FIX")

    def toggle_test_window(self):
        try:
            html_path = get_resource_path("assets/smoothness_test.html")
            with open(html_path, "r", encoding="utf-8") as f:
                html_content = f.read()
            temp_path = os.path.join(tempfile.gettempdir(), "dwmfix_smoothness_test.html")
            with open(temp_path, "w", encoding="utf-8") as f:
                f.write(html_content)
            webbrowser.open(temp_path)
        except Exception:
            pass

    def closeEvent(self, event):
        event.ignore()
        self.hide_to_tray()
