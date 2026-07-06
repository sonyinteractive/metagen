import os
import json
import subprocess

from Core import settings, utils

def GetAudioVisualMetadata(path_str: str) -> tuple[dict, list]:
	warnings = []

	# First check if the pre-requisites processing tools are available
	if not os.path.exists(f"{os.path.dirname(os.path.abspath(__file__))}/Tools/FFMPEG/bin/ffprobe.exe"):
		warnings.append(f"Prerequisite Tools Unavailable for Extension 'AudioVisual'")
		return ({}, warnings)

	try:
		md = {}

		# Use FFMPEG's "FFProbe" tool to read in general audio visual metadata
		probe_results = InvokeFFProbe(path_str)
		probe_results = json.loads(probe_results)
		if 'tags' in probe_results['format']:
			for tag_name, tag_val in probe_results['format']['tags'].items():
				md[tag_name] = tag_val

		return (md, warnings)
		
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{path_str}' - \nException: {exc}")
		return ({}, warnings)
	
def InvokeFFProbe(tar_file: str) -> str:
	command = f"{os.path.dirname(os.path.abspath(__file__))}/Tools/FFMPEG/bin/ffprobe.exe '{tar_file}' -print_format json -show_format"
	result = subprocess.run(['powershell.exe', '-Command', command], stdout=subprocess.PIPE, stderr=subprocess.PIPE)

	# Normally we'd evaluate the return to see if errors are present in stderr, but FFProbe utilizes stderr to return
	# information. This means we can't glean error info unless we were to scan the output which is unreliable.
	#
	# For now, we'll ignore stderr, but if this causes genuine issues in the future then we can explore further.
	return result.stdout
	"""
	print("\n", result.stdout, "\n")
	if result.stderr:
		print("Error invoking FFProbe: ", result.stderr, flush=True)
		return b""
	else:
		return result.stdout
	"""