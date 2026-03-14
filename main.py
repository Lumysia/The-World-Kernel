"""
The World Kernel - Local-First Narrative Intelligence Server
Entry point for the FastAPI application. Implements TDD-1-Bridge.md.
"""

import argparse
import logging
import re
import signal
import socket
import sys
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Optional, TypedDict

import uvicorn
from fastapi import FastAPI

from kernel_api.config import load_server_config

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_RELOAD = False
DEFAULT_LOG_LEVEL = "info"

LOG_LEVEL_CHOICES = ("critical", "error", "warning", "info", "debug", "trace")
RELOAD_TRUE_VALUES = ("true", "1", "yes")

MODEL_PATHS = (
    Path("models"),
    Path.home() / ".cache" / "llama",
    Path.home() / ".cache" / "huggingface",
)
CHROMA_DATA_PATH = Path("data") / "chroma"
DATA_PATH = Path("data")

BANNER_TEMPLATE = """
╔══════════════════════════════════════════════════════════════════╗
║  Local-First Narrative Intelligence Server                       ║
║  Version: {version:<53}  ║
╚══════════════════════════════════════════════════════════════════╝
"""

CONFIG_TEMPLATE = """
┌──────────────────────────────────────────────────────────────────┐
│ Configuration                                                    │
├──────────────────────────────────────────────────────────────────┤
│  Host:      {host:<52} │
│  Port:      {port:<52} │
│  Reload:    {reload:<52} │
│  Log Level: {log_level:<52} │
└──────────────────────────────────────────────────────────────────┘
"""

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
)
logger = logging.getLogger(__name__)

_shutdown_requested = False


class ConfigDict(TypedDict):
    """Type definition for configuration dictionary."""

    host: str
    port: int
    reload: bool
    log_level: str


def get_version() -> str:
    """Read version from pyproject.toml."""
    pyproject_path = Path(__file__).parent / "pyproject.toml"
    try:
        content = pyproject_path.read_text(encoding="utf-8")
        match = re.search(r'^version\s*=\s*["\']([^"\']+)["\']', content, re.MULTILINE)
        if match:
            return match.group(1)
    except FileNotFoundError:
        logger.warning("pyproject.toml not found, using default version")
    except Exception as e:
        logger.warning(f"Error reading pyproject.toml: {e}")
    return "0.0.0"


def print_banner(version: str) -> None:
    """Print startup banner."""
    print(BANNER_TEMPLATE.format(version=version))


def print_config(host: str, port: int, reload: bool, log_level: str) -> None:
    """Print configuration summary."""
    print(
        CONFIG_TEMPLATE.format(
            host=host,
            port=port,
            reload=str(reload),
            log_level=log_level,
        )
    )


def check_port_available(host: str, port: int) -> bool:
    """Check if a port is available for binding."""
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def validate_environment() -> bool:
    """Validate required directories and configurations."""
    warnings_found = False

    for model_path in MODEL_PATHS:
        if model_path.exists():
            logger.info(f"✓ Model path found: {model_path}")
            break
    else:
        logger.warning(
            f"⚠ No model directory found. Checked: {[str(p) for p in MODEL_PATHS]}"
        )
        logger.warning("  Model inference may not work until models are downloaded.")
        warnings_found = True

    try:
        CHROMA_DATA_PATH.mkdir(parents=True, exist_ok=True)
        test_file = CHROMA_DATA_PATH / ".write_test"
        test_file.write_text("test", encoding="utf-8")
        test_file.unlink()
        logger.info(f"✓ ChromaDB path writable: {CHROMA_DATA_PATH}")
    except PermissionError:
        logger.error(f"✗ ChromaDB path not writable: {CHROMA_DATA_PATH}")
        return False
    except Exception as e:
        logger.warning(f"⚠ Could not verify ChromaDB path: {e}")
        warnings_found = True

    try:
        DATA_PATH.mkdir(parents=True, exist_ok=True)
        logger.info(f"✓ Data directory ready: {DATA_PATH}")
    except Exception as e:
        logger.warning(f"⚠ Could not create data directory: {e}")
        warnings_found = True

    if warnings_found:
        logger.warning(
            "Environment validation completed with warnings. Some features may not work."
        )
    else:
        logger.info("Environment validation completed successfully.")

    return True


