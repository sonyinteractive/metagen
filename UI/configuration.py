import os
from typing import Tuple
from pathlib import Path
from enum import Enum
from qtpy import QtWidgets, QtCore, QtGui

from Core import settings

""" An enum representing the different types of input browsers that can be used to simplify path specification """
class FileBrowserType(Enum):
	NoBrowser = 0
	ExistingFile = 1
	ExistingFolder = 2
	NewFile = 3

class Configuration(QtWidgets.QWidget):
	SIG_USER_UPDATE = QtCore.Signal()
	SIG_LOG = QtCore.Signal(str)

	def __init__(self, parent = None):
		super().__init__(parent)
		self.config_layout = QtWidgets.QVBoxLayout(self)
		self.config_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
		self.config_layout.setContentsMargins(0, 0, 0, 0)

		self.config_tree = ConfigurationTree()
		self.config_tree.SIG_USER_UPDATE.connect(self.SIG_USER_UPDATE)
		self.config_layout.addWidget(self.config_tree)
		self.config_tree.setVisible(False)  # Hide table initially as it won't have data to show

		# Configuration Settings
		self.title_id_item = None
		self.archive_root_item = None
		self.index_output_item = None
		self.index_filter_item = None
		self.enable_preview_mode = None
		self.enable_generate_previews = None
		self.preview_filter_item = None
		self.preview_output = None

		# Create a starter message to indicate instructions to populate the view
		self.starting_message = QtWidgets.QLabel("No Project Active. Please Open a Project to populate this view")
		self.config_layout.addWidget(self.starting_message)

	def PopulateConfiguration(self):
		"""
		Populates the configurable table, creating items for the config name and value
		"""
		data = settings.active_project_data["Configuration"]
		
		# Hide the starting screen
		self.starting_message.setVisible(False)
		self.config_tree.setVisible(True)

		self.config_tree.clear()

		# Since the configuration screen is more involved and functions more to control how MetaGen runs, the inputs
		# are created manually to allow finer control
		self.config_tree.AddSectionHeader("Project Details", True)
		self.title_id_item = self.config_tree.AddItem("Title Unique ID", data["Title Unique ID"])
		self.archive_root_item = self.config_tree.AddItem("Archive Root", data["Archive Root"], FileBrowserType.ExistingFolder)
		
		self.config_tree.AddSectionHeader("Index Generation")
		self.index_filter_item = self.config_tree.AddItem("Index Filter", data["Index Filter"], FileBrowserType.ExistingFolder)
		self.index_output_item = self.config_tree.AddItem("Index Output", data["Index Output"], FileBrowserType.NewFile)
		self.enable_preview_mode = self.config_tree.AddCheckboxItem(
			"Enable Preview Mode", 
			data["Enable Preview Mode"], 
			"Disables index generation and instead only shows the number of files that *would* be indexed."
		)

		self.config_tree.AddSectionHeader("Asset Tools")
		self.preview_filter_item = self.config_tree.AddItem("Preview Filter", data["Preview Filter"], FileBrowserType.ExistingFolder)
		self.preview_output = self.config_tree.AddItem("Preview Output Directory", data["Preview Output Directory"], FileBrowserType.ExistingFolder)
		
		self.config_tree.AddSectionHeader("Debugging Toggles")
		self.enable_perf_analysis = self.config_tree.AddCheckboxItem("Enable Performance Analysis", data["Enable Performance Analysis"])

	def GetAll(self) -> dict:
		""" Build a dict from all inputs and their names and return it """
		# Skip certain indices as they contain the section headers
		# @TODO: Evaluate whether there is a better way to do this
		data_to_return = {}
		data_to_return[self.config_tree.topLevelItem(1).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(1), 1).Get()
		data_to_return[self.config_tree.topLevelItem(2).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(2), 1).Get()
		data_to_return[self.config_tree.topLevelItem(4).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(4), 1).Get()
		data_to_return[self.config_tree.topLevelItem(5).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(5), 1).Get()
		data_to_return[self.config_tree.topLevelItem(6).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(6), 1).Get()
		data_to_return[self.config_tree.topLevelItem(8).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(8), 1).Get()
		data_to_return[self.config_tree.topLevelItem(9).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(9), 1).Get()
		data_to_return[self.config_tree.topLevelItem(11).text(0)] = self.config_tree.itemWidget(self.config_tree.topLevelItem(11), 1).Get()

		return data_to_return

