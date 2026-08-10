import os

from qtpy import QtWidgets, QtCore, QtGui


class IndexFileSelectionInput(QtWidgets.QWidget):
	""" A custom wrapper for a file selection input that provides both a text input and corresponding browser button """
	SIG_USER_UPDATE = QtCore.Signal()
	
	def __init__(self, popup_title: str = ""):
		super().__init__()
		self.popup_title = popup_title

		self.main_layout = QtWidgets.QHBoxLayout(self)
		self.main_layout.setSpacing(4)
		self.main_layout.setContentsMargins(0,0,0,0)

		# Create the file input widget and corresponding file browser button
		self.input_widget = QtWidgets.QLineEdit()
		self.input_widget.textChanged.connect(self.SIG_USER_UPDATE)
		self.main_layout.addWidget(self.input_widget)

		self.file_select_button = QtWidgets.QToolButton()
		self.file_select_button.setObjectName("non-toolbar")
		self.file_select_button.clicked.connect(self.OpenFileBrowser)
		icon = QtGui.QIcon()
		icon.addPixmap(QtGui.QPixmap("UIContent:File.png"), QtGui.QIcon.Mode.Normal)
		self.file_select_button.setIcon(icon)
		self.main_layout.addWidget(self.file_select_button)

	def Get(self):
		return self.input_widget.text()

	def OpenFileBrowser(self):
		result = QtWidgets.QFileDialog.getOpenFileName(
			parent=self,
			caption=self.popup_title,
			filter="Index Files (*.csv)"
		)

		if result[0]:
			self.input_widget.setText(os.path.normpath(result[0]))


class IndexFileSaveInput(QtWidgets.QWidget):
	""" A custom wrapper for a file save input that provides both a text input and corresponding browser button """
	SIG_USER_UPDATE = QtCore.Signal()
	
	def __init__(self, popup_title: str = ""):
		super().__init__()
		self.popup_title = popup_title

		self.main_layout = QtWidgets.QHBoxLayout(self)
		self.main_layout.setSpacing(4)
		self.main_layout.setContentsMargins(0,0,0,0)

		# Create the file input widget and corresponding file browser button
		self.input_widget = QtWidgets.QLineEdit()
		self.input_widget.textChanged.connect(self.SIG_USER_UPDATE)
		self.main_layout.addWidget(self.input_widget)

		self.file_select_button = QtWidgets.QToolButton()
		self.file_select_button.setObjectName("non-toolbar")
		self.file_select_button.clicked.connect(self.OpenFileBrowser)
		icon = QtGui.QIcon()
		icon.addPixmap(QtGui.QPixmap("UIContent:Save.png"), QtGui.QIcon.Mode.Normal)
		self.file_select_button.setIcon(icon)
		self.main_layout.addWidget(self.file_select_button)

	def Get(self):
		return self.input_widget.text()

	def OpenFileBrowser(self):
		result = QtWidgets.QFileDialog.getSaveFileName(
			parent=self,
			caption=self.popup_title,
			filter="Index Files (*.csv)"
		)

		if result[0]:
			self.input_widget.setText(os.path.normpath(result[0]))