def setup_signal_handlers() -> None:
    """Set up signal handlers for graceful shutdown."""

    def signal_handler(signum: int, frame: object) -> None:
        global _shutdown_requested
        signal_name = signal.Signals(signum).name
        logger.info(f"Received {signal_name}, initiating graceful shutdown...")
        _shutdown_requested = True

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager for startup/shutdown events."""
    logger.info("FastAPI application started")
    yield
    logger.info("FastAPI application shutting down")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    from kernel_api.routes import router
    from kernel_api.websocket import router as websocket_router

    app = FastAPI(
        title="The World Kernel",
        description="Local-First Narrative Intelligence Server",
        version=get_version(),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.include_router(router)
    app.include_router(websocket_router, prefix="/ws", tags=["websocket"])

    return app


def run_server(host: str, port: int, reload: bool, log_level: str) -> int:
    """Run the FastAPI server."""
    if not check_port_available(host, port):
        logger.error(f"Port {port} is already in use on {host}")
        logger.error("Please choose a different port or stop the other process.")
        return 1

    setup_signal_handlers()

    version = get_version()
    print_banner(version)
    print_config(host, port, reload, log_level)

    if not validate_environment():
        logger.error("Environment validation failed. Please fix the issues above.")
        return 1

    logger.info(f"Starting server on http://{host}:{port}")
    logger.info("Press Ctrl+C to stop the server")

    try:
        uvicorn.run(
            "main:create_app",
            host=host,
            port=port,
            reload=reload,
            log_level=log_level.lower(),
            factory=True,
        )
    except Exception as e:
        logger.error(f"Server error: {e}")
        return 1

    return 0


def parse_args(args: Optional[list[str]] = None) -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        prog="the-world-kernel",
        description="The World Kernel - Local-First Narrative Intelligence Server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                    Start the server with default settings
  python main.py run                Start the server with default settings
  python main.py run --port 3000    Start the server on port 3000
  python main.py run --reload       Start the server with auto-reload (development)
  python main.py --version          Show version information
""",
    )

    parser.add_argument(
        "--version",
        action="store_true",
        help="Show version information and exit",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    run_parser = subparsers.add_parser("run", help="Start the server")
    run_parser.add_argument(
        "--host",
        type=str,
        default=None,
        help=f"Server bind address (default: {DEFAULT_HOST}, env: WORLD_KERNEL_HOST)",
    )
    run_parser.add_argument(
        "--port",
        type=int,
        default=None,
        help=f"Server port (default: {DEFAULT_PORT}, env: WORLD_KERNEL_PORT)",
    )
    run_parser.add_argument(
        "--reload",
        action="store_true",
        default=None,
        help="Enable auto-reload for development (env: WORLD_KERNEL_RELOAD)",
    )
    run_parser.add_argument(
        "--log-level",
        type=str,
        choices=LOG_LEVEL_CHOICES,
        default=None,
        help=f"Log level (default: {DEFAULT_LOG_LEVEL}, env: LOG_LEVEL)",
    )

    return parser.parse_args(args)


def get_config_from_env() -> ConfigDict:
    """Get configuration from environment variables using centralized config."""
    server_config = load_server_config()
    return {
        "host": server_config.host,
        "port": server_config.port,
        "reload": server_config.reload,
        "log_level": server_config.log_level,
    }


def main() -> int:
    """Main entry point."""
    args = parse_args()

    if args.version:
        version = get_version()
        print(f"The World Kernel v{version}")
        return 0

    if args.command is None:
        config = get_config_from_env()
        return run_server(
            host=config["host"],
            port=config["port"],
            reload=config["reload"],
            log_level=config["log_level"],
        )

    if args.command == "run":
        env_config = get_config_from_env()
        host = args.host if args.host is not None else env_config["host"]
        port = args.port if args.port is not None else env_config["port"]
        reload = args.reload if args.reload is not None else env_config["reload"]
        log_level = (
            args.log_level if args.log_level is not None else env_config["log_level"]
        )

        return run_server(
            host=host,
            port=port,
            reload=reload,
            log_level=log_level,
        )

    logger.error(f"Unknown command: {args.command}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
