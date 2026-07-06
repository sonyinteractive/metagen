import os
import sys
from enum import Enum

from Core import utils

# General Settings
root = sys.path[0]
if hasattr(sys, '_MEIPASS'):
	root = sys._MEIPASS

# MetaGen Project Information
metagen_version = "1.0"
active_project = ''
active_project_data = {}

metagen_project_ext = ".metagen"
metagen_template_project = f"{root}/Data/template.metagen"
metagen_context_mappings_db = f"{root}/Data/ContextMappings.json"

def GetArchiveRoot() -> str:
	""" Returns the archive root reformatted to be OS agnostic """
	return utils.NormalizePath(active_project_data['Configuration']['Archive Root'])

def GetRelativePath(abs_file_path: str):
	""" Converts the given absolute path to one relative to the archive root. The provided path must be within the archive root """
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
