from qtpy import QtWidgets, QtCore
import csv
import pandas as pd
import itertools

from Core import settings


class IndexViewer(QtWidgets.QWidget):
	SIG_LOG = QtCore.Signal(str)

	def __init__(self, parent = None):
		super().__init__()
		self.max_rows = 10000

		self.main_layout = QtWidgets.QVBoxLayout(self)
		self.main_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.main_layout.setContentsMargins(0, 0, 0, 0)
		compact_row_height = max(12, self.fontMetrics().height() + 4)
		
		self.index_table = QtWidgets.QTableWidget()
		self.index_table.setColumnCount(len([entry.name for entry in settings.CommonMetadata]))
		self.index_table.setItemDelegate(MultilineDelegate())
		self.index_table.setTextElideMode(QtCore.Qt.TextElideMode.ElideNone)
		self.index_table.setWordWrap(False)
		self.index_table.verticalHeader().setDefaultSectionSize(compact_row_height)
		self.index_table.horizontalHeader().setStretchLastSection(True)  # Disable to allow custom sizing
		self.main_layout.addWidget(self.index_table)
		self.index_table.setVisible(False)  # Hide table initially as it won't have data to show

		# Create a starter message to indicate instructions to populate the view
		self.starting_message = QtWidgets.QLabel("No Index Active. Please click 'Index -> Load Index' to populate this view")
		self.main_layout.addWidget(self.starting_message)

	def Load(self, file_path: str):
		""" Loads the given index csv file path, and populates the view with the contents """
		self.index_table.clear()
		self.index_table.setRowCount(0)

		# Read in the file and fetch the column names
		with open(file_path, 'r', encoding='UTF-8') as tar_file:
			reader = csv.DictReader(tar_file)
			self.index_table.setHorizontalHeaderLabels([entry.name for entry in settings.CommonMetadata])

			# Slice the CSV data and fetch only enough data up to the maximum
			for row in itertools.islice(reader, self.max_rows):
				self.index_table.insertRow(self.index_table.rowCount())

				cur_col = 0
				for col_name, row_val in row.items():
					new_item = QtWidgets.QTableWidgetItem()
					self.index_table.setItem(self.index_table.rowCount()-1, cur_col, new_item)
					
					if col_name == settings.CommonMetadata.ASSET_METADATA.name:
						# The Asset Metadata column contains a nested dict of columns. Instead of expanding this, we add a button
						# which spawns a dialog containing the data for that file
						new_item.setText(row_val.replace("',", "',\n"))
					else:
						new_item.setText(row_val)

					cur_col += 1
			
		self.starting_message.setVisible(False)
		self.index_table.setVisible(True)

class MultilineDelegate(QtWidgets.QStyledItemDelegate):
	def __init__(self, parent=None):
		super().__init__(parent)

	def createEditor(self, parent, option, index):
		return QtWidgets.QPlainTextEdit(parent)
		
	def setEditorData(self, editor: QtWidgets.QPlainTextEdit, index):
		editor.setPlainText(index.data())
	
	def setModelData(self, editor: QtWidgets.QPlainTextEdit, model, index):
		# Allow editing, but prevent saving any changes
		pass
