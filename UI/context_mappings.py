import os
import pyperclip
from qtpy import QtWidgets, QtGui, QtCore
import json

from Core import settings


class ContextMappings(QtWidgets.QWidget):
	SIG_USER_UPDATE = QtCore.Signal()
	SIG_LOG = QtCore.Signal(str)

	# Unique IDs to easily validate clipboard copy and paste commands. Each one of used to differentiate the given command
	CLIPBOARD_COPY_VALIDATION_ID = 'ea56d578707ebde8152a8d63151ae2f3'
	CLIPBOARD_DEEPCOPY_VALIDATION_ID = 'c284eeabc7ede46885264d426c3bf624'

	def __init__(self, parent = None):
		super().__init__(parent)

		self.context_layout = QtWidgets.QHBoxLayout(self)
		self.context_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.context_layout.setContentsMargins(0, 0, 0, 0)
		self.context_layout.setSpacing(0)

		self.archive_model = ArchiveModel()
		self.archive_tree = QtWidgets.QTreeView()
		self.archive_tree.setObjectName("context-mappings")
		self.archive_tree.setRootIsDecorated(False)
		self.archive_tree.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
		self.archive_tree.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
		self.archive_tree.header().setStretchLastSection(True)
		self.archive_tree.setModel(self.archive_model)
		self.context_layout.addWidget(self.archive_tree)
		self.archive_tree.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
		self.archive_tree.customContextMenuRequested.connect(self.CreateContextMenu)
		self.archive_tree.setVisible(False) # Hide table initially as it won't have data to show
		self.archive_tree.header().setDefaultSectionSize(round(self.width() / 4))
		self.archive_tree.setColumnWidth(0, round(self.width() / 3))

		# Create a starter message to indicate instructions to populate the view
		self.starting_message = QtWidgets.QLabel("No Project Active. Please Open a Project to populate this view")
		self.context_layout.addWidget(self.starting_message)
		
	def CreateContextMenu(self, pos):
		context_menu = ArchiveFileContextMenu(self)
		context_menu.a_set_mappings.triggered.connect(self.SetMappings)
		context_menu.a_copy_mappings.triggered.connect(self.CopyMappings)
		context_menu.a_paste_mappings.triggered.connect(self.PasteMappings)
		context_menu.a_deepcopy_mappings.triggered.connect(self.DeepCopyMappings)

		# Reveal the context menu, translating the local widget pos to a global pos
		context_menu.popup(self.archive_tree.mapToGlobal(pos))
	
	def SetMappings(self, mappings: str = ""):
		""" 
		QSlot: Prompt the user to define mappings for the selected file / folder. If 'mappings' is provided, skip the prompt
		and use it instead
		"""
		selected_index = self.archive_tree.selectedIndexes()[0]
		if not mappings:
			current_mappings = self.archive_model.data(selected_index.siblingAtColumn(self.archive_model.columnCount() - 1),  2)
			prompt = SetMappingsPrompt(current_mappings)
			mappings = prompt.GetMappings()
			if not mappings: 
				return

		# Record the mappings alongside the matching item
		self.archive_model.setData(selected_index.siblingAtColumn(self.archive_model.columnCount() - 1), mappings,  2)
		self.archive_model.active_mappings[settings.GetRelativePath(self.archive_model.filePath(selected_index))] = mappings

		self.SIG_USER_UPDATE.emit()

	def CopyMappings(self):
		""" QSlot: Copy the selected mappings to the clipboard """
		selected_index = self.archive_tree.selectedIndexes()[0]
		
		copy_target = self.archive_model.data(selected_index.siblingAtColumn(self.archive_model.columnCount() - 1), 2)
		pyperclip.copy(f"[{self.CLIPBOARD_COPY_VALIDATION_ID}]{copy_target}")

	def PasteMappings(self):
		""" 
		QSlot: Paste the mappings in the clipboard into the selected context mapping. This will fail if the
		clipboard data does is not formatted with the validation ID

		If the clipboard data is validated as DeepCopy data, recursively apply the metadata
		"""
		clipboard_data = pyperclip.paste()
		if clipboard_data.startswith(f"[{self.CLIPBOARD_COPY_VALIDATION_ID}]"):
			self.SetMappings(clipboard_data.removeprefix(f"[{self.CLIPBOARD_COPY_VALIDATION_ID}]"))

		elif clipboard_data.startswith(f"[{self.CLIPBOARD_DEEPCOPY_VALIDATION_ID}]"):
			selected_index = self.archive_tree.selectedIndexes()[0]
			if os.path.isdir(self.archive_model.filePath(selected_index)):
				# Ask the user to confirm before applying the deep copy as it may negatively impact existing mappings
				answer = QtWidgets.QMessageBox.question(
					self,
					'Deep Copy Confirmation', 
					"You are intending to apply the result of a Deep Copy to the selected folder. This may negatively impact " \
					"existing mappings. Do you wish to proceed?", 
					QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
				) 
				if answer == QtWidgets.QMessageBox.StandardButton.Yes:
					deepcopy_tar = settings.GetRelativePath(self.archive_model.filePath(selected_index))
					
					# Get the extracted folder name from the clipboard
					deepcopy_src = clipboard_data.removeprefix(f"[{self.CLIPBOARD_DEEPCOPY_VALIDATION_ID}]")
					cloned_mappings = {}

					# Loop through all active mappings and clone those that match the deepcopy source into a new dict
					for path, mappings in self.archive_model.active_mappings.items():
						if path.startswith(deepcopy_src):
							cloned_mappings[path.replace(deepcopy_src, deepcopy_tar, 1)] = mappings

					# Merge in the updated copies
					self.archive_model.active_mappings.update(cloned_mappings)

					self.SIG_LOG.emit("Deep Copy Complete!")
					self.SIG_USER_UPDATE.emit()
			else:
				self.SIG_LOG.emit("Unable to Paste - The clipboard data is from a Deep Copy, which can only be pasted on Folders")
		else:
			print("Invalid data", clipboard_data)
	
	def DeepCopyMappings(self):
		""" QSlot: Copy the selected folder name to the clipboard """
		selected_index = self.archive_tree.selectedIndexes()[0]
		selected_file_path = self.archive_model.filePath(selected_index)

		if os.path.isdir(selected_file_path):
			pyperclip.copy(f"[{self.CLIPBOARD_DEEPCOPY_VALIDATION_ID}]{settings.GetRelativePath(selected_file_path)}")
		else:
			self.SIG_LOG.emit("Unable to Deep Copy - This operation only works on Folders")

	def PopulateContextMappings(self):
		"""
		Populates the context mappings table, creating items for the path and mappings
		"""
		self.starting_message.setVisible(False)
		self.archive_tree.setVisible(True)
		
		# Set the tree root so the file system is loaded
		if not settings.active_project_data['Configuration']['Archive Root']:
			self.SIG_LOG.emit("Unable to reload the file system - the 'Archive Root' is not set.")
		elif not os.path.exists(settings.active_project_data['Configuration']['Archive Root']):
			self.SIG_LOG.emit("Unable to reload the file system - the 'Archive Root' does not exist.")
		else:
			self.archive_model.setRootPath(settings.active_project_data['Configuration']['Archive Root'])
			self.archive_tree.setRootIndex(self.archive_model.index(settings.active_project_data['Configuration']['Archive Root']))

		self.archive_model.active_mappings = settings.active_project_data['ContextMappings']

	def CleanInvalidMappings(self):
		""" Removes any invalid active mappings  """
		if settings.active_project_data['ContextMappings']:
			mappings_to_remove = []
			for path, mappings in settings.active_project_data['ContextMappings'].items():
				if not os.path.exists(os.path.join(settings.GetArchiveRoot(), path)):
					mappings_to_remove.append(path)
			
			if mappings_to_remove:
				prompt = CleanInvalidMappingsPrompt(mappings_to_remove)
				if prompt.ConfirmRemoval():
					for mapping in mappings_to_remove:
						del settings.active_project_data['ContextMappings'][mapping]

					self.SIG_LOG.emit("Invalid Mappings Clean Complete!")
					self.SIG_USER_UPDATE.emit()
				else:
					self.SIG_LOG.emit("Invalid Mappings Clean Cancelled")
			else:
				QtWidgets.QMessageBox.about(self, "No Invalid Mappings", "There are no invalid mappings in the active project. All mappings refer to files that exist on disk.")
		else:
			self.SIG_LOG.emit("Unable to clean invalid mappings - No mappings are set")

	def GetAll(self) -> dict:
		""" Build a dict from all mappings return it """
		# QModelIndex rootIndex = model->index(model->rootPath());
		return self.archive_model.active_mappings


