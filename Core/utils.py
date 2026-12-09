import os
import csv
from pathlib import Path
import requests
import configparser
import importlib
import json
import pandas
import xxhash
import pkgutil

import Extensions
from Core import settings 

def ValidateProjectPath(project_file: str) -> Path:
	""" Sanitize and validate the authenticity of the provided project file path. Returns the path if validated """
	if not project_file or not isinstance(project_file, str):
		raise ValueError("Project path was not provided")

	raw_path = Path(project_file)

	# Require the caller to be explicit. This avoids ambiguous CWD-relative paths
	if not raw_path.is_absolute():
		raise ValueError("Project path must be absolute")

	resolved_path = raw_path.resolve(strict=True)

	if not resolved_path.is_file():
		raise ValueError("Project path must point to a file")

	if resolved_path.suffix.lower() != ".metagen":
		raise ValueError("Project file must use the .metagen extension")

	if resolved_path.is_symlink():
		raise ValueError("Symlinked project files are not allowed")

	return resolved_path

def GetLongPath(path: str) -> str:
	""" Returns the provided path prepended with "\\\\?\\" to bypass windows path limit """
	# Windows file system operations fail when targeting long file paths. We can circumvent this by
	# prepending the path with a special notation: '\\\\?\\'
	# For more info: https://stackoverflow.com/questions/21194530/what-does-mean-when-prepended-to-a-file-path
	return "\\\\?\\" + path


def NormalizePath(path: str) -> str:
	""" Normalize paths and strip the Windows long-path prefix if present """
	if path.startswith("\\\\?\\"):
		path = path[4:]
	return os.path.normpath(path)


def FormatSize(size):
	""" Converts a size in bytes to a human readable representation """
	for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
		if size < 1024.0:
			return f"{size:3.1f}{unit}"
		size /= 1024.0

	return "SIZE_NOT_SUPPORTED"


def FormatConfigText(config_str: str, fallback_section: str = "default") -> configparser.RawConfigParser:
	"""
	Converts the provided string into a Configuration object and returns it. If the provided str is formatted
	as config text but is missing the header, 'fallback_section' is added to make it valid 
	"""
	config = configparser.RawConfigParser()
	
	try:
		config.read_string(config_str)
	except configparser.MissingSectionHeaderError:
		config.read_string(f"[{fallback_section}]\n{config_str}")
		
	return config


def ConvertConfigToDict(config_parser: configparser.RawConfigParser) -> dict:
	""" 
	Parse the given configuration parser and convert all sections and options into a flat dictionary. Section
	names are removed in this process. Return the dictionary 
	"""
	conv_dict = {}
	for section in config_parser.sections():
		for opt_name, opt_val in config_parser.items(section):
			conv_dict[opt_name.replace(" ", "_")] = opt_val
	
	return conv_dict


def ComputeFileHash(file_path: str):
	""" Compute the hash of a file using the specified algorithm """
	# TODO: Investigate alternative hashing algos like XXHash
	hash_func = xxhash.xxh128()

	with open(file_path, 'rb') as file:
		# Read the file in chunks
		while chunk := file.read(65536):
			hash_func.update(chunk)

	return hash_func.hexdigest()

def DecodeToolOutput(text: bytes) -> str:
	""" 
	Helper function to attempt to decode metadata text that may come in a plethora of 
	languages or special characters.
	"""
	if not text:
		return ""
	
	if text.startswith(b"\xff\xfe") or text.startswith(b"\xfe\xff"):
		return text.decode("utf-16", errors="replace")

	if text.startswith(b"\xef\xbb\xbf"):
		return text.decode("utf-8-sig", errors="replace")

	try:
		return text.decode("utf-8")
	
	except UnicodeDecodeError:
		# If unicode fails, we may be in trouble. Attempt a few legacy windows formats as a last ditch chance
		try:
			return text.decode("mbcs")
		except UnicodeDecodeError:
			return text.decode("latin-1", errors="replace")
		
