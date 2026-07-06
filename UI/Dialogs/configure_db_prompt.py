import os, sys
from qtpy import QtWidgets, QtCore, QtGui

from Core import settings, database

class ConfigureDBPrompt(QtWidgets.QDialog):
	SIG_LOG = QtCore.Signal(str)

	def __init__(self, parent=None):
		super().__init__(parent)
		self.setWindowTitle("Configure Database")
		self.setFixedWidth(300)
		self.main_layout = QtWidgets.QVBoxLayout(self)

		self.db_service_layout = QtWidgets.QHBoxLayout()
		self.db_service_label = QtWidgets.QLabel("Service")
		self.db_options = QtWidgets.QComboBox()
		self.db_options.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
		for service in database.DBService:
			self.db_options.addItem(service.name)
		self.db_options.setCurrentText(database.service.name)
		self.db_service_layout.addWidget(self.db_service_label)
		self.db_service_layout.addWidget(self.db_options)
		self.main_layout.addLayout(self.db_service_layout)

		self.db_token_layout = QtWidgets.QHBoxLayout()
		self.db_token_label = QtWidgets.QLabel("Auth Token")
		self.db_token_input = QtWidgets.QLineEdit()
		self.db_token_input.setText(database.token)
		self.db_token_layout.addWidget(self.db_token_label)
		self.db_token_layout.addWidget(self.db_token_input)
		self.main_layout.addLayout(self.db_token_layout)

		self.db_url_layout = QtWidgets.QHBoxLayout()
		self.db_url_label = QtWidgets.QLabel("API URL")
		self.db_url_input = QtWidgets.QLineEdit()
		self.db_url_input.setText(database.url)
		self.db_url_layout.addWidget(self.db_url_label)
		self.db_url_layout.addWidget(self.db_url_input)
		self.main_layout.addLayout(self.db_url_layout)

		self.test_button = QtWidgets.QPushButton("Test Connection")
		self.test_button.clicked.connect(self.ValidateConnection)
		self.result_text = QtWidgets.QLabel()
		self.result_text.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.main_layout.addWidget(self.test_button)
		self.main_layout.addWidget(self.result_text)

		self.button_box = QtWidgets.QDialogButtonBox(self)

		# Use custom buttons here instead of the standard options due to errors disconnecting those signals which
		# prevents us performing validation prior to closing the dialog
		self.accept_button = QtWidgets.QPushButton(self.tr("&Save"))
		self.accept_button.clicked.connect(self.accept)
		self.accept_button.setDefault(True)
		self.reject_button = QtWidgets.QPushButton(self.tr("&Cancel"))
		self.reject_button.clicked.connect(self.reject)
		self.reject_button.setDefault(True)

		self.button_box.addButton(self.accept_button, self.button_box.ButtonRole.ActionRole)
		self.button_box.addButton(self.reject_button, self.button_box.ButtonRole.ActionRole)
		self.main_layout.addWidget(self.button_box)

	def GetDBService(self):
		return self.db_options.currentText()

	def GetDBToken(self):
		return self.db_token_input.text()
	
	def GetDBURL(self):
		return self.db_url_input.text()

	def ValidateConnection(self):
		result = database.TestConnection(database.DBService[self.db_options.currentText()], self.db_token_input.text(), self.db_url_input.text())
		if result[0]:
			self.result_text.setStyleSheet("QLabel{color: lawngreen;}")
			self.result_text.setText('Success')
		else:
			self.SIG_LOG.emit(f"Connection test failed: {result[1]}")
			self.result_text.setStyleSheet("QLabel{color: red;}")
			self.result_text.setText('Failed')