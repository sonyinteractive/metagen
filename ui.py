import sys, os, csv, json, shutil
from datetime import datetime
from enum import Enum
import qtawesome as qta
from qtpy import QtWidgets, QtGui, QtCore
from qtpy.QtWidgets import QWidget
from qtpy.QtCore import QTimer
import multiprocessing

from Core.core import MetaGen
from Core.worker_state import CreateWorkerState
from UI.context_mappings import ContextMappings
from UI.configuration import Configuration
from UI.database_viewer import DatabaseViewer
from UI.index_viewer import IndexViewer
from UI.logger import Logger
from UI.monitor import Monitor
from UI.Dialogs.merge_indexes_prompt import MergeIndexesPrompt
from UI.Dialogs.modernize_index_prompt import ModernizeIndexPrompt
from UI.Dialogs.configure_db_prompt import ConfigureDBPrompt
from Core import settings, database, utils


class MetaGenCoreFunctions(Enum):
	""" Available core functions for MetaGen that can be invoked """
	GenerateIndex=0
	GeneratePreviews=1

class MetaGenUI:
	def __init__(self):
		self.app = QtWidgets.QApplication(sys.argv)
		self.main_window = QtWidgets.QMainWindow()
		self.main_window.resize(QtCore.QSize(1080, 720))
		self.main_window.setWindowTitle(f"MetaGen v{settings.metagen_version}")

		QtCore.QDir.addSearchPath("UIContent", f"{settings.root}\\UIContent")

		theme_file = QtCore.QFile("UIContent:Theme_Dark.css")
		if theme_file.open(QtCore.QIODevice.OpenModeFlag.ReadOnly):
			self.app.setStyleSheet(QtCore.QTextStream(theme_file).readAll())
		
		# Build the core window widget object
		self.main_widget = QtWidgets.QWidget(self.main_window)
		self.main_window.setCentralWidget(self.main_widget)
		self.main_layout = QtWidgets.QVBoxLayout(self.main_widget)
		self.main_layout.setContentsMargins(0, 0, 0, 0)
		self.main_layout.setSpacing(0)

		# Main Tab Widget
		self.main_tab_widget = MainTabWidget()

		### Section 1 - Configuration
		self.configuration = Configuration()
		self.configuration.SIG_USER_UPDATE.connect(lambda: self.main_tab_widget.MarkDirty(0))
		self.main_tab_widget.addTab(self.configuration, "Configuration")

		### Section 2 - Database
		self.db_viewer = DatabaseViewer()
		self.db_viewer.SIG_USER_UPDATE.connect(lambda: self.main_tab_widget.MarkDirty(1))
		self.main_tab_widget.addTab(self.db_viewer, "Database")

		### Section 3 - Context Mappings
		self.context_mappings = ContextMappings()
		self.context_mappings.SIG_USER_UPDATE.connect(lambda: self.main_tab_widget.MarkDirty(2))
		self.main_tab_widget.addTab(self.context_mappings, "Context Mappings")

		### Section 4 - Index Viewer
		self.index_viewer = IndexViewer()
		self.main_tab_widget.addTab(self.index_viewer, "Index Viewer")

		### Section 5 - Output
		self.output_tab_widget = QtWidgets.QTabWidget()
		
		#### Sub Section A - Logger
		self.logger = Logger()
		self.output_tab_widget.addTab(self.logger, "Logger")
		self.output_tab_widget.setTabIcon(0, qta.icon("mdi6.list-box-outline", color='#2E6DB4'))

		#### Sub Section B - Monitor
		self.monitor = Monitor()
		self.output_tab_widget.addTab(self.monitor, "Monitor")
		self.output_tab_widget.setTabIcon(1, qta.icon("ri.node-tree", color='#2E6DB4'))

		# Setup connections now that all core elements are available
		self.configuration.SIG_LOG.connect(self.logger.Log)
		self.db_viewer.SIG_LOG.connect(self.logger.Log)
		self.context_mappings.SIG_LOG.connect(self.logger.Log)

		# Group sections under splitter which allows resizing
		self.main_resizer = QtWidgets.QSplitter()
		self.main_resizer.setOrientation(QtCore.Qt.Orientation.Vertical)
		self.main_resizer.setContentsMargins(0,0,0,0)
		self.main_resizer.setFixedSize(QtCore.QSize(300, 400))
		self.main_resizer.addWidget(self.main_tab_widget)
		self.main_resizer.addWidget(self.output_tab_widget)
		self.main_layout.addWidget(self.main_resizer)

		self.main_resizer.setStretchFactor(0, 8)
		self.main_resizer.setStretchFactor(1, 1)

		# Status Bar
		self.status_bar = StatusBar()
		self.main_layout.addWidget(self.status_bar)
		
		# *** Setup Menu Bar ***

		# Menu Bar
		self.menu_bar = QtWidgets.QMenuBar(self.main_window)
		self.main_window.setMenuBar(self.menu_bar)

		# 'File' Menu
		self.file_menu = QtWidgets.QMenu()
		self.file_menu.setTitle("File")
		self.menu_bar.addMenu(self.file_menu)

		self.a_new_project = QtGui.QAction()
		self.a_new_project.setText("New Project")
		self.a_new_project.setShortcut("Ctrl+Shift+N")
		self.a_new_project.triggered.connect(self.NewProject)
		self.file_menu.addAction(self.a_new_project)
		
		self.a_open_project = QtGui.QAction()
		self.a_open_project.setText("Open Project")
		self.a_open_project.setShortcut("Ctrl+O")
		self.a_open_project.triggered.connect(self.OpenProject)
		self.file_menu.addAction(self.a_open_project)

		self.a_save = QtGui.QAction()
		self.a_save.setText("Save")
		self.a_save.setShortcut("Ctrl+S")
		self.a_save.triggered.connect(self.Save)
		self.file_menu.addAction(self.a_save)

		self.a_save_as = QtGui.QAction()
		self.a_save_as.setText("Save As")
		self.a_save_as.triggered.connect(lambda: self.Save(show_prompt=True))
		self.file_menu.addAction(self.a_save_as)

		# 'Context Mappings' Menu
		self.context_mappings_menu = QtWidgets.QMenu()
		self.context_mappings_menu.setTitle("Context Mappings")
		self.menu_bar.addMenu(self.context_mappings_menu)

		self.a_reload = QtGui.QAction()
		self.a_reload.setText("Reload File System")
		self.a_reload.triggered.connect(self.ReloadFileSystem)
		self.context_mappings_menu.addAction(self.a_reload)

		self.a_clean_inv_mappings = QtGui.QAction()
		self.a_clean_inv_mappings.setText("Clean Invalid Mappings")
		self.a_clean_inv_mappings.triggered.connect(self.CleanInvalidMappings)
		self.context_mappings_menu.addAction(self.a_clean_inv_mappings)

		# 'Index' Menu
		self.index_menu = QtWidgets.QMenu()
		self.index_menu.setTitle("Index")
		self.menu_bar.addMenu(self.index_menu)

		self.a_gen_index = QtGui.QAction()
		self.a_gen_index.setText("Generate Index")
		self.a_gen_index.setShortcut("Ctrl+G")
		self.a_gen_index.triggered.connect(self.GenerateIndex)
		self.index_menu.addAction(self.a_gen_index)

		self.a_load_index = QtGui.QAction()
		self.a_load_index.setText("Load Index")
		self.a_load_index.setShortcut("Ctrl+Shift+O")
		self.a_load_index.triggered.connect(self.LoadIndex)
		self.index_menu.addAction(self.a_load_index)

		self.a_merge_indexes = QtGui.QAction()
		self.a_merge_indexes.setText("Merge Indexes")
		self.a_merge_indexes.setShortcut("Ctrl+Shift+M")
		self.a_merge_indexes.triggered.connect(self.MergeIndexes)
		self.index_menu.addAction(self.a_merge_indexes)

		self.a_modernize_index = QtGui.QAction()
		self.a_modernize_index.setText("Modernize Index")
		self.a_modernize_index.triggered.connect(self.ModernizeIndex)
		self.a_modernize_index.setToolTip("Updates the format of an index file to align with modern MetaGen expectations")
		self.index_menu.addAction(self.a_modernize_index)

		# 'Database' Menu
		self.database_menu = QtWidgets.QMenu()
		self.database_menu.setTitle("Database")
		self.menu_bar.addMenu(self.database_menu)

		self.a_configure_db = QtGui.QAction()
		self.a_configure_db.setText("Configure")
		self.a_configure_db.triggered.connect(self.ConfigureDB)
		self.database_menu.addAction(self.a_configure_db)

		self.a_download_title_details = QtGui.QAction()
		self.a_download_title_details.setText("Download Title Data")
		self.a_download_title_details.triggered.connect(self.DownloadTitleDetails)
		self.database_menu.addAction(self.a_download_title_details)
		
		# 'Tools' Menu
		self.tools_menu = QtWidgets.QMenu()
		self.tools_menu.setTitle("Tools")
		self.menu_bar.addMenu(self.tools_menu)

		self.a_generate_previews = QtGui.QAction()
		self.a_generate_previews.setText("Generate Asset Previews")
		self.a_generate_previews.triggered.connect(self.GeneratePreviews)
		self.tools_menu.addAction(self.a_generate_previews)

		# Initialize the database
		result = database.InitializeFromCache()
		if result[0]:
			self.status_bar.SetURL(database.url)
			self.status_bar.SetStatus(result[0])
			self.logger.Log("Successfully established database connection!")
		else:
			self.logger.Log(f"Database connection not set - Please configure this using 'Database->Configure'")

		# Set up the monitor timer
		self.mg_worker = None
		self.monitor_timer = QTimer()
		self.monitor_timer.setInterval(50)

	def GenerateIndex(self):
		""" Prompts the user to confirm before starting the index generation process. This executes in worker threads which won't
		lock the editor, but caution needs to be taken to prevent consecutive executions """
		if settings.active_project:
			# Check if the configuration settings have changed but have not been saved. If so, prompt the user to confirm as this
			# can lead to a misunderstanding
			#@TODO: Check if there is a smarter way to check for unsaved configuration settings than leaning on the tab icon. It's simple enough, but uh, kind of gross as well
			if not self.main_tab_widget.tabIcon(0).isNull():
				answer = QtWidgets.QMessageBox.question(
					self.main_window,
					'Generate Index Confirmation', 
					"There are unsaved changes to the Configuration settings. Generating an index may not use these changes. Would you still like to proceed?", 
					QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
				)

				if answer == QtWidgets.QMessageBox.StandardButton.No:
					return

			answer = QtWidgets.QMessageBox.question(
				self.main_window,
				'Generate Index Confirmation', 
				"Are you sure you want to generate an Index File? This may take some time and will lock MetaGen while running.", 
				QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
			)

			if answer == QtWidgets.QMessageBox.StandardButton.Yes:
				self.logger.Clear()

				# Start an instance of MetaGen on a second thread so it won't lock the main thread, 
				# and will allow GUI updates to continue
				self.mg_worker = MetaGenWorker(MetaGenCoreFunctions.GenerateIndex)
				self.mg_worker.SIG_FILE_SCAN_ENDED
				self.mg_worker.finished.connect(self.MetaGenThreadFinished)
				self.mg_worker.SIG_LOG.connect(self.logger.Log)
				self.mg_worker.SIG_FILE_SCAN_STARTED.connect(self.monitor.RegisterOrUpdateProcess)
				self.mg_worker.SIG_FILE_SCAN_ENDED.connect(self.monitor.DeregisterProcess)
				self.mg_worker.start()

				# Start polling the MetaGen process so we can refresh the monitor
				self.monitor_timer.timeout.connect(self.PollWorkerState)
				self.monitor_timer.start()
		else:
			QtWidgets.QMessageBox.about(self.main_window, "No Active Project", "Please Open or Create a MetaGen Project to Generate an Index")
			self.logger.Log("No Active Project - Please Open or Create a MetaGen Project to Generate an Index")

	def GeneratePreviews(self):
		""" Prompt the user to configure the asset preview generation process before executing it """
		if settings.active_project:
			# Check if the configuration settings have changed but have not been saved. If so, prompt the user to confirm as this
			# can lead to a misunderstanding
			if not self.main_tab_widget.tabIcon(0).isNull():
				answer = QtWidgets.QMessageBox.question(
					self.main_window,
					'Generate Asset Previews Confirmation', 
					"There are unsaved changes to the Configuration settings. Generating Asset Previews may not use these changes. Would you still like to proceed?", 
					QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
				)

				if answer == QtWidgets.QMessageBox.StandardButton.No:
					return

			# Ensure the preview output dir is set and valid
			if not os.path.exists(settings.GetConfigurationPath('Preview Output Directory')):
				QtWidgets.QMessageBox.about(self.main_window, "Invalid Preview Output Directory", "Please set a valid output directory for preview assets to be placed.")
				self.logger.Log("Invalid Preview Output Directory - Please set a valid output directory for preview assets to be placed.")
				return

			answer = QtWidgets.QMessageBox.question(
				self.main_window,
				'Generate Asset Previews Confirmation', 
				"Are you sure you want to generate asset previews? This may take some time and will lock MetaGen while running. This process will also consume a large amount of storage space, so please ensure you have the necessary space available.", 
				QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
			)

			if answer == QtWidgets.QMessageBox.StandardButton.Yes:
				self.logger.Clear()

				# Start an instance of MetaGen on a second thread so it won't lock the main thread, 
				# and will allow GUI updates to continue
				self.mg_worker = MetaGenWorker(MetaGenCoreFunctions.GeneratePreviews)
				self.mg_worker.SIG_FILE_SCAN_ENDED
				self.mg_worker.finished.connect(self.MetaGenThreadFinished)
				self.mg_worker.SIG_LOG.connect(self.logger.Log)
				self.mg_worker.SIG_FILE_SCAN_STARTED.connect(self.monitor.RegisterOrUpdateProcess)
				self.mg_worker.SIG_FILE_SCAN_ENDED.connect(self.monitor.DeregisterProcess)
				self.mg_worker.start()

				# Start polling the MetaGen process so we can refresh the monitor
				self.monitor_timer.timeout.connect(self.PollWorkerState)
				self.monitor_timer.start()
		else:
			QtWidgets.QMessageBox.about(self.main_window, "No Active Project", "Please Open or Create a MetaGen Project to Generate Asset Previews")
			self.logger.Log("No Active Project - Please Open or Create a MetaGen Project to Generate Asset Previews")


	def MetaGenThreadFinished(self):
		""" Slot: Executed when the spawned MetaGen QThread is complete """
		self.logger.log_list.scrollToBottom()
		if self.monitor_timer.isActive():
			self.monitor_timer.stop()
			self.monitor_timer.timeout.disconnect()

		self.monitor.Clear()

	def PollWorkerState(self):
		""" Queries the multiprocessing state of the running MetaGen instance, refreshing the U.I with the latest data """
		if not self.mg_worker or not self.mg_worker.isRunning():
			return
		
		if not self.mg_worker.worker_state:
			return

		pids = list(self.mg_worker.worker_state["pids"])
		statuses = list(self.mg_worker.worker_state["busy"])
		path_max = self.mg_worker.worker_state["path_max"]
		current_files = self.mg_worker.worker_state["current_files"]
		versions = list(self.mg_worker.worker_state["versions"])

		# Loop through every process and evaluate the current state, refreshing the corresponding U.I elements
		for process_index in range(0, len(pids)):
			cur_pid = pids[process_index]
			is_busy = statuses[process_index]
			
			if is_busy:
				# Grab the current write state as we start reading so we can ensure it remains the same after we're done reading
				starting_version = versions[process_index]
				if starting_version % 2 != 0:
					continue
				
				# Grab the current path from the char buffer
				start = process_index * path_max
				end = start + path_max
				file_path = "".join(current_files[start:end]).split("\0", 1)[0]

				# Now grab the write state again and see if it changed. If not, then the file path is likely complete
				ending_version = versions[process_index]
				if starting_version != ending_version or ending_version % 2 != 0:
					continue
				
				self.monitor.RegisterOrUpdateProcess(str(cur_pid), utils.NormalizePath(file_path))
			else:
				self.monitor.RegisterOrUpdateProcess(str(cur_pid), "")

	def ReloadFileSystem(self):
		""" Refreshes the Context Mappings file system viewer, recognizing any changes to configuration settings """
		if settings.active_project:
			self.context_mappings.PopulateContextMappings()
		else:
			QtWidgets.QMessageBox.about(self.main_window, "No Active Project", "Please Open or Create a MetaGen Project with a set Archive Root to Reload the File System")
			self.logger.Log("No Active Project - Please Open or Create a MetaGen Project with a set Archive Root to Reload the File System")

	def CleanInvalidMappings(self):
		""" Goes through the Context Mappings and remove any that don't apply to the current project """
		if settings.active_project:
			self.context_mappings.CleanInvalidMappings()
		else:
			QtWidgets.QMessageBox.about(self.main_window, "No Active Project", "Please Open or Create a MetaGen Project with a set Archive Root to Clean Invalid Mappings")
			self.logger.Log("No Active Project - Please Open or Create a MetaGen Project with a set Archive Root to Clean Invalid Mappings")

	def LoadIndex(self):
		""" Prompts the user to choose an Index file to open, loading it and populating the index viewer with its contents """
		result = QtWidgets.QFileDialog.getOpenFileName(
			parent=self.main_window,
			caption="Choose an Index CSV to Open",
		)
		if result[0]:
			# Confirm this is a valid index file
			if utils.ValidateIndexCSV(result[0]):
				self.index_viewer.Load(result[0])
			else:
				QtWidgets.QMessageBox.about(self.main_window, "Invalid Index File", "The selected Index file is invalid. Please select a different file, or confirm the selected index is not corrupted or malformed")
				self.logger.Log("Invalid Index File - The selected Index file is invalid. Please select a different file, or confirm the selected index is not corrupted or malformed")
	
	def MergeIndexes(self):
		""" Prompts the user to configure the merge process before running it """
		merge_prompt = MergeIndexesPrompt()
		
		if merge_prompt.exec():
			source_path = merge_prompt.GetSourcePath()
			target_path = merge_prompt.GetTargetPath()
			merge_path = merge_prompt.GetMergePath()

			self.logger.Log(f"Beginning Index Merge of '{source_path}' and '{target_path}'...")
			merge_details = utils.MergeCSVs(source_path, target_path, merge_path)
			self.logger.Log(f"Merge Complete!") 

			self.logger.Log("*** Index Merge Report ***")
			self.logger.Log(f"Merged Index: '{merge_path}'")
			self.logger.Log(f"New Files: {merge_details['new_files']}")
			self.logger.Log(f"Files Updated: {merge_details['total_updates']}")

	def ModernizeIndex(self):
		""" Prompts the user for an index file to upgrade its formatting """
		modernize_prompt = ModernizeIndexPrompt()
		
		if modernize_prompt.exec():
			target_path = modernize_prompt.GetTargetPath()

			self.logger.Log(f"Beginning modernizing of '{target_path}'...")
			was_successful, err_str = utils.ModernizeIndexCSV(target_path)

			if was_successful:
				self.logger.Log(f"Modernization Complete!") 
			else:
				self.logger.Log(err_str)
				self.logger.Log(f"Modernization Failed!") 
		
	def ConfigureDB(self):
		""" Prompts the user to configure the database connection before saving and reconnecting with the new settings """
		configure_prompt = ConfigureDBPrompt()
		configure_prompt.SIG_LOG.connect(self.logger.Log)
		
		if configure_prompt.exec():
			database.service = database.DBService[configure_prompt.GetDBService()]
			database.token = configure_prompt.GetDBToken()
			database.url = configure_prompt.GetDBURL()
			self.status_bar.SetURL(database.url)
			
			self.logger.Log(f"Caching the new connection settings in '{settings.db_cache_file}'...")
			was_successful, err_text = database.SaveToCache()
			if was_successful:
				self.logger.Log("Cache updated!")
			else:
				self.logger.Log(f"Failed to write to the cache: {err_text}")
			
			self.logger.Log("Establishing database connection with the selected settings...")
			result = database.InitializeConnection(database.service, database.token, database.url)
			self.status_bar.SetStatus(result[0])
			if result[0]:
				self.logger.Log(f"Successfully established database connection!")
			else:
				self.logger.Log(f"Failed to establish connection with the selected settings: {result[1]}")

	def DownloadTitleDetails(self):
		""" Populate the DatabaseView with the active database connection. If a connection isn't set, show a warning """
		if settings.active_project:
			if database.db:
				if settings.active_project_data['Configuration']['Title Unique ID']:
					was_successful, data = database.db.GetTitleData(settings.active_project_data['Configuration']['Title Unique ID'])
					if was_successful:
						self.db_viewer.PopulateDatabaseView(data)
						self.db_viewer.SIG_USER_UPDATE.emit()
					else:
						self.logger.Log(f"Failed to Download the Title Data: {data["error"]}")
				else:
					QtWidgets.QMessageBox.about(self.main_window, "Title Unique ID Not Set", "Please set a unique Title ID in order to properly match a corresponding Database entry")
					self.logger.Log("Please set a unique Title ID in order to properly match a corresponding Database entry")    
			else:
				QtWidgets.QMessageBox.about(self.main_window, "Database not connected", "Please configure a connection in 'Database->Configure'")
				self.logger.Log("Database not connected - Please configure a connection in 'Database->Configure'")
		else:
			QtWidgets.QMessageBox.about(self.main_window, "No Active Project", "Please Open or Create a MetaGen Project to Download the Database Data")
			self.logger.Log("No Active Project - Please Open or Create a MetaGen Project to Download the Database Data")

	def Show(self):
		""" Show the MetaGen UI """
		self.main_window.show()
		self.app.exec()

	def NewProject(self):
		# Prompt the user to provide a path and name for the project file (Existing or non-existent)
		new_project_path = QtWidgets.QFileDialog.getSaveFileName(
			self.main_window,
			"New Project As",
			filter="Project Files (*.metagen)"
		)

		if new_project_path[0]:
			# Create the blank project file
			shutil.copy(settings.metagen_template_project, new_project_path[0])

			# Make the new project the active one
			self.SetActiveProject(new_project_path[0], True)
		else:
			return False

	def OpenProject(self):
		""" Prompts the user to choose a MetaGen project to open, loading it and setting it as the active project """
		result = QtWidgets.QFileDialog.getOpenFileName(
			parent=self.main_window,
			caption="Choose a Project to Open",
			filter="Project Files (*.metagen)"
		)
		if result[0]:
			self.SetActiveProject(result[0])

			# Mark all tabs as clean
			for index in range(self.main_tab_widget.count()):
				self.main_tab_widget.MarkClean(index)

	def Save(self, show_prompt: bool = False) -> bool:
		""" Saves the current project. If no project has been loaded, then prompt the user to save a new one """
		# Ensure we have an active project to write to
		if not settings.active_project:
			QtWidgets.QMessageBox.about(self.main_window, "No Active Project", "Please Open or Create a MetaGen Project to Save")
			self.logger.Log("No Active Project - Please Open or Create a MetaGen Project to Save")
			return False
		else:
			# Collect all data stored in the U.I
			data_to_save = {
				'Configuration': self.configuration.GetAll(),
				'TitleDetails': self.db_viewer.GetAll(),
				'ContextMappings': self.context_mappings.GetAll()
			}

			# Optionally show a save prompt if we intend to save the active project under
			# a new name
			if show_prompt:
				new_path = QtWidgets.QFileDialog.getSaveFileName(
					self.main_window,
					"New Project As",
					filter="Project Files (*.metagen)"
				)

				if new_path:
					settings.active_project = new_path[0]

			# Write the file out
			with open(settings.active_project, 'w') as s_file:
				json.dump(data_to_save, s_file, indent=4)
			
			# Mark all tabs as clean
			for index in range(self.main_tab_widget.count()):
				self.main_tab_widget.MarkClean(index)
		
			# Reload the written out data so anything accessing it gets the latest changes
			try:
				self.SetActiveProject(settings.active_project, True)
			except Exception as exc:
				self.logger.Log(f"Failed to open Project File after saving: {exc}")
				self.logger.Log("This likely put the editor in a broken state, and it is recommended to relaunch MetaGen!")
				return
			
			return True
	
	def SetActiveProject(self, path: str, load_data: bool = True):
		"""
		Sets the active project to the given path and updates the window with the name. If 'load_data' is provided,
		load the project file's data and populate the editor with it
		"""
		settings.active_project = path
		self.main_window.setWindowTitle(f"MetaGen v{settings.metagen_version} - {os.path.basename(settings.active_project)}")

		if load_data:
			try:
				with open(path, 'r') as p_file:
					settings.active_project_data = json.load(p_file)
			except Exception as exc:
				self.logger.Log(f"Failed to open Project File: {exc}")
				return

			# To ensure backwards compatibility with older versions of MetaGen projects, ensure the project file is structured
			# accordingly, and has all the necessary properties
			with open(settings.metagen_template_project, 'r', encoding='utf-8') as t_file:
				template_data = json.load(t_file)
				for setting in template_data['Configuration']:
					if setting not in settings.active_project_data['Configuration']:
						settings.active_project_data['Configuration'][setting] = template_data['Configuration'][setting]
				
			self.configuration.PopulateConfiguration()
			self.db_viewer.PopulateDatabaseView()
			self.context_mappings.PopulateContextMappings()