def ValidateIndexCSV(file_path: str) -> bool:
	""" Validates and returns whether the given file path is a MetaGen index file """
	valid_index = True
	
	# All common metadata columns will be required
	expected_columns = [entry.name for entry in settings.CommonMetadata]

	# Read in the file and fetch the column names
	with open(file_path, 'r', encoding='UTF-8') as tar_file:
		reader = csv.DictReader(tar_file)
		column_names = reader.fieldnames

		if column_names:
			# Check for unexpected columns. We could leave these in, but it suggests the files were modified externally
			# which may open pandora's box. It's safe to enforce a rigid structure
			for column in column_names:
				if column not in expected_columns:
					valid_index = False
					break

			# Check for all required columns
			for expected_column in expected_columns:
				if expected_column not in column_names:
					valid_index = False
					break


	return valid_index


def MergeCSVs(source_path: str, target_path: str, output_path: str) -> dict:
	""" 
	Merges and outputs a combined .csv file from the given 'source_path' and 'target_path'. 'report_output'
	is used to output an additional .csv containing the differences between the source and target.
	Returns a dict containing details of the merge 
	"""
	# Grab all of the column names we use for index CSVs, and set their types to avoid Pandas doing it
	columns = []
	columns.extend([entry.name for entry in settings.CommonMetadata])
	column_types = {}
	for column in columns:
		column_types[column] = object
	
	# Read in the source and target files, and merge their contents with per-row indicators denoting the origin
	#
	# Additionally, since index files may or may not contain the same number of fields due to changes to the way MetaGen
	# outputs them over time, we need to ensure both indexes are in parity *at least* with which columns are present. As such,
	# ensure all columns are present in both source and target dataframes prior to merging
	source_dataframe = pandas.read_csv(source_path, dtype=column_types)
	for column in columns:
		if column not in source_dataframe.columns:
			source_dataframe.insert(0, column, '')
	
	merged_dataframe = pandas.DataFrame()
	for target_chunk_dataframe in pandas.read_csv(target_path, dtype=column_types, chunksize=65536):
		if column not in target_chunk_dataframe.columns:
			target_chunk_dataframe.insert(0, column, '')
		merged_dataframe = pandas.merge(source_dataframe, target_chunk_dataframe, left_on=columns, right_on=columns, how='outer', indicator=True)

	# Sort the merged data to identify any remaining duplicates, or entries where the data was changed but the name remained.
	# The '_merge' key adds a 'left_only' and 'right_only' value to all rows that helps us know whether the row is "new" or
	# "old". By sorting using it, we can ensure the 'right_only' rows are always placed last
	merged_dataframe.sort_values(by=['PATH', 'NAME', '_merge'], inplace=True, ascending=True, key=lambda col: col.str.lower()) 

	# We need to remove duplicate files that have slightly different data, but the same names. To ensure accuracy, use
	# both name and path for validation. Since we sorted previously by '_merge', we can expect the new versions in the
	# Target to be listed last
	cleaned_dataframe = merged_dataframe.drop_duplicates(subset=['NAME', 'PATH'], keep='last')
	cleaned_dataframe.drop('_merge', axis=1, inplace=True)

	# Write the file to disc
	cleaned_dataframe.to_csv(output_path, index=False)
	
	# Collect some details about the merge and write them to a file
	report = {}
	report['total_updates'] = merged_dataframe.duplicated(subset=['NAME', 'PATH']).sum()
	report['new_files'] = (merged_dataframe['_merge'] == 'right_only').sum() - report['total_updates']
	
	return report

def ModernizeIndexCSV(file_path: str) -> tuple[bool, str]:
	""" 
	Upgrades the given index file, ensuring it has all fields required by modern versions of MetaGen. Returns
	whether the upgrade was successful 

	This is the primary backwards compatibility function. Any changes necessary to ensure older index files are still
	usable must be added here.
	"""
	# Grab all of the column names we use for index CSVs
	expected_headers = []
	expected_headers.extend([entry.name for entry in settings.CommonMetadata])

	# Read in the index csv and see if any of the currently supported columns are present
	try:
		index_dataframe = pandas.read_csv(file_path)

		# Only perform the upgrade to headers if any expected ones are missing
		if index_dataframe.columns.tolist() != expected_headers:
			index_dataframe = index_dataframe.reindex(columns=expected_headers, fill_value="")

			
		# Write the file to disc
		index_dataframe.to_csv(file_path, index=False)

		return (True, '')
	
	except Exception as exc:
		err_str = f"Unable to upgrade '{file_path}': '{exc}'"
		print(err_str)
		return (False, err_str)
	

