import sys
import subprocess
import time
import inspect
from functools import wraps

# If importing this directory, need this preamble
"""
import sys
from pathlib import Path
commonDir = "C:\\Users\\Dan\\Documents\\Computing\\common"
if commonDir not in sys.path:
    sys.path.insert(0, str(Path(commonDir).resolve()))
import my
"""




def init():
    
    # Reconfigure stdout to handle replace unprintable character with something like '?'
    # instead of crashing
    sys.stdout.reconfigure(errors='replace')




def getArg(n, default):
    if len(sys.argv) <= n:
        return default
    
    if default == True or default == False:
        return boolCast(sys.argv[n])
    
    return type(default) (sys.argv[n])


    
def regression(prog):
    
    result = subprocess.run(f"python {prog}.py >con{prog}.txt",
                            shell=True, capture_output=True, text=True)
        
    if result.returncode != 0:
        print("FAILED", prog, flush=True)
        print(result.stderr, flush=True)
        return 1

    result = subprocess.run(f"fc con{prog}.txt golden{prog}.txt",
                            shell=True, capture_output=True, text=True)
        
    if result.returncode == 0:
        print("OK", prog, flush=True)
        return 0
    else:
        print("MISCOMPARE", prog, flush=True)
        return 1




def timeit(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()  # High-resolution clock
        result = func(*args, **kwargs)
        end_time = time.perf_counter()
        
        execution_time = end_time - start_time
        print(f"%6.2f seconds %s '%s'" %
              (execution_time, " "*len(inspect.stack()), func.__name__), 
              file=sys.stderr, flush=True)
        return result
    return wrapper    



import functools

def log_method_call(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        #return func(*args, **kwargs)  # turn it off
        
        # Determine the name to display (handles classmethods, staticmethods, and standard methods)
        method_name = func.__qualname__
        
        # Format positional arguments (skipping 'self' or 'cls' for cleaner output)
        # args[0] is typically 'self' (instance) or 'cls' (class)
        self_arg    = args[0] if args else None
        method_args = args[1:] 
        
        # Build argument string representations
        args_repr = [repr(a) for a in method_args]
        kwargs_repr = [f"{k}={v!r}" for k, v in kwargs.items()]
        formatted_params = ", ".join(args_repr + kwargs_repr)
        
        print()
        print(f"[LOG] Calling: {method_name}({formatted_params})")
        if self_arg:
            print("Before", self_arg.table)
        
        # Execute the original method
        result = func(*args, **kwargs)
        
        print()
        if self_arg:
            print("After", self_arg.table)
        print(f"[LOG] Returning: {method_name}({formatted_params})")
        print()
        return result
    
    return wrapper



def log_call(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        #return func(*args, **kwargs)  # turn it off
        
        # Determine the name to display (handles classmethods, staticmethods, and standard methods)
        method_name = func.__qualname__
        
        # Format positional arguments (skipping 'self' or 'cls' for cleaner output)
        # args[0] is typically 'self' (instance) or 'cls' (class)
        self_arg    = None #args[0] if args else None
        method_args = args[0:] 
        
        # Build argument string representations
        args_repr = [repr(a) for a in method_args]
        kwargs_repr = [f"{k}={v!r}" for k, v in kwargs.items()]
        formatted_params = ", ".join(args_repr + kwargs_repr)
        
        
        # Execute the original method
        result = func(*args, **kwargs)
        
        print()
        print(f"[LOG] Calling: {method_name}({formatted_params}) = {result}")
        if self_arg:
            print("Before", self_arg.table)
            
        return result
    
    return wrapper