class ArchiveModel(QtGui.QFileSystemModel):
	def __init__(self, parent = None):
		# The QFileSystemModel is complex construct which functions as a live file system, meaning it doesn't use 'Items' in
		# the same way the QStandardItemModel does. You can't easily embed custom data (such as the mappings) in the listed
		# files.
		#
		# To get around this, we use a custom lookup of {<file_path>: <mappings>} stored in the model, and have the relevant 
		# column indexes look up their values in that dict.
		self.active_mappings = {}

		super().__init__(parent)

	def columnCount(self, parent = QtCore.QModelIndex()):
		return super(ArchiveModel, self).columnCount() + 1
	
	def headerData(self, section, orientation, role = ...):
		if section == self.columnCount() - 1:
			if role == QtCore.Qt.ItemDataRole.DisplayRole:
				return "Mappings"
			if role == QtCore.Qt.ItemDataRole.TextAlignmentRole:
				return QtCore.Qt.AlignmentFlag.AlignHCenter
		
		return super().headerData(section, orientation, role)
	
	def data(self, index, role):
		if index.column() == self.columnCount() - 1:
			if role == QtCore.Qt.ItemDataRole.DisplayRole or role == QtCore.Qt.ItemDataRole.EditRole:
				# Lookup the mappings for this path if applicable
				full_path = self.filePath(index)
				path_lookup = settings.GetRelativePath(full_path)
				if path_lookup in self.active_mappings:
					return self.active_mappings[path_lookup]
				
				return ""

			if role == QtCore.Qt.ItemDataRole.TextAlignmentRole:
				return QtCore.Qt.AlignmentFlag.AlignHCenter
	
		return super(ArchiveModel, self).data(index, role)
	
	def setData(self, index, value, role = ...):
		if index.column() == self.columnCount() - 1:
			if role == QtCore.Qt.ItemDataRole.EditRole:
				self.dataChanged.emit(index, index)
				return True
		return super().setData(index, value, role)
	
	
