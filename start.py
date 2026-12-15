import os
import subprocess
import sys

agent_proc = subprocess.Popen([sys.executable, "agent.py"])
port = os.getenv("PORT", "8000")
web_proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", port]
)
web_proc.wait()
agent_proc.terminate()
