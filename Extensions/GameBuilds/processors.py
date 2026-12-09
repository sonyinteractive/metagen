import os
import subprocess
import yaml
import re
import traceback
import shutil
from pathlib import Path

from Core import settings, utils

def GetPlayStationPKGMetadata(tar_file: str) -> tuple[dict, str, list]:
	""" 
	Invokes the PS3 / PS4 / PS5 SDK tools to read the target build and returns a full list of all metadata found.
	Returns a tuple of (metadata, file_hash, found_warnings)
	"""
	warnings = []

	tool_dir = Path(__file__).resolve().parent / "Tools"
	ps3_sdk_path = str(tool_dir / "PS3SDK" / "make_package_npdrm.exe")
	ps4_sdk_path = str(tool_dir / "PS4SDK" / "orbis-pub-cmd.exe")
	ps5_sdk_path = str(tool_dir / "PS5SDK" / "prospero-pub-cmd.exe")

	# First check if the pre-requisites processing tools are available (We need all of the SDK tools 
	# since we will be running them all against each build)
	#@TODO: Update this to use magic byte validation instead of lazily check all applicable tools
	if not Path(ps3_sdk_path).is_file():
		ps3_sdk_path = shutil.which("make_package_npdrm.exe")
	if ps3_sdk_path is None:
		warnings.append(f"Prerequisite PS3 SDK Unavailable for Extension 'GameBuilds'")
		return ({}, '', warnings)

	if not Path(ps4_sdk_path).is_file():
		ps4_sdk_path = shutil.which("orbis-pub-cmd.exe")
	if ps4_sdk_path is None:
		warnings.append(f"Prerequisite PS4 SDK Unavailable for Extension 'GameBuilds'")
		return ({}, '', warnings)

	if not Path(ps5_sdk_path).is_file():
		ps5_sdk_path = shutil.which("prospero-pub-cmd.exe")
	if ps5_sdk_path is None:
		warnings.append(f"Prerequisite PS5 SDK Unavailable for Extension 'GameBuilds'")
		return ({}, '', warnings)

	try:
		md = {}

		# The PS SDK doesn't support the unique long path syntax. Strip necessary parts out here
		tar_file = utils.NormalizePath(tar_file)

		# The PlayStation SDK has no way of validating whether a .pkg is for PS4, PS5, etc. As such, we need to try each
		# platform's tools and see if they error out...don't ask, I didn't design the SDK
		result, digest = InspectPS5PKG(tar_file, ps5_sdk_path)
		if not result:
			result, digest = InspectPS4PKG(tar_file, ps4_sdk_path)
		if not result:
			result, digest = InspectPS3PKG(tar_file, ps3_sdk_path)
		if not result:
			warnings.append(f"No known PS SDK is capable of reading '{tar_file}' - Unable to collect metadata")
		else:
			md = result

		return (md, digest, warnings)
	
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{tar_file}' - \nException: {exc}")
		traceback.print_exc()
		return ({}, '', warnings)
		
def GetPlayStationISOMetadata(tar_file: str) -> tuple[dict, str, list]:
	""" 
	Invokes the PS3 SDK tools to read the target build and returns a full list of all metadata found.
	Returns a tuple of (metadata, found_warnings)
	"""
	warnings = []

	ps3_sdk_path = str(Path(__file__).resolve().parent / "Tools" / "PS3SDK" / "ps3cmd.exe")

	# First check if the pre-requisites processing tools are available
	if not Path(ps3_sdk_path).is_file():
		ps3_sdk_path = shutil.which("ps3cmd.exe")
	if ps3_sdk_path is None:
		warnings.append(f"Prerequisite PS3 SDK Unavailable for Extension 'GameBuilds'")
		return ({}, '', warnings)

	try:
		md = {}

		result, digest = InspectPS3ISO(tar_file, ps3_sdk_path)
		
		if not result:
			warnings.append(f"No known PS SDK is capable of reading '{tar_file}' - Unable to collect metadata")
		else:
			md = result

		return (md, digest, warnings)
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{tar_file}' - \nException: {exc}")
		return ({}, '', warnings)
	