class ArchiveFileContextMenu(QtWidgets.QMenu):
	SIG_SET_MAPPINGS = QtCore.Signal()
	
	def __init__(self, parent):
		super().__init__(parent)

		# Create each of the possible actions
		#@TODO: Add special actions when selecting folders (IE. Deep Copy)
		self.a_set_mappings = QtGui.QAction("Set Mappings", self)
		self.a_copy_mappings = QtGui.QAction("Copy Mappings", self)
		self.a_deepcopy_mappings = QtGui.QAction("Deep Copy Mappings", self)
		self.a_paste_mappings = QtGui.QAction("Paste Mappings", self)
		self.addAction(self.a_set_mappings)
		self.addAction(self.a_copy_mappings)
		self.addAction(self.a_deepcopy_mappings)
		self.addAction(self.a_paste_mappings)

class SetMappingsPrompt(QtWidgets.QDialog):
	def __init__(self, current_mappings: str = ""):
		super().__init__()
		self.mapping_row_height = max(12, self.fontMetrics().height() + 4)

		# Hide the OS header to lock its position
		self.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)
		self.resize(480, 300)
		self.main_layout = QtWidgets.QVBoxLayout(self)
		self.sub_layout = QtWidgets.QHBoxLayout()
		self.main_layout.addLayout(self.sub_layout)

		# Available Mappings List
		self.available_mappings_layout = QtWidgets.QVBoxLayout()
		self.sub_layout.addLayout(self.available_mappings_layout)
		self.available_mappings_label = QtWidgets.QLabel("Available")
		self.available_mappings_layout.addWidget(self.available_mappings_label)
		self.search_input = QtWidgets.QLineEdit(self)
		self.search_input.setPlaceholderText("Search...")
		self.search_input.textEdited.connect(self.GetSearchedMappings)  # Re-search on every char input
		self.available_mappings_layout.addWidget(self.search_input)
		self.available_mappings = QtWidgets.QListWidget()
		self.available_mappings.setSpacing(0)
		self.available_mappings.setUniformItemSizes(True)
		self.available_mappings.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
		self.available_mappings.itemClicked.connect(self.AvailableMappingSelected)
		self.available_mappings_layout.addWidget(self.available_mappings)

		# Buttons
		self.editing_button_layout = QtWidgets.QVBoxLayout()
		self.sub_layout.addLayout(self.editing_button_layout)
		self.add_mapping_button = QtWidgets.QPushButton()
		self.add_mapping_button.setIcon(QtGui.QIcon(QtGui.QPixmap("UIContent:Plus.png")))
		self.add_mapping_button.setText("Select")
		self.add_mapping_button.clicked.connect(self.SelectMapping)
		self.editing_button_layout.addWidget(self.add_mapping_button, 0, QtCore.Qt.AlignmentFlag.AlignBottom)
		self.remove_mapping_button = QtWidgets.QPushButton()
		self.remove_mapping_button.setIcon(QtGui.QIcon(QtGui.QPixmap("UIContent:Minus.png")))
		self.remove_mapping_button.setText("Unselect")
		self.remove_mapping_button.clicked.connect(self.UnselectMapping)
		self.editing_button_layout.addWidget(self.remove_mapping_button, 0, QtCore.Qt.AlignmentFlag.AlignTop)

		# Selected Mappings List
		self.selected_mappings_layout = QtWidgets.QVBoxLayout()
		self.sub_layout.addLayout(self.selected_mappings_layout)
		self.selected_mappings_label = QtWidgets.QLabel("Selected")
		self.selected_mappings_layout.addWidget(self.selected_mappings_label)
		self.selected_mappings = QtWidgets.QListWidget()
		self.selected_mappings.setSpacing(0)
		self.selected_mappings.setUniformItemSizes(True)
		self.selected_mappings.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
		self.selected_mappings.itemClicked.connect(self.SelectedMappingSelected)
		self.selected_mappings_layout.addWidget(self.selected_mappings)

		# Confirmation Buttons
		self.button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
		self.button_box.accepted.connect(self.accept)
		self.button_box.rejected.connect(self.reject)
		self.main_layout.addWidget(self.button_box)

		# Load the mapping DB, then populate the list of available options
		self.loaded_mapping_db = []
		with open(settings.metagen_context_mappings_db, 'r') as db_file:
			self.loaded_mapping_db = json.load(db_file)
			
		for db_mapping in self.loaded_mapping_db:
			if current_mappings:
				# To ensure parity, as mapping options are loaded, only allow them to exist in one of the two lists
				split_cur_mappings = dict.fromkeys(current_mappings.split(", "), '')
				if db_mapping in split_cur_mappings:
					self.selected_mappings.addItem(self.CreateMappingItem(db_mapping))
				else:
					self.available_mappings.addItem(self.CreateMappingItem(db_mapping))
			else:
				self.available_mappings.addItem(self.CreateMappingItem(db_mapping))

	def GetMappings(self) -> str:
		"""
		Activate the dialog, and return the full path of the selected mappings. If none were chosen, return an
		empty string
		"""
		if self.exec():
			selected_mappings = []
			for row in range(0, self.selected_mappings.count()):
				selected_mappings.append(self.selected_mappings.item(row).text())

			if selected_mappings:
				return ', '.join(selected_mappings)

		return ""

	def GetSearchedMappings(self):
		""" Use the search_input text to hide all mappings that don't have it as a substring. Reveal those that do """
		self.available_mappings.clearSelection()
		search_criteria = self.search_input.text().lower()
		for row in range(0, self.available_mappings.count()):
			if search_criteria not in self.available_mappings.item(row).text().lower():
				self.available_mappings.setRowHidden(row, True)
			else:
				self.available_mappings.setRowHidden(row, False)
	
	def SelectMapping(self):
		""" Slot: Add the selected available mappings to the selected mappings list """
		# Duplicate the selected available mappings to the selected list
		mappings_to_add = self.available_mappings.selectedItems()
		for mapping in mappings_to_add:
			self.selected_mappings.addItem(self.CreateMappingItem(mapping.text()))

		# Remove the originals from the available list so the user can't select them again
		for mapping in mappings_to_add:
			self.available_mappings.takeItem(self.available_mappings.row(mapping))

	def UnselectMapping(self):
		""" Slot: Return the selected 'selected' mappings to the available mappings list """
		# Duplicate the selected 'selected' mappings to the available list
		mappings_to_remove = self.selected_mappings.selectedItems()
		for mapping in mappings_to_remove:
			self.available_mappings.addItem(self.CreateMappingItem(mapping.text()))

		# Remove the originals from the selected list so the user can't select them again
		for mapping in mappings_to_remove:
			self.selected_mappings.takeItem(self.selected_mappings.row(mapping))

	def AvailableMappingSelected(self):
		""" Slot: When an available mapping is selected, deselect all mappings in the 'selected' list """
		self.selected_mappings.clearSelection()

	def SelectedMappingSelected(self):
		""" Slot: When a selected mapping is selected, deselect all mappings in the 'available' list """
		self.available_mappings.clearSelection()

	def CreateMappingItem(self, mapping_name: str) -> QtWidgets.QListWidgetItem:
		new_item = QtWidgets.QListWidgetItem(mapping_name)
		new_item.setSizeHint(QtCore.QSize(0, self.mapping_row_height))
		return new_item


