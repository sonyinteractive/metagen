
import argparse
import multiprocessing
from pathlib import Path

from Core.core import MetaGen
from Core import utils
from ui import MetaGenUI


if __name__ == "__main__":
	multiprocessing.freeze_support()
	parser = argparse.ArgumentParser(prog = "MetaGen", description = "Archive indexing tool for use in Game Preservation")
	parser.add_argument("-c", "--use_cli", action="store_true", help="Whether to use the GUI or CLI")
	parser.add_argument("-p", "--project_file", help="The MetaGen project file to use")
	parser.add_argument("-a", "--enable_performance_analysis", action="store_true", help="Whether to enable additional performance logging")
	args, _ = parser.parse_known_args()

	if args.use_cli:
		if args.project_file:
			metagen = MetaGen()
			metagen.RunIndexGeneration(args.project_file, bool(args.enable_performance_analysis))
		else:
			print("Warning: When running MetaGen through the CLI, you need to provide the '-p' flag")
	else:
		ui = MetaGenUI()
		ui.Show()
