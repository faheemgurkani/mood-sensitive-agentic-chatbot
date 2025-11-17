#!/usr/bin/env python3
"""
Mood-Sensitive Chatbot - Startup Script
Runs backend and frontend servers
"""

import os
import sys
import time
import signal
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.absolute()
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

backend_process = None
frontend_process = None


def cleanup():
    """Clean up processes on exit"""
    global backend_process, frontend_process
    
    print("\nShutting down servers...")
    
    if frontend_process:
        try:
            frontend_process.terminate()
            frontend_process.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                frontend_process.kill()
            except ProcessLookupError:
                pass
    
    if backend_process:
        try:
            backend_process.terminate()
            backend_process.wait(timeout=5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                backend_process.kill()
            except ProcessLookupError:
                pass
    
    print("✓ Servers stopped")


def signal_handler(signum, frame):
    """Handle shutdown signals"""
    cleanup()
    sys.exit(0)


def main():
    """Main entry point"""
    global backend_process, frontend_process
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("Mood-Sensitive Chatbot")
    print("======================")
    print("")
    
    # Start backend
    print("Starting backend...")
    venv_python = BACKEND_DIR / "venv" / "bin" / "python"
    if sys.platform == "win32":
        venv_python = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
    
    backend_process = subprocess.Popen(
        [str(venv_python), "-m", "uvicorn", "main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"],
        cwd=BACKEND_DIR
    )
    
    # Start frontend
    print("Starting frontend...")
    frontend_process = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=FRONTEND_DIR
    )
    
    print("")
    print("=" * 42)
    print("Servers started!")
    print("=" * 42)
    print("")
    print("Access points:")
    print("  Frontend:  http://localhost:3000")
    print("  Backend:   http://localhost:8000")
    print("  API Docs:  http://localhost:8000/docs")
    print("")
    print("Press Ctrl+C to stop")
    print("")
    
    # Wait for processes
    try:
        while True:
            if backend_process.poll() is not None:
                print("\n✗ Backend process died")
                cleanup()
                sys.exit(1)
            
            if frontend_process.poll() is not None:
                print("\n✗ Frontend process died")
                cleanup()
                sys.exit(1)
            
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()


if __name__ == "__main__":
    main()
