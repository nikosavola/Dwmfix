from PyQt6 import QtCore, QtGui, QtWidgets


class CheckableComboBox(QtWidgets.QComboBox):
    """Выпадающий список с чекбоксами для выбора нескольких мониторов."""
    itemChecked = QtCore.pyqtSignal(int, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModel(QtGui.QStandardItemModel(self))
        self.view().pressed.connect(self.handle_item_pressed)

    def handle_item_pressed(self, index):
        item = self.model().itemFromIndex(index)
        if item.checkState() == QtCore.Qt.CheckState.Checked:
            item.setCheckState(QtCore.Qt.CheckState.Unchecked)
        else:
            item.setCheckState(QtCore.Qt.CheckState.Checked)

        is_checked = (item.checkState() == QtCore.Qt.CheckState.Checked)
        self.itemChecked.emit(index.row(), is_checked)
        self.update() # Перерисовываем для обновления отображаемого текста

    def hidePopup(self):
        # Если кликнули внутри выпадающего списка (курсор мыши над ним), не закрываем
        view = self.view()
        if view and (view.underMouse() or view.viewport().underMouse()):
            return
        super().hidePopup()

    def get_display_text(self):
        checked_texts = []
        for i in range(self.count()):
            item = self.model().item(i)
            if item and item.checkState() == QtCore.Qt.CheckState.Checked:
                txt = item.text()
                if "Display" in txt:
                    parts = txt.split(" ")
                    if len(parts) > 1:
                        checked_texts.append(parts[1])
                else:
                    checked_texts.append(str(i))

        if not checked_texts:
            return "None"
        elif len(checked_texts) == 1:
            return f"Display {checked_texts[0]}"
        else:
            return f"Displays: {', '.join(checked_texts)}"

    def paintEvent(self, event):
        painter = QtWidgets.QStylePainter(self)
        option = QtWidgets.QStyleOptionComboBox()
        self.initStyleOption(option)
        option.currentText = self.get_display_text()
        painter.drawComplexControl(QtWidgets.QStyle.ComplexControl.CC_ComboBox, option)
        painter.drawControl(QtWidgets.QStyle.ControlElement.CE_ComboBoxLabel, option)
