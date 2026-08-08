import sys
import os
import tempfile
from PyQt6 import QtCore


def get_resource_path(relative_path):
    """Возвращает абсолютный путь к ресурсу, учитывая упаковку PyInstaller.

    relative_path is resolved relative to the `dwmfix` package directory in
    dev mode (e.g. "assets/cookielogo.png" -> dwmfix/assets/cookielogo.png),
    or relative to sys._MEIPASS when running from a PyInstaller-frozen build.
    NOTE: the PyInstaller .spec will need an --add-data entry that maps the
    `dwmfix/assets` directory to `assets` in the frozen bundle for this to
    resolve correctly when frozen.
    """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


class UpdateCheckThread(QtCore.QThread):
    update_available = QtCore.pyqtSignal(str, str)  # (version, download_url)

    def __init__(self, current_version):
        super().__init__()
        self.current_version = current_version

    def run(self):
        try:
            import urllib.request
            import json

            url = "https://api.github.com/repos/Arccalc/Dwmfix/releases/latest"
            req = urllib.request.Request(url, headers={"User-Agent": "DWMfix-Updater"})
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode('utf-8'))
                    tag_name = data.get("tag_name", "")
                    online_ver = tag_name.strip().lstrip("v")

                    if self.is_newer(online_ver, self.current_version):
                        assets = data.get("assets", [])
                        download_url = None
                        for asset in assets:
                            if asset.get("name") == "DWMfix.zip":
                                download_url = asset.get("browser_download_url")
                                break
                        if not download_url and assets:
                            download_url = assets[0].get("browser_download_url")

                        if download_url:
                            self.update_available.emit(online_ver, download_url)
        except Exception:
            pass

    def is_newer(self, online, current):
        try:
            o_parts = [int(p) for p in online.split(".")]
            c_parts = [int(p) for p in current.split(".")]
            max_len = max(len(o_parts), len(c_parts))
            o_parts += [0] * (max_len - len(o_parts))
            c_parts += [0] * (max_len - len(c_parts))
            return o_parts > c_parts
        except Exception:
            return online > current


class DownloadUpdateThread(QtCore.QThread):
    progress = QtCore.pyqtSignal(int)
    finished = QtCore.pyqtSignal(str)  # zip path
    error = QtCore.pyqtSignal(str)

    def __init__(self, download_url):
        super().__init__()
        self.download_url = download_url

    def run(self):
        try:
            import urllib.request
            req = urllib.request.Request(self.download_url, headers={"User-Agent": "DWMfix-Updater"})
            with urllib.request.urlopen(req) as response:
                total_size = int(response.info().get('Content-Length', 0))
                bytes_so_far = 0
                chunk_size = 1024 * 64

                temp_zip = os.path.join(tempfile.gettempdir(), "dwmfix_update.zip")
                with open(temp_zip, 'wb') as f:
                    while True:
                        chunk = response.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        bytes_so_far += len(chunk)
                        if total_size > 0:
                            percent = int(bytes_so_far * 100 / total_size)
                            self.progress.emit(percent)

                self.finished.emit(temp_zip)
        except Exception as e:
            self.error.emit(str(e))
