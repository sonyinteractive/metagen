import os
import csv, json, copy
import time, datetime
from pathlib import Path
import multiprocessing
from multiprocessing import Manager, Lock
from itertools import repeat

from Core import settings, utils
from Core.worker_state import CreateWorkerState
from Core.file_processor import *


class MetaGen():
	def __init__(
			self, 
			log_callback: callable = print, 
			file_scan_start_callback: callable = None,
			file_scan_end_callback: callable = None,
			worker_state: dict | None = None):
		
		# Callbacks for listeners
		self.log_callback = log_callback
		self.file_scan_start_callback = file_scan_start_callback
		self.file_scan_end_callback = file_scan_end_callback
		self.worker_state = worker_state

		# Analytics
		self.recorded_file_count = 0
		self.parsed_file_count = 0
		self.parsed_dir_count = 0

		# Multi-processing
		self.manager = Manager()
		self.lock = self.manager.Lock()
		self.files_to_process = []
		self.file_context_mappings = {}  # Dict of {'file_abs_path': 'context_mappings'}
		self.data = self.manager.list()
		self.warnings = self.manager.list()
		self.cpu_counter = os.cpu_count() - 2
		self.file_processor_workers = {} # Dict of {'pid': 'null'}

		# Peformance Analysis
		self.enable_performance_analysis = True
		self.hash_gen_time = 0  # In seconds

	def RunIndexGeneration(self, project_file: str, enable_performance_analysis: bool = False):
		""" Executes the index generation process. This is the core feature loop of MetaGen, accessible by either the GUI or CLI"""
		if enable_performance_analysis:
			self.enable_performance_analysis = enable_performance_analysis
			self.log_callback("Performance Analysis Enabled - Report will contain additional details")

		# Ensure the project configuration is correct and doesn't have invalid or outdated values
		if(not self.ValidateProjectConfiguration()):
			self.log_callback("Project Validation Failed - Index Generation Cancelled!")
			return
		
		# Prepare dependencies and ensure dependencies are available
		self.PrepareWorkingState(project_file)
		
		# Parse the archive root (or the filtered directory) and compile a list of files to be processed
		start_time = time.time()
		self.log_callback("Collecting files to process...")
		if settings.active_project_data["Configuration"]["Index Filter"]:
			self.ParseTree(
				full_path=utils.GetLongPath(settings.GetConfigurationPath("Index Filter"))
			)
		else:
			self.ParseTree(
				full_path=utils.GetLongPath(settings.GetArchiveRoot()),
			)
		self.log_callback("Total files to be processed: " + str(self.recorded_file_count))

		if settings.active_project_data['Configuration']['Enable Preview Mode']:
			self.log_callback("Preview Mode Active - Skipping Index Generation")
		else:
			# Process the files and generate the preview assets
			self.log_callback("Beginning metadata collection process...")
			self.ProcessMetadata()
			self.log_callback("Processing Complete!")

			# Export the directory index to disk
			index_output = settings.GetConfigurationPath("Index Output")
			output_path = Path(index_output)
			if not index_output or not output_path.parent.is_dir() or output_path.is_dir():
				index_output = settings.default_index_name
				self.log_callback(f"'Index Output' is unset or invalid. Falling back to {index_output}")

			self.log_callback("Exporting results to: '" + index_output + "'...")
			if not self.Export(index_output):
				self.log_callback("Export Failed!")
				return
			self.ExportLog("MetaGen_Warnings.txt")
			self.log_callback("Export Complete!")
			
		end_time = time.time()

		# Print a report to stdout
		self.log_callback("*** MetaGen Report ***",)
		self.log_callback("---------------------")
		self.log_callback("Total files recorded: " + str(self.recorded_file_count))
		self.log_callback("Total files processed: " + str(self.parsed_file_count))
		self.log_callback("Total directories walked: " +  str(self.parsed_dir_count))
		self.log_callback("Total time: " + str(datetime.timedelta(seconds=(end_time - start_time))))
		if(self.enable_performance_analysis):
			self.log_callback("Total hash generation time: " + str(datetime.timedelta(seconds=self.hash_gen_time)))
		self.log_callback("---------------------")
		self.log_callback("Total warnings: " + str(len(self.warnings)))
		if not settings.active_project_data['Configuration']['Enable Preview Mode']:
			self.log_callback(f"Warning log can be found in: {os.path.abspath('MetaGen_Warnings.txt')}")
		self.log_callback("---------------------")

	def RunPreviewGeneration(self, project_file: str):
		""" 
		Generate preview assets for targeted files. This runs the same multi-processing logic as the index generation flow.
		Note: This can result in a significant amount of data creation, and must be ran with caution
		"""
		# Ensure the project configuration is correct and doesn't have invalid or outdated values
		if(not self.ValidateProjectConfiguration()):
			self.log_callback("Project Validation Failed - Preview Generation Cancelled!")
			return

		# Additionally, preview generation needs an explicit path for output or we run the risk of
		# overloading disk space by accident which would be a bad user experience
		preview_output_directory = settings.GetConfigurationPath("Preview Output Directory")
		if not os.path.isdir(preview_output_directory):
			self.log_callback("Invalid Configuration - 'Preview Output Directory' is either not set or doesn't exist")
			return

		# Prepare dependencies and ensure dependencies are available
		self.PrepareWorkingState(project_file)

		# Parse the archive root (or the filtered directory) and compile a list of files to be processed
		start_time = time.time()
		self.log_callback("Collecting files to process...")
		if settings.active_project_data["Configuration"]["Preview Filter"]:
			self.ParseTree(
				full_path=utils.GetLongPath(settings.GetConfigurationPath("Preview Filter"))
			)
		else:
			self.ParseTree(
				full_path=utils.GetLongPath(settings.GetArchiveRoot()),
			)
		self.log_callback("Total files to be processed: " + str(self.recorded_file_count))
		
		# Process the files and generate their preview files
		self.log_callback("Beginning preview generation process...")
		self.ProcessPreviews()
		end_time = time.time()
		self.log_callback("Processing Complete!")

		# Export the directory index to disk
		self.log_callback("Exporting results to: '" + "MetaGen_PreviewGeneration_Report.txt")
		self.ExportLog("MetaGen_PreviewGeneration_Report.txt")
		self.ExportLog("MetaGen_Warnings.txt")
		self.log_callback("Export Complete!")

		# Print a report to stdout
		self.log_callback("*** MetaGen Report ***",)
		self.log_callback("---------------------")
		self.log_callback("Total files recorded: " + str(self.recorded_file_count))
		self.log_callback("Total files processed: " + str(self.parsed_file_count))
		self.log_callback("Total directories walked: " +  str(self.parsed_dir_count))
		self.log_callback("Total time: " + str(datetime.timedelta(seconds=(end_time - start_time))))
		self.log_callback("---------------------")
		self.log_callback("Total warnings: " + str(len(self.warnings)))
		self.log_callback(f"Warning log can be found in: {os.path.abspath('MetaGen_Warnings.txt')}")
		self.log_callback("---------------------")

	def ValidateProjectConfiguration(self) -> bool:
		""" Ensure the project configuration values are valid, paths exist, etc """
		was_successful = True

		# Check the Title ID
		if not settings.active_project_data["Configuration"]["Title Unique ID"]:
			self.log_callback("Invalid Configuration - 'Title ID' not set")
			was_successful = False

		root = settings.GetArchiveRoot()
		if not root or not os.path.exists(root):
			self.log_callback("Invalid Configuration - 'Archive Root' is either not set or doesn't exist")
			was_successful = False

		# Index filter is optional, so only complain if it is set AND invalid
		index_filter = settings.GetConfigurationPath("Index Filter")
		if(index_filter):
			if not os.path.exists(index_filter):
				self.log_callback("Invalid Configuration - 'Index Filter' is set but doesn't exist")
				was_successful = False

			elif not Path(index_filter).is_relative_to(settings.GetArchiveRoot()):
				self.log_callback("Invalid Configuration - 'Index Filter' is not within the Archive Root")
				was_successful = False

		# Preview filter is optional, so only complain if it is set AND invalid
		preview_filter = settings.GetConfigurationPath("Preview Filter")
		if(preview_filter):
			if not os.path.exists(preview_filter):
				self.log_callback("Invalid Configuration - 'Preview Filter' is set but doesn't exist")
				was_successful = False

			elif not Path(preview_filter).is_relative_to(settings.GetArchiveRoot()):
				self.log_callback("Invalid Configuration - 'Preview Filter' is not within the Archive Root")
				was_successful = False

		return was_successful

	def PrepareWorkingState(self, project_file: str):
		""" Prepares the working state, validating that the provided project file is legal and loading all available extensions """
		# Validate the project file path to ensure it isn't malformed or malicious
		try:
			validated_project_path = utils.ValidateProjectPath(project_file)
		except Exception as exc:
			self.log_callback(f"Invalid project file path: {exc}")
			return

		# Load the project file
		self.log_callback(f"Loading Project '{validated_project_path}'...")
		try:
			with open(validated_project_path, 'r') as p_file:
				settings.active_project = str(validated_project_path)
				settings.active_project_data = json.load(p_file)
		except Exception as exc:
			self.log_callback(f"Failed to Load Project File: {exc}")
			return
		self.log_callback("Project Loaded!\n")

		# Pre-process available extensions only to verify whether they contain problems
		self.log_callback("Loading Extensions...")
		_, _processor_clashes = utils.LoadAvailableExtensions()
		if _processor_clashes:
			self.log_callback("Warning: Found file formats that are targeted by multiple extensions. This may cause irregularities with metadata collection")
			for file_ext, clashing_extensions in _processor_clashes.items():
				clash_str = f"File Extension: '{file_ext}'"
				for extension in clashing_extensions:
					clash_str += f"\nExtension: {extension['extension']} - {extension['function']}"
				self.log_callback(clash_str)

		self.log_callback("Extensions Loaded!")

	def ParseTree(self, full_path: str = "", inherited_mappings: str = ""):
		""" Walks the complete directory tree for the provided path and populates 'self.files_to_process' """
		path = Path(full_path)
		for item_path in path.iterdir():
			for retry_attempt in range(10):
				try:
					if item_path.is_file():
						if item_path.suffix not in settings.file_type_exclusions:
							# Process any applicable context mappings
							local_mappings = ""
							rel_path = settings.GetPathRelativeToArchiveRoot(str(item_path))
							if rel_path in settings.active_project_data['ContextMappings']:
								local_mappings = settings.active_project_data['ContextMappings'][rel_path].replace(" ", "")
							else:
								abs_path_no_prefix = utils.NormalizePath(str(item_path))
								if abs_path_no_prefix in settings.active_project_data['ContextMappings']:
									# Back-compat for older projects that stored absolute paths
									local_mappings = settings.active_project_data['ContextMappings'][abs_path_no_prefix].replace(" ", "")

							if local_mappings:
								applicable_mappings = f"{inherited_mappings},{local_mappings}" if inherited_mappings else local_mappings
							else:
								applicable_mappings = inherited_mappings

							# Process and record file
							self.files_to_process.append(item_path)
							self.file_context_mappings[str(item_path)] = applicable_mappings
							self.recorded_file_count += 1

						self.parsed_file_count += 1
						break

					else:
						# Process any applicable context mappings
						local_mappings = ""
						rel_path = settings.GetPathRelativeToArchiveRoot(str(item_path))
						if rel_path in settings.active_project_data['ContextMappings']:
							local_mappings = settings.active_project_data['ContextMappings'][rel_path].replace(" ", "")
						else:
							abs_path_no_prefix = utils.NormalizePath(str(item_path))
							if abs_path_no_prefix in settings.active_project_data['ContextMappings']:
								# Back-compat for older projects that stored absolute paths
								local_mappings = settings.active_project_data['ContextMappings'][abs_path_no_prefix].replace(" ", "")

						if local_mappings:
							applicable_mappings = f"{inherited_mappings},{local_mappings}" if inherited_mappings else local_mappings
						else:
							applicable_mappings = inherited_mappings

						# Recurse into this folder and process its contents
						self.ParseTree(str(item_path), applicable_mappings)
						self.parsed_dir_count += 1
						break

				except WindowsError as exc:
					print(f"Encountered Windows Error - Retrying...\n'{exc}'")
					continue

	def ProcessMetadata(self):
		""" Starts the metadata collection process for each of the target files """

		# Fetch the start method for worker processes on this OS (Currently limited to Windows only).
		# This gives the context object the full multiprocessing API, so we can target it directly instead
		# of targeting the library
		mp_context = multiprocessing.get_context("spawn")

		# Ensure there is a shared state that all workers can write to
		worker_state = self.worker_state
		if worker_state is None:
			worker_count = max(1, multiprocessing.cpu_count() - 2)
			worker_state = CreateWorkerState(mp_context, worker_count)
			self.worker_state = worker_state

		# Create the pool of workers that we can allow the context to delegate tasks to
		pool = mp_context.Pool(
			processes=worker_state["count"],
			initializer=_InitializeFileProcessorWorker,
			initargs=(worker_state,),
		)

		# Create a copy of the project data so we can modify it for the benefit of worker execution
		modified_project_data = copy.deepcopy(settings.active_project_data)

		# Ensure path values are all absolute to avoid workers having to convert them
		modified_project_data["Configuration"]["Archive Root"] = settings.GetArchiveRoot()
		modified_project_data["Configuration"]["Index Filter"] = settings.GetConfigurationPath("Index Filter")
		modified_project_data["Configuration"]["Index Output"] = settings.GetConfigurationPath("Index Output")

		try:
			# Attempt to register the workers created by the pool before we start core processing. Since worker 
			# processes are asynchronously created, we can't guarentee they'll have added themselves to 
			# the shared state by this point. If so, they will fail to be registered
			self._RegisterWorkers(worker_state)

			# Start metadata collection for each file
			async_results = pool.starmap(
				_CollectMetadataWithWorkerState, 
				zip(
					self.files_to_process, 
					repeat(modified_project_data), 
					repeat(self.file_context_mappings), 
				), 
				1
			)

			# Centrally collect metadata and any warnings surfaced during collection
			with self.lock:
				for metadata, warnings in async_results:
					self.warnings += warnings
					self.data.append(metadata)

			pool.close()
			pool.join()

		except Exception:
			# Parent aborts: kill workers quickly and avoid BrokenPipe noise.
			pool.terminate()
			pool.join()
			raise

		finally:
			self._DeregisterWorkers(worker_state)

	def ProcessPreviews(self):
		""" Starts the asset preview generation process for each of the target files """

		# Fetch the start method for worker processes on this OS (Currently limited to Windows only).
		# This gives the context object the full multiprocessing API, so we can target it directly instead
		# of targeting the library
		mp_context = multiprocessing.get_context("spawn")

		# Ensure there is a shared state that all workers can write to
		worker_state = self.worker_state
		if worker_state is None:
			worker_count = max(1, multiprocessing.cpu_count() - 2)
			worker_state = CreateWorkerState(mp_context, worker_count)
			self.worker_state = worker_state

		# Create the pool of workers that we can allow the context to delegate tasks to
		pool = mp_context.Pool(
			processes=worker_state["count"],
			initializer=_InitializeFileProcessorWorker,
			initargs=(worker_state,),
		)

		# Create a copy of the project data so we can modify it for the benefit of worker execution
		modified_project_data = copy.deepcopy(settings.active_project_data)
		
		# Ensure path values are all absolute to avoid workers having to convert them
		modified_project_data["Configuration"]["Archive Root"] = settings.GetArchiveRoot()
		modified_project_data["Configuration"]["Preview Filter"] = settings.GetConfigurationPath("Preview Filter")
		modified_project_data["Configuration"]["Preview Output Directory"] = settings.GetConfigurationPath("Preview Output Directory")

		try:
			# Attempt to register the workers created by the pool before we start core processing. Since worker 
			# processes are asynchronously created, we can't guarentee they'll have added themselves to 
			# the shared state by this point. If so, they will fail to be registered
			self._RegisterWorkers(worker_state)

			# Start metadata collection for each file
			async_results = pool.starmap(
				_GeneratePreviewsWithWorkerState, 
				zip(
					self.files_to_process, 
					repeat(modified_project_data),		
				), 
				1
			)

			# Centrally collect preview paths and any warnings surfaced during collection
			with self.lock:
				for preview_path, warnings in async_results:
					self.warnings += warnings
					self.data.append(preview_path)

			pool.close()
			pool.join()

		except Exception:
			# Parent aborts: kill workers quickly and avoid BrokenPipe noise.
			pool.terminate()
			pool.join()
			raise

		finally:
			self._DeregisterWorkers(worker_state)

	def _RegisterWorkers(self, worker_state, timeout: float = 4.0):
		""" Go through all currently available worker process pids and execute the file_scan_start_callback for each one """
		if not self.file_scan_start_callback:
			return

		registered = set()
		deadline = time.time() + timeout

		# Continue to try and register workers up until the timeout is hit
		while time.time() < deadline and len(registered) < worker_state["count"]:
			for pid in worker_state["pids"]:
				if pid and pid not in registered:
					registered.add(pid)
					self.file_scan_start_callback(str(pid), "")
			if len(registered) < worker_state["count"]:
				time.sleep(0.05)

		# For every successfully registered workers, execute the scan start callback
		for pid in worker_state["pids"]:
			if pid and pid not in registered:
				registered.add(pid)
				self.file_scan_start_callback(str(pid), "")

	def _DeregisterWorkers(self, worker_state):
		""" Execute the 'file_scan_end_callback for all available worker pids in the shared state """
		if not self.file_scan_end_callback:
			return
		
		for pid in worker_state["pids"]:
			if pid:
				self.file_scan_end_callback(str(pid), "finished")
	
	def Export(self, out_file: str) -> bool:
		""" Export collected index data to 'out_file' in .csv format. Return whether the operation was successful """
		try:
			with open(out_file, 'w', encoding='UTF-8', newline='') as csv_file:
				columns = []
				columns.extend([entry.name for entry in settings.CommonMetadata])
				writer = csv.DictWriter(csv_file, fieldnames=columns)
				writer.writeheader()

				for item in self.data:
					writer.writerow(item)
			return True
		except PermissionError:
			self.log_callback(f"Unable to write to '{out_file}' due to Permission Denied error - Is the file open elsewhere?")
			return False

	def ExportLog(self, out_file: str):
		""" Export any log files pertinent to the user """
		with open(out_file, 'w', encoding='UTF-8') as f:
			for line in self.warnings:
				f.write(f"{line}\n")


