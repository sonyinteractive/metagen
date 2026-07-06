import json
import subprocess
import os
from enum import Enum
from pathlib import Path
import PIL

from Core import settings, utils

# At the time of writing, there is no known image metadata database that can be queried 
# (outside of common EXIF data which isn't always applicable), and so common data like this needs to be 
# manually supported
class ImageMetadata(Enum):
	WIDTH = 0,
	HEIGHT = 1,
	DPI = 2,
	BITDEPTH = 3
	
def GetImageMetadata(path_str: str) -> tuple[dict, list]:
	warnings = []

	# PIL uses a pixel limit to prevent consuming too much memory when loading images. Normally
	# this ensures security against certain cyberware attacks, but since we can (probably) trust
	# the data we're consuming, we can disable this limit
	from PIL import Image, ExifTags
	Image.MAX_IMAGE_PIXELS = None

	try:
		md = {}
		image_file = Image.open(path_str)

		# Process EXIF tags which house any piece of metadata about images we could ask for
		for tag, key in image_file.getexif().items():
			if tag in ExifTags.TAGS:
				md[ExifTags.TAGS[tag]] = key
		
		# Get Dimensions (if not present in EXIF data)
		if "ImageWidth" not in md and "ImageHeight" not in md:
			md[ImageMetadata.WIDTH.name] = f"{image_file.width}"
			md[ImageMetadata.HEIGHT.name] = f"{image_file.height}"

		# Get DPI (if not present in EXIF data)
		if "XResolution" not in md and "YResolution" not in md:
			try:
				md[ImageMetadata.DPI.name] = str(round(image_file.info['dpi'][0]))
			except KeyError:
				# DPI key isn't often present, and so we have an extra catch for this being a problem
				pass

		# Get BitDepth
		modes_to_bd = {"1": 1, "L": 8, "P": 8, "RGB": 24, "RGBA": 32, "CMYK": 32, "YCbCr": 24, "LAB": 24, "HSV": 24, "I": 32, "F": 32, "I;16": 16, "I;16B": 16, "I;16L": 16, "I;16S": 16, "I;16BS": 16, "I;16LS": 16, "I;32": 32, "I;32B": 32, "I;32L": 32, "I;32S": 32, "I;32BS": 32, "I;32LS": 32}
		md[ImageMetadata.BITDEPTH.name] = modes_to_bd[str(image_file.mode)]

		return (md, warnings)
	except PIL.UnidentifiedImageError:
		warnings.append(f"Could not open image due to possibly corruption - Unable to collect metadata for: '{path_str}'")
		return ({}, warnings)
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{path_str}' - \nException: {exc}")
		return ({}, warnings)
	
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