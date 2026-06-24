import subprocess
import os
import re
from typing import Dict, Any

def execute_command(command: str, cwd: str = None) -> Dict[str, Any]:
    """Runs a shell command and returns output, exit code, and error analysis if needed."""
    if not cwd:
        cwd = os.getcwd()
    
    try:
        # Run command with a timeout of 5 minutes (300 seconds)
        result = subprocess.run(
            command,
            shell=True,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=300
        )
        
        stdout = result.stdout
        stderr = result.stderr
        exit_code = result.returncode
        
        response = {
            "exit_code": exit_code,
            "stdout": stdout,
            "stderr": stderr,
            "success": exit_code == 0,
            "error_analysis": ""
        }
        
        if exit_code != 0:
            response["error_analysis"] = analyze_errors(command, stdout, stderr)
            
        return response
    except subprocess.TimeoutExpired as e:
        return {
            "exit_code": -1,
            "stdout": e.stdout or "",
            "stderr": e.stderr or "Command execution timed out after 300 seconds.",
            "success": False,
            "error_analysis": "Timeout expired."
        }
    except Exception as e:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
            "success": False,
            "error_analysis": f"Execution failed: {str(e)}"
        }

def analyze_errors(command: str, stdout: str, stderr: str) -> str:
    """Parses output and attempts to identify compiler/runtime/dependency errors."""
    combined = (stdout + "\n" + stderr).lower()
    
    # Check for Java/Maven/Gradle errors
    if "mvn" in command or "gradle" in command:
        if "compilation failure" in combined or "compile" in combined or "[error]" in combined:
            compilation_errors = []
            for line in (stdout + "\n" + stderr).splitlines():
                if "[error]" in line.lower() or "compilation error" in line.lower() or "error:" in line.lower():
                    compilation_errors.append(line)
            if compilation_errors:
                return "Compilation Failure:\n" + "\n".join(compilation_errors[:5])
            return "Compilation failure detected in project build."
            
        if "dependency" in combined or "could not resolve dependencies" in combined:
            return "Dependency resolution failed. Check internet connection or project repository config."
            
        if "test" in combined and ("failure" in combined or "failed" in combined):
            return "Unit tests failed during build execution."
            
    # Check for Python errors
    if "python" in command or "pip" in command:
        if "traceback" in combined:
            lines = (stdout + "\n" + stderr).splitlines()
            traceback_lines = []
            capture = False
            for line in lines:
                if "traceback" in line.lower():
                    capture = True
                if capture:
                    traceback_lines.append(line)
            if traceback_lines:
                return "Python Exception Traceback:\n" + "\n".join(traceback_lines[-8:])
            return "Python runtime exception occurred."
            
        if "modulenotfounderror" in combined or "no module named" in combined:
            match = re.search(r"no module named ['\"]?([^'\"\s]+)['\"]?", combined)
            module = match.group(1) if match else "unknown"
            return f"Missing dependency: Python module '{module}' is not installed."
            
    # Check for generic shell errors
    if "command not found" in combined:
        return "Command not found. Please verify the tool is installed and added to PATH."
        
    if "permission denied" in combined:
        return "Permission denied. Try running with appropriate permissions."
        
    return "Command exited with non-zero code. Output indicates general failure."