def GetXboxXVCMetadata(tar_file: str) -> tuple[dict, str, list]:
	""" 
	Invokes the Xbox SDK tools to read the target build and returns a full list of all metadata found.
	Returns a tuple of (metadata, file_hash, found_warnings)
	"""
	warnings = []

	xb_sdk_path = str(Path(__file__).resolve().parent / "Tools" / "XBOXSDK" / "PackageUtil.exe")

	# First check if the pre-requisites processing tools are available (We need all of the SDK tools 
	# since we will be running them all against each build)
	if not Path(xb_sdk_path).is_file():
		xb_sdk_path = shutil.which("PackageUtil.exe")
	if xb_sdk_path is None:
		warnings.append(f"Prerequisite Xbox SDK Unavailable for Extension 'GameBuilds'")
		return ({}, '', warnings)

	try:
		md = {}

		result, digest = InspectXboxXVC(tar_file, xb_sdk_path)
		if not result:
			warnings.append(f"Xbox SDK is incapable of reading '{tar_file}' - Unable to collect metadata")
		else:
			md = result

		return (md, digest, warnings)
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{tar_file}' - \nException: {exc}")
		return ({}, '', warnings)
	
def GetSwitchNSPMetadata(tar_file: str) -> tuple[dict, str, list]:
	""" 
	Invokes the Switch SDK tools to read the target build and returns a full list of all metadata found.
	Returns a tuple of (metadata, file_hash, found_warnings)
	"""
	warnings = []

	nd_sdk_path = str(Path(__file__).resolve().parent / "Tools" / "SWITCHSDK" / "AuthoringTool" / "AuthoringTool.exe")

	if not Path(nd_sdk_path).is_file():
		nd_sdk_path = shutil.which("AuthoringTool.exe")
	if nd_sdk_path is None:
		warnings.append(f"Prerequisite Switch SDK Unavailable for Extension 'GameBuilds'")
		return ({}, '', warnings)

	try:
		md = {}

		result, digest = InspectSwitchNSP(tar_file, nd_sdk_path)
		if not result:
			warnings.append(f"Switch SDK is incapable of reading '{tar_file}' - Unable to collect metadata")
		else:
			md = result

		return (md, digest, warnings)
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{tar_file}' - \nException: {exc}")
		return ({}, '', warnings)
	
def InspectPS3ISO(tar_file: str, sdk_exe_path: str) -> tuple[dict, str]:
	""" 
	Invokes the PS3 publishing tools to inspect the provided .iso path. Returns a dict of package info, or nothing 
	if the file is not supported by the tools 
	"""
	# The PS SDK doesn't support long paths. Strip necessary parts out here
	tar_file = utils.NormalizePath(tar_file)

	result = subprocess.run(
		[sdk_exe_path, "verify", tar_file],
		stdout=subprocess.PIPE,
		stderr=subprocess.PIPE
	)

	output = utils.DecodeToolOutput(result.stdout)
	if "Format of the image file is unknown or unsupported" in output:
		return {}, ""
	else:
		# The PS3 ISO command-line tool doesn't have a command for outputting build info in an easily
		# digestable way (.json, etc). It's actually just a big list with lots of excess text which
		# we need to manually parse.
		build_info = {}
		for line in output.splitlines():
			if "MasterDataID=" in line:
				build_info["MasterDataID"] = line.split("MasterDataID=")[1]
			elif "DiscType=" in line:
				build_info["DiscType"] = line.split("DiscType=")[1]
			elif "DiscDate=" in line:
				build_info["DiscDate"] = line.split("DiscDate=")[1]
			elif "ProducerName=" in line:
				build_info["ProducerName"] = line.split("ProducerName=")[1].rstrip()
			elif "CopyrightHolder=" in line:
				build_info["CopyrightHolder"] = line.split("CopyrightHolder=")[1]
			elif "CreatorVersion=" in line:
				build_info["CreatorVersion"] = line.split("CreatorVersion=")[1]
			elif "TimeStamp =" in line:
				build_info["TimeStamp"] = line.split("TimeStamp = ")[1][:-1]
			elif "TITLE_ID =" in line:
				build_info["TITLE_ID"] = line.split("TITLE_ID = ")[1][:-1]
			elif "PARENTAL_LEVEL =" in line:
				build_info["PARENTAL_LEVEL"] = line.split("PARENTAL_LEVEL = ")[1][:-1]
			elif "RESOLUTION =" in line:
				build_info["RESOLUTION"] = line.split("RESOLUTION = ")[1][:-1]
			elif "Expected SHA-1:" in line:
				build_info["EXPECTED_SHA1"] = line.split("Expected SHA-1: ")[1][:-1]
			elif "Actual SHA-1  :" in line:
				build_info["ACTUAL_SHA1"] = line.split("Actual SHA-1  : ")[1][:-1]

		# Nab and store the build digest as the hash
		digest = ''
		if 'ACTUAL_SHA1' in build_info:
			digest = build_info['ACTUAL_SHA1']
			
		return build_info, digest
	