class ConfigurationTree(QtWidgets.QTreeWidget):
	SIG_USER_UPDATE = QtCore.Signal()

	def __init__(self, parent=None) -> None:
		super().__init__(parent)

		self.setColumnCount(2)
		self.header().hide()
		self.setAutoScroll(False)
		self.setIndentation(0)
		self.setRootIsDecorated(False)
		self.header().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
		self.header().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Fixed)
		self.header().setStretchLastSection(False)
		self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
		self.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
		self.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)

	def AddItem(self, name: str, value: str = "", browser: FileBrowserType = FileBrowserType.NoBrowser) -> QtWidgets.QTreeWidgetItem:
		""" Wrapper for adding basic text input items into the configuration table """
		new_item = QtWidgets.QTreeWidgetItem()
		self.addTopLevelItem(new_item)
		new_item.setText(0, name)

		input_widget = ConfigurationInput(value, browser)
		input_widget.SIG_USER_UPDATE.connect(self.SIG_USER_UPDATE)
		self.setItemWidget(new_item, 1, input_widget)

		# Update column width (Can't be done in init until something has been put into the view)
		self.header().resizeSection(1, self.header().defaultSectionSize() * 3)

		return new_item
	
	def AddCheckboxItem(self, name: str, value: bool, tooltip: str = "") -> QtWidgets.QTreeWidgetItem:
		""" Wrapper for adding boolean input items into the configuration table """
		new_item = QtWidgets.QTreeWidgetItem()
		self.addTopLevelItem(new_item)
		new_item.setText(0, name)

		input_widget = ConfigurationCheckboxInput(value, tooltip)
		input_widget.SIG_USER_UPDATE.connect(self.SIG_USER_UPDATE)
		self.setItemWidget(new_item, 1, input_widget)

		# Update column width (Can't be done in init until something has been put into the view)
		self.header().resizeSection(1, self.header().defaultSectionSize() * 3)

		return new_item

	def AddSectionHeader(self, name: str, initial_header: bool = False):
		""" Wrapper for adding section headers into the configuration table """
		new_item = QtWidgets.QTreeWidgetItem()
		self.addTopLevelItem(new_item)
		
		label = QtWidgets.QLabel(name)
		label.setObjectName("h1")
		self.setItemWidget(new_item, 0, label)

		if not initial_header:
			new_item.setSizeHint(0, QtCore.QSize(0, 35))
			label.setAlignment(QtCore.Qt.AlignmentFlag.AlignBottom)


class ConfigurationInput(QtWidgets.QWidget):
	SIG_USER_UPDATE = QtCore.Signal()
	"""
	A custom wrapper for an input widget in the configuration tree. This is used to ensure the selection and focus
	system doesn't allow on-hover activation when input widgets are added directly to item views
	"""
	def __init__(self, value: str = "", browser: FileBrowserType = FileBrowserType.NoBrowser):
		super().__init__()

		self.entry_layout = QtWidgets.QHBoxLayout(self)
		self.entry_layout.setSpacing(4)
		self.entry_layout.setContentsMargins(0,2,0,2)
		self.input_widget = QtWidgets.QLineEdit()
		self.input_widget.setText(value)
		self.input_widget.textChanged.connect(self.SIG_USER_UPDATE)
		self.entry_layout.addWidget(self.input_widget)

		if browser:
			match(browser):
				case FileBrowserType.ExistingFolder:
					# Create a browser folder for searching for a folder that already exists
					self.file_select_button = QtWidgets.QToolButton()
					self.file_select_button.setObjectName("non-toolbar")
					self.file_select_button.clicked.connect(self.SelectExistingFolderBrowser)

					icon = QtGui.QIcon()
					icon.addPixmap(QtGui.QPixmap("UIContent:Folder.png"), QtGui.QIcon.Mode.Normal)
					self.file_select_button.setIcon(icon)
					self.entry_layout.addWidget(self.file_select_button)

				case FileBrowserType.NewFile:
					# Create a file browser for specifying a new file in an existing folder to create
					self.file_select_button = QtWidgets.QToolButton()
					self.file_select_button.setObjectName("non-toolbar")
					self.file_select_button.clicked.connect(self.SelectNewFileBrowser)

					icon = QtGui.QIcon()
					icon.addPixmap(QtGui.QPixmap("UIContent:File.png"), QtGui.QIcon.Mode.Normal)
					self.file_select_button.setIcon(icon)
					self.entry_layout.addWidget(self.file_select_button)

	def Get(self):
		return self.input_widget.text()

	def SelectExistingFolderBrowser(self):
		result = QtWidgets.QFileDialog.getExistingDirectory(
			parent=self,
			caption="Choose a Directory"
		)

		if result:
			abs_path = result.replace("/", "\\")
			try:
				rel_path = str(os.path.relpath(abs_path, Path(settings.active_project).parent))
			except ValueError:
				rel_path = abs_path
			self.input_widget.setText(rel_path)

	def SelectNewFileBrowser(self):
		selected_url, assigned_filter = QtWidgets.QFileDialog.getSaveFileUrl(
			parent=self,
			caption="Choose a File Name to Create in the Chosen Directory"
		)

		if selected_url.isValid() and not selected_url.isEmpty():
			abs_path = selected_url.toLocalFile()
			try:
				rel_path = str(os.path.relpath(abs_path, Path(settings.active_project).parent))
			except ValueError:
				rel_path = abs_path
			self.input_widget.setText(rel_path)


class ConfigurationCheckboxInput(QtWidgets.QWidget):
	SIG_USER_UPDATE = QtCore.Signal()
	"""
	A custom wrapper for a checkbox widget in the configuration tree. This is used to ensure the selection and focus
	system doesn't allow on-hover activation when input widgets are added directly to item views
	"""
	def __init__(self, value: bool = False, tooltip: str = ""):
		super().__init__()

		self.entry_layout = QtWidgets.QHBoxLayout(self)
		self.entry_layout.setSpacing(4)
		self.entry_layout.setContentsMargins(0,2,0,2)
		self.input_widget = QtWidgets.QCheckBox()
		self.input_widget.setToolTip(tooltip)
		self.input_widget.checkStateChanged.connect(self.SIG_USER_UPDATE)
		self.input_widget.setChecked(value)
		self.entry_layout.addWidget(self.input_widget, 	alignment=QtCore.Qt.AlignmentFlag.AlignVCenter
)

	def Get(self):
		return self.input_widget.isChecked()
