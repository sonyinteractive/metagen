""" Creates a shared worker state necessary for MetaGen's multiprocessing to function """
def CreateWorkerState(mp_context, worker_count, path_max=1024):
	if worker_count < 1:
		worker_count = 1
	return {
		# Track the process of ID of each worker
		"pids": mp_context.Array("i", worker_count), 

		# Track whether a given worker has an assigned task 
		"busy": mp_context.Array("b", worker_count),

		# This is a fixed-size char buffer that all workers write to in order to store the file they're working on
		"current_files": mp_context.Array("u", worker_count * path_max),
		
		# The max amount of path data that can be assigned to a given worker (IE. No file path longer than this limit)
		"path_max": path_max,

		# A simple integer notation for lock-free consistent reads between the worker processes and other processes. It's used like:
		#   - Odd Number: Worker is actively writing to state
		#   - Even Number: Data is available to be read
		"versions": mp_context.Array("i", worker_count),

		# A shared integer that functions as a ticketing system; Workers grab it for their slot ID, then increment it for the next registration
		"slot_ids": mp_context.Value("i", 0), 

		# The active lock for the shared state to prevent race conditions
		"lock": mp_context.Lock(),

		# The number of worker processes
		"count": worker_count,
	}