def LoadAvailableExtensions() -> tuple[dict, dict]:
	"""
	Goes through all available extension packages and returns:
	- processors
	- _clashes
	"""
	processors = {}
	_clashes = {}

	# Walk the Extensions root module, and process all discovered child extension modules
	for extension_module in pkgutil.iter_modules(Extensions.__path__):
		# Skip anything that isn't expressly a Python package (IE. A directory containing modules)
		if not extension_module.ispkg:
			continue

		extension_name = extension_module.name
		package_name = f"Extensions.{extension_name}"
		processors_module_name = f"{package_name}.processors"

		# Try to load the Extension module
		try:
			processor_module = importlib.import_module(processors_module_name)
		except Exception as exc:
			print(f"Failed loading extension processors for '{extension_name}': {exc}")
			continue
		
		# Read in the formats.json file to acquire all available formats for this extension
		try:
			ext_formats_file = importlib.resources.files(package_name).joinpath("formats.json")
			with ext_formats_file.open("r", encoding="utf-8") as format_file:
				ext_formats_data = json.load(format_file)
		except FileNotFoundError:
			print(f"Missing 'formats.json' for extension: '{package_name}'")
			continue
		except Exception as exc:
			print(f"Failed reading formats file for '{package_name}': {exc}")
			continue
		
		# Ensure the formats.json file is formatted correctly
		if not isinstance(ext_formats_data, dict):
			print(f"Invalid or problematic formats file in '{package_name}': Expected JSON object")
			continue

		# Go through the supported type groupings and their underlying supported formats and pull the 
		# related runtime data
		for group_name, group_data in ext_formats_data.items():
			if not isinstance(group_name, str) or not isinstance(group_data, dict):
				print(f"Invalid group entry in extension '{package_name}' for group '{group_name}'")
				continue

			asset_type = group_data.get("asset_type", "")
			processor_func_name = group_data.get("processor", "")
			preview_gen_func_name = group_data.get("preview_generator", "")
			supported_formats = group_data.get("formats", [])

			if not isinstance(processor_func_name, str) or not processor_func_name:
				print(f"Invalid processor in extension '{package_name}' for group '{group_name}'")
				continue

			if not isinstance(asset_type, str) or not asset_type:
				print(f"Invalid asset_type in extension '{package_name}' for group '{group_name}'")
				continue

			if not isinstance(supported_formats, list):
				print(f"Invalid formats list in extension '{package_name}' for group '{group_name}'")
				continue
			
			# The processor func is the entry point for metadata processing, and is required. Ensure
			# it maps to a real function
			processor_func = getattr(processor_module, processor_func_name, None)
			if not callable(processor_func):
				print(f"Processor '{processor_func_name}' not found in '{processors_module_name}'")
				continue
			
			# The preview generation func is optional, so try and find it if possible. Otherwise, ignore it
			preview_gen_func = None
			if preview_gen_func_name:
				preview_gen_func = getattr(processor_module, preview_gen_func_name, None)
				if not callable(preview_gen_func):
					preview_gen_func = None

			# For every extension, compile the format->execution lookup dict so if we later process files
			# that match that extension, the underlying processing logic can be easily found
			for file_ext in supported_formats:
				if not isinstance(file_ext, str) or not file_ext:
					continue

				normalized_ext = file_ext.strip().lower()
				if not normalized_ext.startswith("."):
					normalized_ext = f".{normalized_ext}"

				entry = {
					"extension": extension_name,
					"group": group_name,
					"asset_type": asset_type,
					"process_func_name": processor_func_name,
					"process_func": processor_func,
					"preview_gen_func_name": preview_gen_func_name,
					"preview_gen_func": preview_gen_func,
				}

				processors.setdefault(normalized_ext, []).append(entry)

				if len(processors[normalized_ext]) > 1:
					_clashes[normalized_ext] = processors[normalized_ext]

	return (processors, _clashes)
