import json
import subprocess
import os
import shutil
from enum import Enum
from pathlib import Path
import exiftool

from Core import settings, utils


def GetDocumentMetadata(path_str: str) -> tuple[dict, str, list]:
	warnings = []

	tool_path = str(
		Path(__file__).resolve().parent
		/ "Tools"
		/ "ExifTool"
		/ "exiftool(-k).exe"
	)

	# First check if the pre-requisites processing tools are available
	if not Path(tool_path).is_file():

		# Not found locally. Check PATH (This may lead to an older version reference) 
		tool_path = (
			shutil.which("exiftool")
			or shutil.which("exiftool(-k).exe")
		)

		if tool_path is None:
			warnings.append(
				"Prerequisite Tools Unavailable for Extension 'Document': "
				"ExifTool was not found in Tools/ExifTool or PATH."
			)
			return ({}, '', warnings)

	try:
		md = {}
		# If exiftool is not on your PATH, specify it: ExifToolHelper(executable="/path/to/exiftool")
		with exiftool.ExifToolHelper(executable=tool_path, encoding="utf-8") as exif_tool:

			# Take the first file results only, since the return is a list
			md = exif_tool.get_metadata(path_str)[0]

			# Exif encodes a number of redundant pieces of data such as file path, file name, etc. In some cases
			# it adds it multiple times. Since these elements are already tracked natively by MetaGen's core,
			# remove it from the returned data
			redundant_keys = [
				"SourceFile", 
				"File:FileSize",
				"File:FileName",
				"File:Directory",
				"File:FileTypeExtension",
				"File:FileType"
			]
			for key in redundant_keys:
				if key in md:
					md.pop(key)


			#@TODO: Investigate adding validation as taking document metadata wholesale without review is likely a bad idea

		return (md, '', warnings)
	
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{path_str}' - \nException: {exc}")
		return ({}, '', warnings)
	