##################################
# MULTI-PROCESSING WORKER TASKS
#
# All logic here relates to the execution of worker processes. These execute in the worker's memory space as they
# all import this module when they're initialized, and as such should not be called in the parent process
##################################

# Globals accesible by each worker when they import this module into their own memory space
_worker_state = None
_worker_slot = None

def _InitializeFileProcessorWorker(worker_state):
	""" Executed when a multiprocess worker is created. Stores shared state and assigns the worker a slot """
	global _worker_state, _worker_slot

	# Workers are spawned as fresh processes, and passing the file processors is ill-advised given the callable are
	# not safe to share. Instead,  reload extension processors in each worker's memory space to (Technically
	# adds computation cost, but only once per worker initialization)
	settings.file_processors, _ = utils.LoadAvailableExtensions()

	# Store the shared worker state for future reference before registering this worker's unique state information
	_worker_state = worker_state
	with worker_state["lock"]:
		_worker_slot = _worker_state["slot_ids"].value
		_worker_state["slot_ids"].value += 1
		_worker_state["pids"][_worker_slot] = os.getpid()
		_worker_state["busy"][_worker_slot] = 0
		_worker_state["versions"][_worker_slot] = 0

def _CollectMetadataWithWorkerState(file_path: str, project_data: dict, file_context_mappings: dict):
	""" Executes the metadata collection process on the given file """
	if _worker_state is not None and _worker_slot is not None:
		# Register that this worker has now been assigned a task
		_worker_state["busy"][_worker_slot] = 1

		# Store the path in the shared char buffer. Use the slot to calculate what range in the buffer is assigned
		# to this worker
		path_max = _worker_state["path_max"]
		start = _worker_slot * path_max
		path_text = str(file_path)[:path_max]

		# Update the shared state with what file we're working on. As we do, ensure the version tracker is updated
		# so other processes don't try and read while we're writing
		_worker_state["versions"][_worker_slot] += 1
		for char_index in range(path_max):
			_worker_state["current_files"][start + char_index] = "\0"
			
		for char_index in range(0, len(path_text)):
			_worker_state["current_files"][start + char_index] = path_text[char_index]
		_worker_state["versions"][_worker_slot] += 1

	try:
		return CollectMetadata(file_path, project_data, file_context_mappings)
	
	finally:
		if _worker_state is not None and _worker_slot is not None:
			# Mark this worker as idle now that we're finished
			_worker_state["busy"][_worker_slot] = 0
			
			# Clear shared state and tick the version counter
			path_max = _worker_state["path_max"]
			start = _worker_slot * path_max
			_worker_state["versions"][_worker_slot] += 1
			for char_index in range(path_max):
				_worker_state["current_files"][start + char_index] = "\0"
			_worker_state["versions"][_worker_slot] += 1				