class MainTabWidget(QtWidgets.QTabWidget):
	""" The main tab widget which contains tabs for major widgets """
	def MarkDirty(self, index: int = -1):
		""" Marks the active tab as dirty, showing an icon representing the tab has changes made to it's widget """
		if index < 0:
			index = self.currentIndex()

		self.setTabIcon(index, QtGui.QIcon(QtGui.QPixmap("UIContent:ChangesPending.png")))

	def MarkClean(self, index: int = -1):
		""" Marks the active tab as clean, removing any present icons """
		if index < 0:
			index = self.currentIndex()

		self.setTabIcon(index, QtGui.QIcon())

class StatusBar(QtWidgets.QStatusBar):
	""" The status bar showing database connection settings and state """
	DISCONNECTED_COLOR = "#cc1e00"
	CONNECTED_COLOR = "#39cc00"

	def __init__(self, status: bool = False, url: str = "<unset>"):
		super().__init__()

		self.status_label = QtWidgets.QLabel()
		self.addWidget(self.status_label)

		self.url_label = QtWidgets.QLabel()
		self.addWidget(self.url_label)

		# Set the initial values
		self.SetStatus(status)
		self.SetURL(url)

	def SetStatus(self, isConnected: bool):
		message = "Database -  Status: "
		if isConnected:
			self.status_label.setText(message + f"<span style='color: {self.CONNECTED_COLOR};'>Connected</span>")
		else:
			self.status_label.setText(message + f"<span style='color: {self.DISCONNECTED_COLOR};'>Disconnected</span>")

	def SetURL(self, url: str):
		message = "URL: "
		self.url_label.setText(f"{message}{url}")
		

