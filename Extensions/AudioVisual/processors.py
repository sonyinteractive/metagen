import os
import json
import platform
import shutil
import subprocess

from Core import settings, utils

def _FindFFProbe() -> str | None:
	""" 
	Locate an ffprobe binary appropriate for the current platform. Prefers a locally bundled copy under
	'Tools/FFMPEG/bin' (matching the README's manual-install instructions), falling back to a system-installed
	ffprobe on PATH (e.g. from 'apt install ffmpeg' on Linux, or 'brew install ffmpeg' on macOS).
	"""
	bundled_name = "ffprobe.exe" if platform.system() == "Windows" else "ffprobe"
	bundled_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Tools", "FFMPEG", "bin", bundled_name)

	if os.path.exists(bundled_path):
		return bundled_path

	return shutil.which("ffprobe")

def GetAudioVisualMetadata(path_str: str) -> tuple[dict, list]:
	warnings = []

	# First check if the pre-requisites processing tools are available
	ffprobe_path = _FindFFProbe()
	if not ffprobe_path:
		warnings.append(f"Prerequisite Tools Unavailable for Extension 'AudioVisual'")
		return ({}, warnings)

	try:
		md = {}

		# Use FFMPEG's "FFProbe" tool to read in general audio visual metadata
		probe_results = InvokeFFProbe(ffprobe_path, path_str)
		probe_results = json.loads(probe_results)
		if 'tags' in probe_results['format']:
			for tag_name, tag_val in probe_results['format']['tags'].items():
				md[tag_name] = tag_val

		return (md, warnings)
		
	except Exception as exc:
		warnings.append(f"Error encountered when collecting metadata for '{path_str}' - \nException: {exc}")
		return ({}, warnings)
	
def InvokeFFProbe(ffprobe_path: str, tar_file: str) -> str:
	# Invoked directly as an argument list (no shell/powershell involved) so this behaves identically on
	# Windows, macOS, and Linux, and so file paths containing spaces or quotes don't need special escaping
	result = subprocess.run(
		[ffprobe_path, tar_file, "-print_format", "json", "-show_format"],
		stdout=subprocess.PIPE, stderr=subprocess.PIPE
	)

	# Normally we'd evaluate the return to see if errors are present in stderr, but FFProbe utilizes stderr to return
	# information. This means we can't glean error info unless we were to scan the output which is unreliable.
	#
	# For now, we'll ignore stderr, but if this causes genuine issues in the future then we can explore further.
	return result.stdout