def _GeneratePreviewsWithWorkerState(file_path: str, project_data: dict):
	""" Executes the preview generation process on the given file """
	if _worker_state is not None and _worker_slot is not None:
		# Register that this worker has now been assigned a task
		_worker_state["busy"][_worker_slot] = 1

		# Store the path in the shared char buffer. Use the slot to calculate what range in the buffer is assigned
		# to this worker
		path_max = _worker_state["path_max"]
		start = _worker_slot * path_max
		path_text = str(file_path)[:path_max]

		# Update the shared state with what file we're working on. As we do, ensure the version tracker is updated
		# so other processes don't try and read while we're writing
		_worker_state["versions"][_worker_slot] += 1
		for char_index in range(path_max):
			_worker_state["current_files"][start + char_index] = "\0"
			
		for char_index in range(0, len(path_text)):
			_worker_state["current_files"][start + char_index] = path_text[char_index]
		_worker_state["versions"][_worker_slot] += 1

	try:
		return GenerateAssetPreview(file_path, project_data)
	
	finally:
		if _worker_state is not None and _worker_slot is not None:
			# Mark this worker as idle now that we're finished
			_worker_state["busy"][_worker_slot] = 0
			
			# Clear shared state and tick the version counter
			path_max = _worker_state["path_max"]
			start = _worker_slot * path_max
			_worker_state["versions"][_worker_slot] += 1
			for char_index in range(path_max):
				_worker_state["current_files"][start + char_index] = "\0"
			_worker_state["versions"][_worker_slot] += 1				