class CleanInvalidMappingsPrompt(QtWidgets.QDialog):
	def __init__(self, mappings_to_remove: list):
		super().__init__()

		self.mappings_to_remove = mappings_to_remove
		self.mapping_row_height = max(12, self.fontMetrics().height() + 4)

		# Hide the OS header to lock its position
		self.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)
		self.resize(480, 300)
		self.main_layout = QtWidgets.QVBoxLayout(self)
		
		self.tm_description = QtWidgets.QLabel("This is a list of mappings in the MetaGen project file that do not apply to a file in the active archive root, or do not presently exist on disk. By clicking 'Ok', you agree that these will be removed from the project.")
		self.tm_description.setWordWrap(True)
		self.main_layout.addWidget(self.tm_description)

		self.mappings_list = QtWidgets.QListWidget()
		self.mappings_list.setSpacing(0)
		self.mappings_list.setUniformItemSizes(True)
		self.mappings_list.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
		self.main_layout.addWidget(self.mappings_list)

		# Confirmation Buttons
		self.button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
		self.button_box.accepted.connect(self.accept)
		self.button_box.rejected.connect(self.reject)
		self.main_layout.addWidget(self.button_box)

		# Populate the mapping list
		for mapping in self.mappings_to_remove:
			new_item = QtWidgets.QListWidgetItem(mapping)
			new_item.setSizeHint(QtCore.QSize(0, self.mapping_row_height))
			self.mappings_list.addItem(new_item)

	def ConfirmRemoval(self) -> bool:
		"""
		Activate the dialog, and return whether the user agrees with the removal
		"""
		return self.exec() == QtWidgets.QDialog.DialogCode.Accepted
