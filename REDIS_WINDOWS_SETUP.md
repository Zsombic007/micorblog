# Redis + RQ Background Jobs on Windows (Flask Mega-Tutorial, Chapter 22)

Goal: keep developing and running the Flask app **natively on Windows**, while using Redis and an RQ worker for background jobs.

## How the pieces fit

| Component | Where it runs | Why |
|---|---|---|
| Flask app (`flask run`) | Windows | Your normal dev setup. It only *enqueues* jobs. |
| Redis server | WSL2 (Debian) | Redis has no official Windows build. |
| RQ worker (`rq worker`) | WSL2 (Debian) | RQ workers use `fork()`, which Windows doesn't have. |

WSL is used only as a small Linux box for Redis and the worker. You never have to run the Flask app there.

```
Windows                                  WSL2 (Debian)
+--------------------+  localhost:6379   +----------------------+
| flask run          | ----------------> | redis-server         |
| (enqueues jobs)    |                   |                      |
+--------------------+                   | rq worker            |
         |                               | (executes jobs)      |
         v                               +----------------------+
   C:\dev\Microblog  <-- /mnt/c/dev/Microblog (same files) --+
```

---

## Part 1: Check your existing WSL2 Debian

You already have Debian in WSL, so there is nothing to install. Just verify it.

1. In PowerShell, list your distros:
   ```powershell
   wsl -l -v
   ```
   The `VERSION` column for Debian should say `2`. If it says `1`, run `wsl --set-version Debian 2`.
2. Open Debian with `wsl -d Debian` (or just `wsl` if Debian is your default distro).
3. Check whether `sudo` exists:
   ```bash
   sudo -V
   ```
   A minimal Debian may not have it. If you get "command not found", run `su -`, then `apt install sudo`, then `usermod -aG sudo <your-username>`, and reopen the terminal. Alternatively, run the commands below as root without `sudo`.
4. Check the Python version, since the Linux venv will use it:
   ```bash
   python3 --version
   ```

## Part 2: Install and start Redis (inside WSL)

Open the Debian terminal (run `wsl -d Debian` in PowerShell).

```bash
sudo apt update
sudo apt install -y redis-server
```

Start it and test it:

```bash
sudo service redis-server start
redis-cli ping        # should print: PONG
```

> **Note:** WSL doesn't use systemd by default on older installs, so Redis won't always start automatically.
> After a reboot or `wsl --shutdown`, run `sudo service redis-server start` again.
> If that command fails, start Redis manually with `redis-server --daemonize yes`.

### Check that Windows can reach it

In a normal Windows terminal, with your project venv active (after Part 3):

```powershell
python -c "import redis; print(redis.Redis().ping())"
```

It should print `True`. WSL2 forwards `localhost` to the Linux side by default, so no port config is needed.

If it fails:
- Check Redis is running: `sudo service redis-server status` in WSL.
- Check it's listening: `redis-cli -h 127.0.0.1 ping`.
- Run `wsl --shutdown`, reopen Debian, and start Redis again.

## Part 3: Install the Python packages on Windows

In PowerShell, from the project folder:

```powershell
cd C:\dev\Microblog
venv\Scripts\activate
pip install redis rq
pip freeze > requirements.txt
```

## Part 4: Configure the app (Windows side)

### 4.1 `config.py`

Add the Redis URL to the `Config` class:

```python
REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/0'
```

### 4.2 `app/__init__.py`

Add the imports:

```python
from redis import Redis
import rq
```

Inside `create_app()`, after the other extensions are set up:

```python
app.redis = Redis.from_url(app.config['REDIS_URL'])
app.task_queue = rq.Queue('microblog-tasks', connection=app.redis)
```

### 4.3 Test enqueueing from Windows

Create a simple task in `app/tasks.py`:

```python
import time
from rq import get_current_job

def example(seconds):
    job = get_current_job()
    print('Starting task')
    for i in range(seconds):
        job.meta['progress'] = 100.0 * i / seconds
        job.save_meta()
        print(i)
        time.sleep(1)
    job.meta['progress'] = 100
    job.save_meta()
    print('Task completed')
```

## Part 5: Set up the worker environment (inside WSL)

