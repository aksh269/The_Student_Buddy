# UniAsist — API README

This file explains how to set up, run, and manage the FastAPI-based API for the UniAsist project.

Prerequisites
- Python 3.8+ (use python or python3 depending on your system)
- Git (if cloning)

Quick summary
- Project root containing the `app/` package: `UniAsist/`
- Recommended development port (to avoid conflicts): `8001`
- API entrypoint (ASGI app): `app.main:app`

1) Open a terminal in the project folder

From the workspace root run (example):

cd /teamspace/studios/this_studio/UniAsist

2) (Optional but recommended) Create and activate a virtual environment

Linux / macOS

```sh
python3 -m venv venv
source venv/bin/activate
```

Windows (cmd.exe)

```cmd
python -m venv venv
venv\Scripts\activate
```

Windows (PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

3) Install dependencies

If the project has a requirements file:

```sh
pip install -r requirements.txt
```

If no requirements file is available (minimum dev install):

```sh
pip install "fastapi" "uvicorn[standard]"
```

4) Start the API (development — autoreload)

Use the command that matches your platform. This runs the app on port 8001 to avoid port 8000 conflicts.

Linux / macOS (bind to localhost)

```sh
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Linux / macOS (accessible from other hosts; dev)

```sh
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Windows (cmd / PowerShell)

```cmd
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Notes:
- `--reload` enables code autoreload (development only). Remove for production.
- Use `--host 127.0.0.1` to restrict access to the local machine only.

5) Start the API in background (Linux/macOS)

Run detached so the server keeps running after the shell is closed:

```sh
nohup python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001 &
```

Or run with systemd / process manager or use a terminal multiplexer (tmux/screen).

6) Production example (Gunicorn + Uvicorn workers)

```sh
pip install gunicorn
gunicorn -k uvicorn.workers.UvicornWorker app.main:app -w 4 -b 0.0.0.0:8001
```

7) Verify the API is running

Open in a browser or use curl:

- OpenAPI interactive docs:  http://127.0.0.1:8001/docs
- Health endpoint used by tests:  http://127.0.0.1:8001/health

Using curl:

```sh
curl http://127.0.0.1:8001/health
```

8) If the port is already occupied

Check which process is using the port:

Linux / macOS:

```sh
ss -ltnp | grep :8001
# or
lsof -iTCP:8001 -sTCP:LISTEN
```

Windows (cmd.exe / PowerShell):

```cmd
netstat -ano | findstr :8001
```

Kill the process (Linux/macOS):

```sh
# replace <PID> with the process id found above
kill <PID> || kill -9 <PID>
```

9) Restarting the API server (example sequence run from project folder)

```sh
# find and kill process (Linux/macOS)
ss -ltnp | grep :8001
kill <PID>
# start again (dev)
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

10) Running tests (from UniAsist project folder)

The tests expect the `app` package to be importable, so run pytest from the project root:

```sh
cd /teamspace/studios/this_studio/UniAsist
python3 -m pytest
```

11) Troubleshooting

- ModuleNotFoundError: No module named 'app'
  - Make sure you are running commands from the `UniAsist` project folder (so `app/` is on the import path), or set PYTHONPATH to include the project root:

```sh
PYTHONPATH=/teamspace/studios/this_studio/UniAsist python3 -m pytest
```

- Uvicorn not installed: `pip install "uvicorn[standard]"`
- Browser cannot load `http://0.0.0.0:8001/` — use `127.0.0.1` instead in a browser. `0.0.0.0` means "bind on all interfaces" but is not a routable address in a browser.

12) Useful commands summary

```sh
# start (dev)
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload

# start (background, external access)
nohup python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8001 &

# check listener
ss -ltnp | grep :8001

# kill process
kill <PID>

# run tests
python3 -m pytest
```

If you'd like this README placed at a different path or want me to commit it to a git branch and open a PR, say so.