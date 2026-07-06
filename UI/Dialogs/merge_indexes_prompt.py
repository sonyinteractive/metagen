import os, sys
from qtpy import QtWidgets, QtCore, QtGui
from UI.Primitives.index_file_selector import *


class MergeIndexesPrompt(QtWidgets.QDialog):
	def __init__(self, parent=None):
		super().__init__(parent)
		self.setWindowTitle("Configure Merge")
		self.main_layout = QtWidgets.QVBoxLayout(self)

		# Add a warning notice to inform the user how the merge works, and what to expect
		self.warning_notice = QtWidgets.QLabel("During merging, if items with matching hashes are found in both the Source and Target files, only\nthe versions in the Target will be used.")
		self.main_layout.addWidget(self.warning_notice)

		self.source_layout = QtWidgets.QHBoxLayout()
		self.source_label = QtWidgets.QLabel("Source Index")
		self.source_input = IndexFileSelectionInput("Choose a Merge Source Index")
		self.source_layout.addWidget(self.source_label)
		self.source_layout.addWidget(self.source_input)
		self.main_layout.addLayout(self.source_layout)

		self.target_layout = QtWidgets.QHBoxLayout()
		self.target_label = QtWidgets.QLabel("Target Index")
		self.target_input = IndexFileSelectionInput("Choose a Merge Target Index")
		self.target_layout.addWidget(self.target_label)
		self.target_layout.addWidget(self.target_input)
		self.main_layout.addLayout(self.target_layout)

		self.merged_index_layout = QtWidgets.QHBoxLayout()
		self.merged_index_label = QtWidgets.QLabel("Merged Index Output")
		self.merged_index_input = IndexFileSaveInput("Choose Where to Save the Merged Copy To")
		self.merged_index_layout.addWidget(self.merged_index_label)
		self.merged_index_layout.addWidget(self.merged_index_input)
		self.main_layout.addLayout(self.merged_index_layout)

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
		if not os.path.exists(self.source_input.Get()):
			QtWidgets.QMessageBox.about(self, "Invalid Source Path", "Invalid Source Path'. Please ensure the source path exists")
		elif not os.path.exists(self.target_input.Get()):
			QtWidgets.QMessageBox.about(self, "Invalid Target Path", "Invalid Target Path'. Please ensure the Target path exists")
		else:
			self.accept()

	def GetSourcePath(self) -> str:
		return self.source_input.Get()
	
	def GetTargetPath(self) -> str:
		return self.target_input.Get()
	
	def GetMergePath(self) -> str:
		return self.merged_index_input.Get()