The worker must import your app's code, so it needs the project files and its own **Linux** virtualenv. You can't reuse the Windows `venv`.

In the Debian terminal:

```bash
sudo apt install -y python3 python3-venv python3-pip

cd /mnt/c/dev/Microblog          # same files as C:\dev\Microblog
python3 -m venv ~/microblog-wsl-venv     # keep the venv OUTSIDE the project folder
source ~/microblog-wsl-venv/bin/activate
pip install -r requirements.txt
```

> Keep the Linux venv in your WSL home (`~`), not inside `C:\dev\Microblog`. If you put it in the project folder it would clash with the Windows `venv`.

If `pip install -r requirements.txt` fails on a Windows-only package (for example `pywin32`), remove that line or install the packages individually.

### Environment variables for the worker

The worker needs the same config as the app (database, mail, and so on). Export them in WSL before starting it, or put them in a `.env` file at the project root if your app loads one:

```bash
export FLASK_APP=microblog.py
export REDIS_URL=redis://localhost:6379/0
# plus anything else your Windows app uses: DATABASE_URL, MAIL_SERVER, ...
```

### SQLite warning

If you use SQLite (`app.db`), both the Windows app and the WSL worker will open the same file through `/mnt/c`. This works for light dev use, but SQLite file locking across the Windows/WSL boundary can be unreliable. If you see `database is locked` errors:
- Avoid writing to the DB from both sides at once, or
- Switch to a server database (PostgreSQL or MySQL) that both sides connect to over the network.

## Part 6: Run everything

You'll need two terminals.

**Terminal 1: WSL (Redis + worker)**

```bash
sudo service redis-server start
cd /mnt/c/dev/Microblog
source ~/microblog-wsl-venv/bin/activate
rq worker microblog-tasks
```

Leave this running. You should see `Listening on microblog-tasks...`.

**Terminal 2: Windows PowerShell (the app)**

```powershell
cd C:\dev\Microblog
venv\Scripts\activate
flask run
```

### Smoke test

In a third Windows terminal (venv active):

```powershell
flask shell
```
```python
>>> job = app.task_queue.enqueue('app.tasks.example', 23)
>>> job.get_id()
>>> job.is_finished
```

Watch Terminal 1. The worker should print `Starting task` and count up. After about 23 seconds, `job.is_finished` is `True`.

## Part 7: Troubleshooting

| Symptom | Fix |
|---|---|
| `ConnectionRefusedError` from Windows | Redis isn't running. In WSL run `sudo service redis-server start`. |
| Jobs stay queued forever | The worker isn't running, or it's listening on a different queue name. The names must match: `microblog-tasks`. |
| Worker: `ModuleNotFoundError: app` | Run `rq worker` from `/mnt/c/dev/Microblog` so the project root is on the path. |
| Worker: import errors for packages | The WSL venv is missing packages. Re-run `pip install -r requirements.txt` inside WSL. |
| `database is locked` | See the SQLite warning in Part 5. |
| `localhost:6379` unreachable after reboot | WSL stopped. Open Debian and start Redis again. |
| Windows error `AttributeError: ... fork` when running `rq worker` | Expected. Don't run the worker on Windows; run it in WSL. |

## Optional: experimental all-Windows worker

RQ doesn't officially support Windows. Some people run the worker natively with `SimpleWorker`, which doesn't fork:

```powershell
rq worker microblog-tasks --worker-class rq.SimpleWorker
```

This may work for simple jobs, but it's unsupported, depends on your RQ version, and can break on job timeouts and signal handling. Treat it as a convenience for dev only. The WSL worker above is the reliable setup.

## Optional: native Windows Redis instead of WSL

If you don't want WSL for the Redis server itself, **Memurai** (a Redis-compatible Windows service) or **Docker Desktop** (`docker run -p 6379:6379 redis`) both work. The app config stays the same, since it still connects to `localhost:6379`. You'd still need WSL or a Linux container for the RQ worker.

## Deployment (Linux server)

On the production server, none of the WSL steps apply:

```bash
sudo apt install redis-server
```

Run `rq worker microblog-tasks` as a Supervisor (or systemd) service next to the app, with the same environment variables, and set `REDIS_URL` in the environment.
