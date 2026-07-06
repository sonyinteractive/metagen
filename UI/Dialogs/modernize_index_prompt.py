import os, sys
from qtpy import QtWidgets, QtCore, QtGui
from UI.Primitives.index_file_selector import *

class ModernizeIndexPrompt(QtWidgets.QDialog):
	def __init__(self, parent=None):
		super().__init__(parent)
		self.setWindowTitle("Modernize / Upgrade Index File")
		self.main_layout = QtWidgets.QVBoxLayout(self)

		# Add a warning notice to inform the user how the modernizing  works, and what to expect
		self.warning_notice = QtWidgets.QLabel("Modernizing an Index File means to upgrade its formatting to match what the latest\nversion of MetaGen expects, such as ensuring all necessary column are available.\n\nThis is a destructive change, and will update the Index file in-place.")
		self.main_layout.addWidget(self.warning_notice)

		self.target_layout = QtWidgets.QHBoxLayout()
		self.target_label = QtWidgets.QLabel("Target Index")
		self.target_input = IndexFileSelectionInput("Choose an Index File")
		self.target_layout.addWidget(self.target_label)
		self.target_layout.addWidget(self.target_input)
		self.main_layout.addLayout(self.target_layout)

		self.button_box = QtWidgets.QDialogButtonBox(self)

		# Use custom buttons here instead of the standard options due to errors disconnecting those signals which
		# prevents us performing validation prior to closing the dialog
		self.accept_button = QtWidgets.QPushButton(self.tr("&Ok"))
		self.accept_button.clicked.connect(self.ValidateInputs)
		self.accept_button.setDefault(True)
		self.reject_button = QtWidgets.QPushButton(self.tr("&Cancel"))
		self.reject_button.clicked.connect(self.reject)
		self.reject_button.setDefault(True)

		self.button_box.addButton(self.accept_button, self.button_box.ButtonRole.ActionRole)
		self.button_box.addButton(self.reject_button, self.button_box.ButtonRole.ActionRole)
		self.main_layout.addWidget(self.button_box)

	def ValidateInputs(self):
		if not os.path.exists(self.target_input.Get()):
			QtWidgets.QMessageBox.about(self, "Invalid Index Path", "Invalid Index Path'. Please ensure the target index exists")
		else:
			self.accept()
	
	def GetTargetPath(self) -> str:
		return self.target_input.Get()
	
