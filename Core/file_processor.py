import os
import csv, json
import time, datetime
import uuid
from pathlib import Path
from multiprocessing import Pool, Manager, Lock
from itertools import repeat

from Core import settings, utils
from Core.settings import CommonMetadata

def CollectMetadata(path_obj: Path, project_data: dict, file_context_mappings: dict) -> tuple[dict, list]:
	""" 
	Create and return a dict of metadata for the provided file. Depending on the file type, unique metadata will be apparent in the 
	returned dict.
	"""
	metadata = {}
	warnings = []
	
	full_path = str(path_obj)

	# Record which tool version scanned this file so we can know what features were available when the scan was done
	metadata.update({CommonMetadata.METAGEN_VERSION.name: settings.metagen_version})

	# Add the Title ID to start with
	metadata.update({CommonMetadata.Title_Unique_ID.name: project_data["Configuration"]['Title Unique ID']})
	
	metadata[CommonMetadata.NAME.name] = path_obj.name
	# Store the directory portion of the file's path, relative to the Archive Root (empty string for root-level items).
	# Computed with os.path (rather than settings.GetRelativePath) since this runs inside a spawned worker process
	# that doesn't inherit the main process's settings.active_project_data - project_data is passed in explicitly instead.
	archive_root = utils.NormalizePath(project_data["Configuration"]["Archive Root"])
	rel_path = os.path.relpath(utils.NormalizePath(full_path), archive_root)
	metadata[CommonMetadata.PATH.name] = os.path.dirname(rel_path) if rel_path != "." else ''
	metadata[CommonMetadata.EXTENSION.name] = path_obj.suffix

	path_basic_data = path_obj.stat()
	metadata[CommonMetadata.FILE_SIZE.name] = utils.FormatSize(path_basic_data.st_size)  # Size in gbs
	metadata[settings.CommonMetadata.LAST_MODIFIED.name] = str(datetime.datetime.fromtimestamp(path_basic_data.st_mtime))
	if full_path in file_context_mappings:
		metadata[CommonMetadata.CONTEXT.name] = file_context_mappings[full_path]
	metadata[CommonMetadata.HASH.name] = ""

	# Evaluate against available extensions. If multiple processors are found for this file type, execute each one
	# and coalesce their results by merging each subsequent dict in
	ext = metadata[CommonMetadata.EXTENSION.name].lower()
	if ext in settings.file_processors:
		asset_metadata = {}

		for applicable_processor in settings.file_processors[ext]:
			metadata[CommonMetadata.ASSET_TYPE.name] = applicable_processor["asset_type"]
			processor_label = f"{applicable_processor.get('extension', 'unknown')}.{applicable_processor.get('function', 'unknown')}"

			try:
				processor_func = applicable_processor.get("process_func")
				if not callable(processor_func):
					raise TypeError(f"Invalid processor callable for '{processor_label}'")

				processor_result = processor_func(full_path)
				if not isinstance(processor_result, tuple):
					raise TypeError("Invalid processor return - Expected a tuple")

				# Extension processor return formats:
				# 1) (metadata, warnings) - Standard return value. Means MetaGen will handle hash generation
				# 2) (metadata, hash, warnings) - Used when extensions want to generate their own hashes
				if len(processor_result) == 2:
					processor_md, processor_warnings = processor_result
					asset_metadata.update(processor_md)
					if isinstance(processor_warnings, list):
						warnings.extend(processor_warnings)
					elif processor_warnings:
						warnings.append(str(processor_warnings))

				elif len(processor_result) == 3:
					processor_md, asset_hash, processor_warnings = processor_result
					asset_metadata.update(processor_md)
					if isinstance(processor_warnings, list):
						warnings.extend(processor_warnings)
					elif processor_warnings:
						warnings.append(str(processor_warnings))

					# Extension is using a custom hash. Set it direct since it doesn't cost anything to update later
					metadata[CommonMetadata.HASH.name] = asset_hash
				else:
					raise ValueError(f"Unexpected return result from processor - Too many fields returned: {len(processor_result)}")

			except Exception as exc:
				warnings.append(
					f"Failed running extension processor '{processor_label}' for '{full_path}': {exc}"
				)
				metadata[CommonMetadata.ASSET_METADATA.name] = {}

		# Now that all processors have been executed (if multiple were found), store the collected unique metadata
		metadata[CommonMetadata.ASSET_METADATA.name] = asset_metadata
		
	# Generate the hash if one wasn't already made
	if not metadata.get(CommonMetadata.HASH.name):
		metadata[CommonMetadata.HASH.name] = utils.ComputeFileHash(full_path)

	return (metadata, warnings)

def GenerateAssetPreview(path_obj: Path, project_data: dict) -> tuple[str, list]:
	""" Generate a preview asset for the given file and return [preview_path, warnings] """
	warnings = []

	full_path = str(path_obj)

	# Evaluate against available extensions. If multiple processors are found for this file type, execute only the
	# first's implementation.
	ext = path_obj.suffix	
	if ext in settings.file_processors:

		# Calculate a final destination path for output so the original folder structures are preserved
		conv_full_path = Path(utils.NormalizePath(full_path))
		rootless_path = conv_full_path.relative_to(Path(utils.NormalizePath(project_data["Configuration"]["Archive Root"])))
		final_output_dir = str(Path(utils.GetLongPath(project_data["Configuration"]["Preview Output Directory"]) / rootless_path))
		
		# TEMP: If the file exists already, don't recreate it
		# This needs to be hooked into a configurable "Overwrite" setting
		if os.path.exists(final_output_dir):
			return ('', warnings)
		
		applicable_processor = settings.file_processors[ext][0]
		processor_label = f"{applicable_processor.get('extension', 'unknown')}.{applicable_processor.get('preview_gen_func', 'unknown')}"
		try:
			preview_gen_func = applicable_processor.get("preview_gen_func")
			if not callable(preview_gen_func):
				raise TypeError(f"Invalid preview generator callable for '{processor_label}'")

			processor_result = preview_gen_func(full_path, final_output_dir)
			if not isinstance(processor_result, tuple):
				raise TypeError("Invalid processor return - Expected a tuple")

			# Extension processor preview generation return format: (was_successful, warnings)
			if len(processor_result) == 2:
				processor_was_successful, processor_warnings = processor_result
				if isinstance(processor_warnings, list):
					warnings.extend(processor_warnings)
				elif processor_warnings:
					warnings.append(str(processor_warnings))
			else:
				raise ValueError(f"Unexpected return result from processor - Too many fields returned: {len(processor_result)}")

		except Exception as exc:
			warnings.append(
				f"Failed running extension processor '{processor_label}' for '{full_path}': {exc}"
			)
		
	return (full_path, warnings)