def InspectPS3PKG(tar_file: str, sdk_exe_path: str) -> dict:
	""" 
	Invokes the PS3 publishing tools to inspect the provided .pkg path. Returns a dict of package info, or nothing 
	if the file is not supported by the tools 
	"""
	# The PS SDK doesn't support long paths. Strip necessary parts out here
	tar_file = utils.NormalizePath(tar_file)
	result = subprocess.run(
		[sdk_exe_path, '-v', tar_file], 
		stdout=subprocess.PIPE, 
		stderr=subprocess.PIPE
	)

	output = utils.DecodeToolOutput(result.stdout)
	output_error = utils.DecodeToolOutput(result.stderr)
	if result.returncode:
		raise Exception(output_error)
	elif "Format of the image file is unknown or unsupported" in output:
		return {}, ""
	else:
		# The PS3 .pkg format had a unique output format unlike the later generations. It looked like this:
			
		# PackageFlag      = RenameDirectory (during install for consistency)
		# PackageVersion   = 01.00
		# # TITLE_ID       : BCUS98111
		# # CATEGORY       : GD

		# Since this is a custom format, we need to specially parse it for all details
		ps3_pkg_regex = "(.*) [:=] (.*)"
	
		build_info = {}
		for match in re.findall(ps3_pkg_regex, output):
			# Rows are parsed in half. The first half can start with either `# ` or nothing. Enforce parity
			conv_match = list(match)
	
			if(conv_match[0].startswith("# ")):
				conv_match[0] = conv_match[0].replace("# ", "", 1)
	
			# Remove extraneous whitespace
			conv_match[0] = conv_match[0].strip()
			conv_match[1] = conv_match[1].strip()

			# If the first half is empty, toss the row
			if(conv_match[0]):
				build_info[conv_match[0]] = conv_match[1]

		digest = ''
		if 'PackageDigest' in build_info:
			digest = build_info['PackageDigest']

		return build_info, digest


def InspectPS4PKG(tar_file: str, sdk_exe_path: str) -> tuple[dict, str]:
	""" 
	Invokes the PS4 publishing tools to inspect the provided .pkg path. Returns a dict of package info, or nothing 
	if the file is not supported by the tools 

	Returns a tuple of (metadata_dict, digest)
	"""
	# The PS SDK doesn't support long paths. Strip necessary parts out here
	tar_file = utils.NormalizePath(tar_file)
	command = f"{sdk_exe_path} img_info '{tar_file}'"
	result = subprocess.run(
		[sdk_exe_path, 'img_info', tar_file], 
		stdout=subprocess.PIPE, 
		stderr=subprocess.PIPE
	)

	output = utils.DecodeToolOutput(result.stdout)
	output_error = utils.DecodeToolOutput(result.stderr)
	if result.stderr:
		raise Exception(output_error)
	elif "Format of the image file is unknown or unsupported" in output:
		return {}, ""
	else:
		conv_md = utils.ConvertConfigToDict(utils.FormatConfigText(output))

		# Nab and store the build digest as the hash
		digest = ''
		if 'package_digest' in conv_md:
			if conv_md['package_digest'].endswith("..."):
				# Hashes can sometimes be truncated because...idk, the SDK dev team had a bad day? 
				# Anyways, we need to run a different command to retrieve the full digest if this 
				# digest ends with elipses
				result = subprocess.run(
					[sdk_exe_path, "file_digest", "--oformat", "long", tar_file], 
					stdout=subprocess.PIPE, 
					stderr=subprocess.PIPE
				)
				sub_output = utils.DecodeToolOutput(result.stdout)
				sub_output_error = utils.DecodeToolOutput(result.stderr)
				if result.stderr:
					raise Exception(sub_output_error)
				else:
					digest_dict = utils.ConvertConfigToDict(utils.FormatConfigText(sub_output))
					conv_md['package_digest'] = digest_dict['package_digest']
					digest = conv_md['package_digest']
			else:
				digest = conv_md['package_digest']
		
		return conv_md, digest

