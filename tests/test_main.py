"""
Tests for main.py entrypoint.
Tests version reading, configuration, environment validation, port checking,
FastAPI app creation, and CLI argument parsing.
"""

import os
import signal
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI

from main import (
    DEFAULT_HOST,
    DEFAULT_LOG_LEVEL,
    DEFAULT_PORT,
    DEFAULT_RELOAD,
    check_port_available,
    create_app,
    get_config_from_env,
    get_version,
    main,
    parse_args,
    run_server,
    setup_signal_handlers,
    validate_environment,
)


class TestGetVersion:
    """Tests for get_version function."""

    def test_returns_valid_version(self, tmp_path: Path) -> None:
        """Test that version is returned as a string from pyproject.toml."""
        pyproject_content = """
[project]
name = "the-world-kernel"
version = "1.2.3"
description = "Test project"
"""
        with patch.object(Path, "parent", new_callable=lambda: tmp_path):
            with patch.object(
                Path, "__truediv__", return_value=tmp_path / "pyproject.toml"
            ):
                with patch.object(Path, "read_text", return_value=pyproject_content):
                    result = get_version()
                    assert isinstance(result, str)
                    assert result == "1.2.3"

    def test_handles_missing_pyproject(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test graceful handling of missing pyproject.toml."""
        with patch.object(
            Path, "read_text", side_effect=FileNotFoundError("File not found")
        ):
            with caplog.at_level("WARNING"):
                result = get_version()
                assert result == "0.0.0"
                assert "pyproject.toml not found" in caplog.text

    def test_handles_malformed_pyproject(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test handling of pyproject.toml without version field."""
        pyproject_content = """
[project]
name = "the-world-kernel"
description = "Test project"
"""
        with patch.object(Path, "read_text", return_value=pyproject_content):
            with caplog.at_level("WARNING"):
                result = get_version()
                assert result == "0.0.0"

    def test_handles_read_error(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test handling of general read errors."""
        with patch.object(
            Path, "read_text", side_effect=PermissionError("Permission denied")
        ):
            with caplog.at_level("WARNING"):
                result = get_version()
                assert result == "0.0.0"
                assert "Error reading pyproject.toml" in caplog.text


class TestGetConfig:
    """Tests for get_config_from_env function."""

    def test_default_values(self) -> None:
        """Test default configuration values."""
        with patch.dict(os.environ, {}, clear=True):
            config = get_config_from_env()
            assert config["host"] == DEFAULT_HOST
            assert config["port"] == DEFAULT_PORT
            assert config["reload"] == DEFAULT_RELOAD
            assert config["log_level"] == DEFAULT_LOG_LEVEL

    def test_custom_values_from_env(self) -> None:
        """Test reading custom values from environment."""
        env_vars = {
            "WORLD_KERNEL_HOST": "0.0.0.0",
            "WORLD_KERNEL_PORT": "3000",
            "WORLD_KERNEL_RELOAD": "true",
            "LOG_LEVEL": "DEBUG",
        }
        with patch.dict(os.environ, env_vars, clear=True):
            config = get_config_from_env()
            assert config["host"] == "0.0.0.0"
            assert config["port"] == 3000
            assert config["reload"] is True
            assert config["log_level"] == "debug"

    def test_type_conversion_port(self) -> None:
        """Test proper type conversion for port."""
        with patch.dict(os.environ, {"WORLD_KERNEL_PORT": "9000"}, clear=True):
            config = get_config_from_env()
            assert isinstance(config["port"], int)
            assert config["port"] == 9000

    def test_type_conversion_reload_true_values(self) -> None:
        """Test reload conversion for true-like values."""
        true_values = ["true", "1", "yes"]
        for value in true_values:
            with patch.dict(os.environ, {"WORLD_KERNEL_RELOAD": value}, clear=True):
                config = get_config_from_env()
                assert config["reload"] is True, f"Failed for value: {value}"

    def test_type_conversion_reload_false_values(self) -> None:
        """Test reload conversion for false-like values."""
        false_values = ["false", "0", "no", "anything", ""]
        for value in false_values:
            with patch.dict(os.environ, {"WORLD_KERNEL_RELOAD": value}, clear=True):
                config = get_config_from_env()
                assert config["reload"] is False, f"Failed for value: {value}"

    def test_log_level_lowercased(self) -> None:
        """Test that log level is lowercased."""
        with patch.dict(os.environ, {"LOG_LEVEL": "WARNING"}, clear=True):
            config = get_config_from_env()
            assert config["log_level"] == "warning"


class TestValidateEnvironment:
    """Tests for validate_environment function."""

    def test_valid_environment(self, tmp_path: Path) -> None:
        """Test with valid paths."""
        model_dir = tmp_path / "models"
        model_dir.mkdir()
        chroma_dir = tmp_path / "data" / "chroma"
        chroma_dir.mkdir(parents=True, exist_ok=True)
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)

        with patch("main.MODEL_PATHS", (model_dir,)):
            with patch("main.CHROMA_DATA_PATH", chroma_dir):
                with patch("main.DATA_PATH", data_dir):
                    result = validate_environment()
                    assert result is True

    def test_missing_model_paths(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test warning for missing model paths."""
        chroma_dir = tmp_path / "data" / "chroma"
        chroma_dir.mkdir(parents=True, exist_ok=True)
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)

        nonexistent_model = tmp_path / "nonexistent_models"

        with patch("main.MODEL_PATHS", (nonexistent_model,)):
            with patch("main.CHROMA_DATA_PATH", chroma_dir):
                with patch("main.DATA_PATH", data_dir):
                    with caplog.at_level("WARNING"):
                        result = validate_environment()
                        assert result is True
                        assert "No model directory found" in caplog.text

    def test_non_writable_chroma_path(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test handling of non-writable ChromaDB path."""
        model_dir = tmp_path / "models"
        model_dir.mkdir()
        chroma_dir = tmp_path / "data" / "chroma"
        chroma_dir.mkdir(parents=True, exist_ok=True)
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)

        with patch("main.MODEL_PATHS", (model_dir,)):
            with patch("main.CHROMA_DATA_PATH", chroma_dir):
                with patch("main.DATA_PATH", data_dir):
                    with patch.object(
                        Path,
                        "write_text",
                        side_effect=PermissionError("Permission denied"),
                    ):
                        with caplog.at_level("ERROR"):
                            result = validate_environment()
                            assert result is False
                            assert "ChromaDB path not writable" in caplog.text

    def test_creates_missing_directories(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test that missing directories are created."""
        model_dir = tmp_path / "models"
        model_dir.mkdir()
        chroma_dir = tmp_path / "new_data" / "chroma"
        data_dir = tmp_path / "new_data"

        with patch("main.MODEL_PATHS", (model_dir,)):
            with patch("main.CHROMA_DATA_PATH", chroma_dir):
                with patch("main.DATA_PATH", data_dir):
                    with caplog.at_level("INFO"):
                        result = validate_environment()
                        assert result is True
                        assert chroma_dir.exists()
                        assert data_dir.exists()


class TestCheckPortAvailable:
    """Tests for check_port_available function."""

    def test_available_port(self) -> None:
        """Test with available port."""
        result = check_port_available("127.0.0.1", 59999)
        assert result is True

    def test_port_in_use(self) -> None:
        """Test with port already in use."""
        mock_socket = MagicMock()
        mock_socket.bind.side_effect = OSError("Address already in use")

        with patch("socket.socket", return_value=mock_socket):
            result = check_port_available("127.0.0.1", 8000)
            assert result is False

    def test_various_hosts(self) -> None:
        """Test with different host addresses."""
        assert check_port_available("127.0.0.1", 59998) is True
        assert check_port_available("0.0.0.0", 59997) is True


class TestCreateApp:
    """Tests for create_app function."""

    def test_returns_fastapi_app(self) -> None:
        """Test that a FastAPI app is returned."""
        app = create_app()
        assert isinstance(app, FastAPI)

    def test_routes_registered(self) -> None:
        """Test that API routes are registered."""
        from starlette.routing import Route

        app = create_app()
        route_paths = [route.path for route in app.routes if isinstance(route, Route)]
        assert any("/health" in path for path in route_paths)

    def test_app_metadata(self) -> None:
        """Test that app has correct metadata."""
        app = create_app()
        assert app.title == "The World Kernel"
        assert "Narrative Intelligence" in app.description
        assert app.docs_url == "/docs"
        assert app.redoc_url == "/redoc"

    def test_app_version_matches(self) -> None:
        """Test that app version matches get_version."""
        app = create_app()
        expected_version = get_version()
        assert app.version == expected_version


class TestCLI:
    """Tests for CLI argument parsing."""

    def test_version_flag(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Test --version flag."""
        with patch("sys.argv", ["main.py", "--version"]):
            result = main()
        assert result == 0
        captured = capsys.readouterr()
        assert "The World Kernel v" in captured.out

    def test_help_flag(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Test --help flag."""
        with pytest.raises(SystemExit) as exc_info:
            parse_args(["--help"])
        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        assert "The World Kernel" in captured.out

    def test_run_command_defaults(self) -> None:
        """Test run command with default options."""
        args = parse_args(["run"])
        assert args.command == "run"
        assert args.host is None
        assert args.port is None
        assert args.reload is None
        assert args.log_level is None

    def test_run_command_with_options(self) -> None:
        """Test run command with custom options."""
        args = parse_args(
            [
                "run",
                "--host",
                "0.0.0.0",
                "--port",
                "3000",
                "--reload",
                "--log-level",
                "debug",
            ]
        )
        assert args.command == "run"
        assert args.host == "0.0.0.0"
        assert args.port == 3000
        assert args.reload is True
        assert args.log_level == "debug"

    def test_no_arguments(self) -> None:
        """Test default behavior (no arguments)."""
        args = parse_args([])
        assert args.version is False
        assert args.command is None

    def test_invalid_log_level(self) -> None:
        """Test that invalid log level is rejected."""
        with pytest.raises(SystemExit):
            parse_args(["run", "--log-level", "invalid"])

    def test_main_with_version(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Test main() with --version flag."""
        with patch("sys.argv", ["main.py", "--version"]):
            result = main()
            assert result == 0
            captured = capsys.readouterr()
            assert "The World Kernel v" in captured.out

    def test_main_no_command_starts_server(self) -> None:
        """Test main() with no command starts server with defaults."""
        mock_run = MagicMock(return_value=0)

        with patch("sys.argv", ["main.py"]):
            with patch("main.run_server", mock_run):
                with patch.dict(os.environ, {}, clear=True):
                    result = main()
                    assert result == 0
                    mock_run.assert_called_once()
                    call_kwargs = mock_run.call_args[1]
                    assert call_kwargs["host"] == DEFAULT_HOST
                    assert call_kwargs["port"] == DEFAULT_PORT

    def test_main_run_command(self) -> None:
        """Test main() with run command."""
        mock_run = MagicMock(return_value=0)

        with patch("sys.argv", ["main.py", "run", "--port", "9000"]):
            with patch("main.run_server", mock_run):
                with patch.dict(os.environ, {}, clear=True):
                    result = main()
                    assert result == 0
                    mock_run.assert_called_once()
                    call_kwargs = mock_run.call_args[1]
                    assert call_kwargs["port"] == 9000


class TestRunServer:
    """Tests for run_server function."""

    def test_port_in_use_returns_error(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that port in use returns error code 1."""
        with patch("main.check_port_available", return_value=False):
            with caplog.at_level("ERROR"):
                result = run_server("127.0.0.1", 8000, False, "info")
                assert result == 1
                assert "Port 8000 is already in use" in caplog.text

    def test_environment_validation_failure(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test that environment validation failure returns error."""
        with patch("main.check_port_available", return_value=True):
            with patch("main.validate_environment", return_value=False):
                with patch("main.setup_signal_handlers"):
                    with caplog.at_level("ERROR"):
                        result = run_server("127.0.0.1", 8000, False, "info")
                        assert result == 1
                        assert "Environment validation failed" in caplog.text

    def test_successful_server_start(self) -> None:
        """Test successful server startup sequence."""
        mock_uvicorn = MagicMock()

        with patch("main.check_port_available", return_value=True):
            with patch("main.validate_environment", return_value=True):
                with patch("main.setup_signal_handlers"):
                    with patch("main.uvicorn.run", mock_uvicorn):
                        with patch("main.print_banner"):
                            with patch("main.print_config"):
                                run_server("127.0.0.1", 8000, False, "info")
                                mock_uvicorn.assert_called_once()


class TestSignalHandlers:
    """Tests for signal handling."""

    def test_setup_signal_handlers(self) -> None:
        """Test that signal handlers are registered."""
        with patch("signal.signal") as mock_signal:
            setup_signal_handlers()
            assert mock_signal.call_count == 2
            registered_signals = [call[0][0] for call in mock_signal.call_args_list]
            assert signal.SIGINT in registered_signals
            assert signal.SIGTERM in registered_signals
