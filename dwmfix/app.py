import sys
import win32gui
import win32api
import win32con
from PyQt6 import QtWidgets, QtNetwork

from .ui.control_panel import ControlPanel


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    server_name = "DWMfix_IPC_Server"

    # Try to connect to existing local server to detect running instance
    socket = QtNetwork.QLocalSocket()
    socket.connectToServer(server_name)
    if socket.waitForConnected(500):
        # Already running! Send restore command and exit.
        socket.write(b"restore")
        socket.waitForBytesWritten(500)
        sys.exit(0)

    # We are the first instance. Create local server
    server = QtNetwork.QLocalServer()
    server.removeServer(server_name)
    server.listen(server_name)

    panel = ControlPanel(server)

    if "--startup" not in sys.argv:
        panel.show()
    else:
        if panel.tray_icon.isVisible():
            panel.tray_icon.showMessage("DWM Fixer", "Started with Windows. Active in background.", QtWidgets.QSystemTrayIcon.MessageIcon.Information, 1500)

    sys.exit(app.exec())
