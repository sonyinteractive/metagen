import json
import subprocess
import os
import shutil
from enum import Enum
from pathlib import Path
import PIL
import exiftool

from Core import settings, utils

def GetImageMetadata(path_str: str) -> tuple[dict, str, list]:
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
				"Prerequisite Tools Unavailable for Extension 'Image': "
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
	
	
def GenerateImagePreview(path_str: str, output_dir: str) -> tuple[bool, list]:
	""" 
	Generates a small-scale image preview of the provided image asset and outputs it to the given output dir with
	a matching name 
	"""
	# PIL uses a pixel limit to prevent consuming too much memory when loading images. Normally
	# this ensures security against certain cyberware attacks, but since we can (probably) trust
	# the data we're consuming, we can disable this limit
	from PIL import Image, ExifTags
	Image.MAX_IMAGE_PIXELS = None
	
	warnings = []
	try:
		img_file = Image.open(path_str)
	except Exception as exc:
		warnings.append(f"Failed to open image to generate preview: {exc}")
	
	# Clone the file so we don't overwrite it (which is the default behaviour)
	img_copy = img_file.copy()

	# Generate a preview 'thumbnail' version
	img_copy.thumbnail((64, 64))
	output_path = Path(output_dir)
	output_path.parent.mkdir(parents=True, exist_ok=True) # Ensure the full parent directory structure exists
	img_copy.save(output_path)
	return (True, warnings)