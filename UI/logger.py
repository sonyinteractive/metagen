from datetime import datetime
from qtpy import QtWidgets, QtCore


class Logger(QtWidgets.QWidget):
	""" A simple wrapper for logging messages to a list widget """

	def __init__(self, parent = None):
		super().__init__(parent)
		# Programmatically modify row height as QSS (Qt's CSS wrapper) can't reliably control it
		self.log_row_height = max(12, self.fontMetrics().height() + 4)
		
		self.main_layout = QtWidgets.QVBoxLayout(self)
		self.main_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.main_layout.setContentsMargins(0, 0, 0, 0)
		self.main_layout.setSpacing(0)

		self.log_list = QtWidgets.QListWidget()
		self.log_list.setAutoScroll(True)
		self.log_list.setSpacing(0)
		self.log_list.setUniformItemSizes(True)
		self.main_layout.addWidget(self.log_list)

	def Log(self, message: str):
		""" Adds a new log entry to the list for the provided string. Automatically clears the log after reaching 10000 entries """
		# Set a cap for number of log entries to prevent memory issues
		if(self.log_list.count() > 10000):
			self.log_list.clear()

		log_str = datetime.now().strftime("%H:%M:%S") + ": " + message
		new_item = QtWidgets.QListWidgetItem()
		new_item.setText(log_str)
		new_item.setSizeHint(QtCore.QSize(0, self.log_row_height))
		self.log_list.insertItem(self.log_list.count(), new_item)

	def Clear(self):
		""" Cleans the log by removing all entries """
		self.log_list.clear()
