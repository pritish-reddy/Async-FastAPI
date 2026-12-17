"""Run the demo or browser tests on loopback against a private, temporary PostgreSQL cluster."""

import errno
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import psycopg

WEB = Path(__file__).resolve().parents[1]
ROOT = WEB.parent
PG_BIN = Path(subprocess.check_output(["pg_config", "--bindir"], text=True).strip())


@contextmanager
def server(*args, env):
    # Next.js dev starts a child server. Reap the whole group on shutdown.
    with subprocess.Popen(args, cwd=WEB, env=env, start_new_session=True) as process:
        try:
            yield process
        finally:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def ready(process, url):
    with httpx.Client(trust_env=False) as client:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Test server stopped during startup")
            try:
                if client.get(url).is_success:
                    return
            except httpx.TransportError:
                pass
            time.sleep(0.15)
    raise TimeoutError("Test server did not become ready")


@contextmanager
def database():
    # No network listener. Only this OS user can enter the socket directory.
    with TemporaryDirectory(prefix="forma-", dir="/tmp") as tmp:
        storage = Path(tmp) / "data"
        subprocess.run(
            [
                PG_BIN / "initdb",
                "-D",
                storage,
                "-U",
                "forma_test",
                "-A",
                "trust",
                "--no-locale",
                "--encoding=UTF8",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        control = [PG_BIN / "pg_ctl", "-D", storage, "-w"]
        start_args = [
            *control,
            "-l",
            Path(tmp) / "pg.log",
            "-o",
            f"-h '' -k {tmp}",
            "start",
        ]
        with subprocess.Popen(start_args, start_new_session=True) as startup:
            try:
                status = startup.wait()
                if status:
                    raise subprocess.CalledProcessError(status, start_args)
                yield f"postgresql://forma_test@/postgres?host={tmp}"
            finally:
                # If interrupted during startup, wait for pg_ctl before stopping PostgreSQL.
                if startup.wait() == 0:
                    subprocess.run([*control, "-m", "fast", "stop"], check=True)


def run(demo):
    with socket.socket() as api, socket.socket() as web, ExitStack() as stack:
        api.bind(("127.0.0.1", 0))
        requested_port = int(os.getenv("PORT", "3000")) if demo else 0
        # A previous run can leave closed connections in TIME_WAIT on this port.
        web.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            web.bind(("127.0.0.1", requested_port))
            web.listen(1)
        except OSError as exc:
            if not demo or exc.errno != errno.EADDRINUSE:
                raise
            alternate = 3101 if requested_port == 3100 else 3100
            raise SystemExit(
                f"Port {requested_port} is already in use. "
                f"Try PORT={alternate} npm run demo."
            ) from None
        port = str(web.getsockname()[1])
        origin = f"http://127.0.0.1:{api.getsockname()[1]}"
        url = stack.enter_context(database())
        backend = dict(
            os.environ,
            DATABASE_URL=url.replace("postgresql:", "postgresql+psycopg:"),
            AUTH_COOKIE_SECURE="false",
            AUTH_PASSWORD_PEPPER=secrets.token_hex(32),
            AUTH_JWT_SECRET=secrets.token_hex(32),
        )
        frontend = dict(
            os.environ, API_ORIGIN=origin, STORE_ORIGIN=f"http://127.0.0.1:{port}"
        )
        password = os.getenv("DEMO_ADMIN_PASSWORD") if demo else None
        frontend.pop("DEMO_ADMIN_PASSWORD", None)
        test = dict(
            frontend,
            ADMIN_EMAIL="admin@example.com",
            ADMIN_PASSWORD=password or secrets.token_hex(24),
        )
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=backend,
            cwd=ROOT,
            check=True,
        )
        api_port = str(api.getsockname()[1])
        api.close()
        with server(
            sys.executable,
            "-m",
            "uvicorn",
            "api_course.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            api_port,
            "--log-level",
            "warning",
            env=backend,
        ) as fastapi:
            ready(fastapi, origin + "/health/db")
            response = httpx.post(
                origin + "/auth/register",
                json={
                    "email": test["ADMIN_EMAIL"],
                    "password": test["ADMIN_PASSWORD"],
                },
            )
            response.raise_for_status()
            with psycopg.connect(url) as connection:
                connection.execute(
                    "UPDATE users SET is_admin=true WHERE id=%s",
                    (response.json()["id"],),
                )
            web.close()
            with server(
                "node_modules/.bin/next",
                "dev" if demo else "start",
                "-H",
                "127.0.0.1",
                "-p",
                port,
                env=frontend,
            ) as nextjs:
                ready(nextjs, frontend["STORE_ORIGIN"])
                subprocess.run(
                    [
                        "node",
                        "scripts/seed.mjs",
                        "--storefront",
                        frontend["STORE_ORIGIN"],
                    ],
                    cwd=WEB,
                    env=test,
                    check=True,
                )
                if demo:
                    print("Local demo ready at", frontend["STORE_ORIGIN"], flush=True)
                    return nextjs.wait()
                return subprocess.call(
                    ["node_modules/.bin/playwright", "test", *sys.argv[1:]],
                    env=test,
                    cwd=WEB,
                )


if __name__ == "__main__":
    try:
        sys.exit(run("--demo" in sys.argv))
    except KeyboardInterrupt:
        pass