class MetaGenWorker(QtCore.QThread):
	""" 
	A subprocess thread to allow MetaGen's core execution to run without locking the GUI 
	"""
	SIG_LOG = QtCore.Signal(str)
	SIG_FILE_SCAN_STARTED = QtCore.Signal(str, str)
	SIG_FILE_SCAN_ENDED = QtCore.Signal(str, str)

	def __init__(self, operation: MetaGenCoreFunctions):
		super().__init__()
		self.operation = operation

		# Setup the multiprocessing context and shared state
		mp_context = multiprocessing.get_context("spawn")
		worker_count = max(1, multiprocessing.cpu_count() - 2)
		self.worker_state = CreateWorkerState(mp_context, worker_count)

	def run(self):
		""" Execute a new MetaGen core process """
		self.metagen_inst = MetaGen(
			self.SIG_LOG.emit,
			self.SIG_FILE_SCAN_STARTED.emit,
			self.SIG_FILE_SCAN_ENDED.emit,
			worker_state=self.worker_state,
		)

		if self.operation == MetaGenCoreFunctions.GenerateIndex:
			self.metagen_inst.RunIndexGeneration(settings.active_project)

		elif self.operation == MetaGenCoreFunctions.GeneratePreviews:
			self.metagen_inst.RunPreviewGeneration(settings.active_project)
		
