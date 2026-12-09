import os
import sys
from pathlib import Path
from enum import Enum

from Core import utils

# General Settings
root = sys.path[0]
if hasattr(sys, '_MEIPASS'):
	root = sys._MEIPASS

# MetaGen Project Information
metagen_version = "1.2"
active_project = ''
active_project_data = {}

metagen_project_ext = ".metagen"
metagen_template_project = f"{root}/Data/template.metagen"
metagen_context_mappings_db = f"{root}/Data/ContextMappings.json"

default_index_name = "index.csv"

def GetArchiveRoot() -> str:
	""" 
	Returns an absolute version of the archive root reformatted to be OS agnostic. If the archive root was
	set as a relative path, attempt to resolve it. If it fails, return the original relative path """
	cur_archive_root = active_project_data['Configuration']['Archive Root']

	if(Path.is_absolute(Path(cur_archive_root))):
		return utils.NormalizePath(cur_archive_root)
	else:
		# If the archive root is set to a relative value, we need to convert it to an absolute path so long path
		# formatting such as \\?\ on Windows works. This is based on the location of the active project file
		project_path = Path(active_project)

		try:
			abs_archive_root = (project_path.parent / cur_archive_root).resolve()
		except Exception as exc:
			return cur_archive_root
		
		return str(abs_archive_root)

def GetConfigurationPath(configuration_setting: str) -> str:
	""" 
	Returns the requested configuration path value. If it is relative, first convert it to an absolute path based on the project file location
	"""
	if configuration_setting in active_project_data['Configuration']:
		rel_path = active_project_data['Configuration'][configuration_setting]

		# Return nothing if a value isn't set
		if not rel_path:
			return ""
		
		try:
			abs_path = (Path(active_project).parent / rel_path).resolve()
		except Exception as exc:
			return ""

		return str(abs_path)

	return ""

def GetPathRelativeToArchiveRoot(abs_file_path: str):
	""" 
	Converts the given absolute path to one relative to the archive root. If the provided path is not within
	the archive root, return the absolute path 
	"""
	abs_path = utils.NormalizePath(abs_file_path)
	root = GetArchiveRoot()
	try:
		rel_path = os.path.relpath(abs_path, root)
	except ValueError:
		return abs_path
	return "" if rel_path == "." else rel_path


# Columns unique to the 'index.csv' representing data the parser is required to collect about each file it analyzes
class CommonMetadata(Enum):
	METAGEN_VERSION = 0,
	HASH = 1,
	Title_Unique_ID = 2,
	NAME = 3,
	PATH = 4,
	EXTENSION = 5,
	FILE_SIZE = 6,
	LAST_MODIFIED = 7,
	CONTEXT = 8,
	ASSET_TYPE = 9,
	ASSET_METADATA = 10

# File types that will *not* be parsed and included in the index.
# Note: This list is case insensitive as the parser converts it all to lowercase
file_type_exclusions = {
	".CoreText": "",
	".coretext": "",
	".dep": "",
	".core": "",
	".coredebug": "",
	".corestream": ""
}

# Cache location for the last configured database connection
db_cache_file = f"{root}/Data/db_connection.json"

# Database schema file to help MetaGen understand what fields to query
db_schema_file = f"{root}/Data/DatabaseSchema.json"

# A collection of file processors that uniquely handle file types of all kind. This is compiled during execution
# from all available Extensions.
# 
# It is structured as a dict of file extensions and their respective processor entries:
# {".ext": [{"extension": str, "group": str, "asset_type": str, "function": str, "callable": callable}]}
file_processors = {}