def InspectPS5PKG(tar_file: str, sdk_exe_path: str) -> tuple[dict, str]:
	""" 
	Invokes the PS5 publishing tools to inspect the provided .pkg path. Returns a dict of package info, or nothing 
	if the file is not supported by the tools 
	"""
	# The PS SDK doesn't support long paths. Strip necessary parts out here
	tar_file = utils.NormalizePath(tar_file)
	result = subprocess.run(
		[sdk_exe_path, 'img_info', tar_file], 
		stdout=subprocess.PIPE, 
		stderr=subprocess.PIPE
	)

	output = utils.DecodeToolOutput(result.stdout)
	output_error = utils.DecodeToolOutput(result.stderr)
	if result.stderr:
		raise Exception(output_error)
	elif "Format of the image file is unknown or unsupported" in output:
		return {}, ""
	else:
		pkg_info_str = output
		
		# PS5 builds contain content configuration metadata for multiple regions, but utilize options of the same name 
		# to do so. This causes a problem when ConfigParser tries to build the dict. As such, we need to manually conjoin 
		# these duplicate entries
		content_config_regex = r"Content Config Label: (.*)\nContent ID: (.*)"
		complete_regex = r"(Content Config Label: .*\nContent ID: .*)"
		configs = re.findall(content_config_regex, pkg_info_str)
		merged_config = ""
		if configs:
			for config in configs:
				# Safely strip the carriage return so it doesn't break concatenation
				region = config[0].splitlines()[0]
				id = config[1].splitlines()[0]
				merged_config += f"{region}: {id} "
			
			# Recapture the regex, but expand the capture groups to fetch the entire lines
			config_lines = "\n".join(re.findall(complete_regex, pkg_info_str))
			pkg_info_str = pkg_info_str.replace(config_lines, f"Content ID: {merged_config}")

		conv_md = utils.ConvertConfigToDict(utils.FormatConfigText(pkg_info_str))
		digest = ''
		if 'package_digest' in conv_md:
			digest = conv_md['package_digest']

		return conv_md, digest

	
def InspectXboxXVC(tar_file: str, sdk_exe_path) -> tuple[dict, str]:
	""" 
	Invokes the Xbox packaging utils to inspect the provided .xvc path. Returns a dict of package info, or nothing 
	if the file is not supported by the tools 
	"""
	# The Xbox SDK doesn't support long paths. Strip necessary parts out here
	tar_file = utils.NormalizePath(tar_file)
	result = subprocess.run(
		[sdk_exe_path, 'info', tar_file], 
		stdout=subprocess.PIPE, 
		stderr=subprocess.PIPE
	)

	output = utils.DecodeToolOutput(result.stdout)
	output_error = utils.DecodeToolOutput(result.stderr)
	if result.stderr:
		raise Exception(output_error)
	elif "Format of the image file is unknown or unsupported" in output:
		return {}, ""
	else:
		# The XVC format has metadata structured like the following:
		# ProductID:           394d4e39-3656-3046-c051-585044587400
		# Content ID:          516b249d-9ff7-434b-aae3-534bab6190d9
		# 
		# This isn't handled in any known standard libraries, but it's simple enough to convert to a dict ourselves
		md_lines = output.splitlines()
		md_lines[:] = [x for x in md_lines if x]  # Remove excess empty indices
		conv_md = {}
		for line in md_lines:
			key, val = re.split(r": *", line)
			conv_md[key] = val

		# Nab and store the build digest as the hash
		digest = ''
		if 'BuildID' in conv_md:
			digest = conv_md['BuildID']

		return conv_md, digest
	
def InspectSwitchNSP(tar_file: str, sdk_exe_path: str) -> tuple[dict, str]:
	""" 
	Invokes the Switch packaging utils to inspect the provided .nsp path. Returns a dict of package info, or nothing 
	if the file is not supported by the tools 
	"""
	# The Switch SDK doesn't support long paths. Strip necessary parts out here
	tar_file = utils.NormalizePath(tar_file)
	result = subprocess.run([sdk_exe_path, 'getproperty', tar_file], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

	output = utils.DecodeToolOutput(result.stdout)
	output_error = utils.DecodeToolOutput(result.stderr)
	if result.stderr:
		raise Exception(output_error)
	elif "Format of the image file is unknown or unsupported" in output:
		return ""
	else:
		# The NSP format, when read in with the SDK tools using default flags, uses the YAML format
		# for the metadata structure which looks like this:
		#ContentMetaProperties:
		#    Property:
		#        ApplicationId: 0x0100e2e01c32e000
		#    Property:
		#        ApplicationId: 0x0100e2e01c32e000
		#        Type: Patch
		#        ReleaseVersion: 1
		# 
		yaml_md = yaml.safe_load(output)

		# The top level key is superfluous, so we can drop it for cleanliness
		md = yaml_md['ContentMetaProperties']

		# Nab and store the build digest as the hash
		digest = ''
		for property in md.values():
			if 'Digest' in property:
				digest = property['Digest']
				break
				
		return md, digest
