# Shared settings of the thermal window (task manager, communication).
def init():
    global BUFFER_SIZE
    global COMM_PORT
    global HEADER
    global IP
    global KILL_THREADS
    global PROCESSES
    global SERVER
    global TASKMGR
    global THREADS
    IP = [
     "127.0.0.1"]
    HEADER = "_!iCoolingData!_"
    BUFFER_SIZE = 2048
    COMM_PORT = 10000
    THREADS = []
    PROCESSES = []
    KILL_THREADS = False
    TASKMGR = None
    SERVER = None


init()
