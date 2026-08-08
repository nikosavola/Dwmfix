from PyQt6 import QtCore, QtGui, QtWidgets


class StealthWorker(QtWidgets.QWidget):
    """Графически активное окно для принудительной стимуляции DWM на конкретном мониторе."""
    positionChanged = QtCore.pyqtSignal(int, QtCore.QPoint)

    def __init__(self, target_monitor_idx):
        super().__init__()
        self.setWindowFlags(
            QtCore.Qt.WindowType.FramelessWindowHint |
            QtCore.Qt.WindowType.WindowStaysOnTopHint |
            QtCore.Qt.WindowType.Tool |
            QtCore.Qt.WindowType.WindowTransparentForInput |
            QtCore.Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(0.01) # 1% видимости для DWM слоя (по умолчанию)

        self.base_width = 200
        self.base_height = 10
        self.boost_size = 400
        self.is_boosted = False
        self.target_monitor_idx = target_monitor_idx

        self.custom_pos = None
        self.draggable = False

        self.setFixedSize(self.base_width, self.base_height)

        self.offset = 0
        self.render_timer = QtCore.QTimer(self)
        self.render_timer.timeout.connect(self.repaint)

        self.move_to_monitor()

    def update_opacity(self):
        if self.draggable:
            self.setWindowOpacity(0.9)
        else:
            self.setWindowOpacity(0.01)

    def set_draggable(self, enabled):
        self.draggable = enabled
        if enabled:
            # Разрешаем взаимодействие для перетаскивания
            self.setWindowFlags(self.windowFlags() & ~QtCore.Qt.WindowType.WindowTransparentForInput)
            self.setCursor(QtCore.Qt.CursorShape.SizeAllCursor)
        else:
            # Возвращаем полную прозрачность для кликов
            self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowType.WindowTransparentForInput)
            self.unsetCursor()
        self.update_opacity()
        self.show()

    def set_boost(self, enabled):
        self.is_boosted = enabled
        if enabled:
            self.setFixedSize(self.boost_size, self.boost_size)
        else:
            self.setFixedSize(self.base_width, self.base_height)
        self.move_to_monitor()

    def move_to_monitor(self):
        if self.custom_pos is not None:
            self.move(self.custom_pos)
            return

        try:
            screens = QtGui.QGuiApplication.screens()
            if self.target_monitor_idx < len(screens):
                rect = screens[self.target_monitor_idx].geometry()
                x = rect.x() + rect.width() // 2 - self.width() // 2
                y = rect.y() + rect.height() // 2 - self.height() // 2
                self.move(x, y)
            else:
                self.move(0, 0)
        except:
            self.move(0, 0)

    def mousePressEvent(self, event):
        if self.draggable and event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.draggable and event.buttons() == QtCore.Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self.drag_pos
            self.move(new_pos)
            self.custom_pos = new_pos
            self.positionChanged.emit(self.target_monitor_idx, new_pos)
            event.accept()

    def paintEvent(self, event):
        if not self.render_timer.isActive():
            return

        painter = QtGui.QPainter(self)
        self.offset = (self.offset + 4) % 360

        if self.is_boosted:
            gradient = QtGui.QConicalGradient(QtCore.QPointF(self.rect().center()), float(self.offset))
            for i in range(13):
                hue = (self.offset + (i * 30)) % 360
                gradient.setColorAt(i / 12, QtGui.QColor.fromHsv(hue, 200, 255))
            painter.fillRect(self.rect(), gradient)
        else:
            gradient = QtGui.QLinearGradient(0, 0, self.width(), self.height())
            color1 = QtGui.QColor.fromHsv(self.offset, 200, 255)
            color2 = QtGui.QColor.fromHsv((self.offset + 180) % 360, 200, 255)
            gradient.setColorAt(0, color1)
            gradient.setColorAt(1, color2)
            painter.fillRect(self.rect(), gradient)
