import uuid
from qtpy import QtWidgets, QtCore, QtGui


class Monitor(QtWidgets.QWidget):
	""" A visualizer for what MetaGen subprocesses are doing when executing index generation """

	def __init__(self, parent = None):
		super().__init__(parent)
		compact_row_height = max(12, self.fontMetrics().height() + 4)
		
		self.main_layout = QtWidgets.QVBoxLayout(self)
		self.main_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.main_layout.setContentsMargins(0, 0, 0, 0)
		self.main_layout.setSpacing(0)

		self.process_table = QtWidgets.QTableView()
		self.process_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
		self.process_table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
		self.process_table.setAlternatingRowColors(True)
		self.process_table.setSortingEnabled(False)
		self.process_table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
		self.process_table.setAutoScroll(True)
		self.process_table.setWordWrap(False)
		self.process_table.horizontalHeader().setStretchLastSection(True)
		self.process_table.verticalHeader().setDefaultSectionSize(compact_row_height)
		self.process_table.verticalHeader().setMinimumSectionSize(compact_row_height)
		self.process_table.verticalHeader().setVisible(False)
		self.main_layout.addWidget(self.process_table)

		self._model = _ProcessTableModel(self)
		self.process_table.setModel(self._model)

	def RegisterOrUpdateProcess(self, process_id: uuid, value: str = ""):
		""" Update a process entry that matches the provided id, or registers it if it doesn't exist. """
		return self._model.RegisterOrUpdateProcess(process_id, value)

	def DeregisterProcess(self, id) -> bool:
		""" Deregisters a process that matches the provided id from the table. Return whether the removal was successful """
		return self._model.DeregisterProcess(id)

	def Clear(self):
		""" Remove all registered processes """
		self._model.Clear()
		

class _ProcessTableModel(QtCore.QAbstractTableModel):
	""" Table model optimized for rapid, multi-process updates of UUID->string pairs """

	def __init__(self, parent=None):
		super().__init__(parent)
		# To ensure the absolute highest forms of speed we can squeeze out of this setup, we need a few different data objects
		# to store information in different ways. 
		self._process_rows = {}  # UUID -> Value dict (Needed for fast dataChanged targeting)
		self._pids = []  # Row order for the table. Maps row -> UUID (Needed as the model operates on row indexes, not UUIDs)
		self._processes = {}  # UUID -> Process Target (Allows for O(1) updates/lookups)

		# Visual elements
		self._idle_icon = self._CreateStatusIcon(QtGui.QColor(70, 160, 70))
		self._busy_icon = self._CreateStatusIcon(QtGui.QColor(200, 70, 70))

	def _CreateStatusIcon(self, color: QtGui.QColor, size: int = 8) -> QtGui.QIcon:
		pixmap = QtGui.QPixmap(size, size)
		pixmap.fill(QtCore.Qt.GlobalColor.transparent)
		painter = QtGui.QPainter(pixmap)
		painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
		painter.setBrush(QtGui.QBrush(color))
		painter.setPen(QtCore.Qt.PenStyle.NoPen)
		painter.drawEllipse(0, 0, size - 1, size - 1)
		painter.end()
		return QtGui.QIcon(pixmap)
		
	def rowCount(self, parent=QtCore.QModelIndex()):
		if parent.isValid():
			return 0
		return len(self._pids)

	def columnCount(self, parent=QtCore.QModelIndex()):
		if parent.isValid():
			return 0
		return 2

	def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):
		if not index.isValid():
			return None

		row = index.row()
		col = index.column()

		# Use the row to fetch the UUID from the IDs list, and depending on what column we're targeting, return the corresponding data
		process_id = self._pids[row]
		if role == QtCore.Qt.ItemDataRole.DisplayRole:
			if col == 0:
				return str(process_id)
			if col == 1:
				return self._processes.get(process_id, "")
			
		# Show a visual indicator based on the process status
		if role == QtCore.Qt.ItemDataRole.DecorationRole and col == 0:
			return self._busy_icon if self._processes.get(process_id, "") else self._idle_icon
		return None

	def headerData(self, section, orientation, role=QtCore.Qt.ItemDataRole.DisplayRole):
		if role != QtCore.Qt.ItemDataRole.DisplayRole:
			return None
		
		if orientation == QtCore.Qt.Orientation.Horizontal:
			return "Process ID" if section == 0 else "File Target"
		
		return str(section + 1)

	def RegisterOrUpdateProcess(self, process_id: uuid, value: str):
		""" Updates the process entry that matches the given ID, or registers it if one is not fond """
		row = self._process_rows.get(process_id)
		
		if row is not None:
			self._processes[process_id] = value
			left = self.index(row, 0)
			right = self.index(row, 1)
			self.dataChanged.emit(
				left,
				right,
				[QtCore.Qt.ItemDataRole.DisplayRole, QtCore.Qt.ItemDataRole.DecorationRole],
			)
			return process_id

		row = len(self._pids)
		self.beginInsertRows(QtCore.QModelIndex(), row, row)
		self._pids.append(process_id)
		self._processes[process_id] = value
		self._process_rows[process_id] = row
		self.endInsertRows()
		return process_id

	def DeregisterProcess(self, process_id):
		""" Removes the process matching the given ID """
		row = self._process_rows.get(process_id)
		if row is None:
			return False

		self.beginRemoveRows(QtCore.QModelIndex(), row, row)
		self._pids.pop(row)
		self._processes.pop(process_id, None)
		self._process_rows.pop(process_id, None)
		for pid_index in range(row, len(self._pids)):
			self._process_rows[self._pids[pid_index]] = pid_index
		self.endRemoveRows()

		return True

	def Clear(self):
		""" Empties the model and view, clearing all stored values """
		self.beginResetModel()
		self._process_rows.clear()
		self._pids.clear()
		self._processes.clear()
		self.endResetModel()
