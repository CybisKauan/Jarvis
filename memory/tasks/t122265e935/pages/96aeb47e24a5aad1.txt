import subprocess
import sys

print("[Electron-tree]: Installing requirements....")
subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)

print("[Electron-tree]: Installing Playwright browsers....")
subprocess.run([sys.executable, "-m", "playwright", "install"], check=True)

print("\n[Electron-tree]: Setup completed successfully! Now running 'python main.py' to start the application.")