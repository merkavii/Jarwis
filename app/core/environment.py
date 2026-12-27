"""System, GPU, Ollama, and Python dependency detection without downloading anything."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class PackageStatus:
    """Availability status of a Python package or CLI tool."""

    component: str
    import_name: str
    distribution_name: str
    installed: bool
    version: str | None = None
    required_for: str = ""
    category: str = "core"


@dataclass(slots=True)
class GPUInfo:
    """Detected NVIDIA GPU hardware status."""

    available: bool
    name: str | None = None
    vram_total_mb: int | None = None
    driver_version: str | None = None
    cuda_torch_available: bool = False


@dataclass(slots=True)
class OllamaInfo:
    """Local Ollama binary and downloaded models."""

    cli_available: bool
    cli_path: str | None = None
    models: list[str] = field(default_factory=list)


@dataclass(slots=True)
class EnvironmentReport:
    """Complete read-only snapshot of the runtime environment."""

    os_name: str
    os_release: str
    python_version: str
    python_executable: str
    gpu: GPUInfo
    ollama: OllamaInfo
    gemini_api_key_present: bool
    tools: dict[str, str | None]
    packages: list[PackageStatus]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def missing_selected_architecture(self) -> list[PackageStatus]:
        return [pkg for pkg in self.packages if not pkg.installed]


SELECTED_PACKAGES: list[tuple[str, str, str, str, str]] = [
    # (logical component, import_name, distribution_name, required_for, category)
    ("Typer CLI", "typer", "typer", "Phase 1 CLI", "core"),
    ("Rich Console", "rich", "rich", "Phase 1 CLI formatting", "core"),
    ("Pydantic", "pydantic", "pydantic", "Phase 1 config & models", "core"),
    ("Structlog", "structlog", "structlog", "Phase 1 structured logging", "core"),
    ("Python-Dotenv", "dotenv", "python-dotenv", "Phase 1 .env support", "core"),
    ("PyYAML", "yaml", "PyYAML", "Phase 1 YAML config", "core"),
    ("Pytest", "pytest", "pytest", "Automated testing", "core"),
    ("Cryptography", "cryptography", "cryptography", "Secret vault fallback", "security"),
    ("Gemini Legacy SDK", "google.generativeai", "google-generativeai", "Phase 2 Gemini text", "ai"),
    ("Gemini GenAI SDK (Live)", "google.genai", "google-genai", "Phase 2 Gemini Live", "ai"),
    ("Ollama Python SDK", "ollama", "ollama", "Phase 9 Local AI", "ai"),
    ("Pipecat", "pipecat", "pipecat-ai", "Phase 3 Real-time Voice/Video", "voice"),
    ("SoundDevice", "sounddevice", "sounddevice", "Phase 3 Microphone/Speaker I/O", "voice"),
    ("OpenCV", "cv2", "opencv-python", "Phase 4 Vision/Webcam", "vision"),
    ("MediaPipe", "mediapipe", "mediapipe", "Phase 4 Vision processing", "vision"),
    ("PyWin32", "win32api", "pywin32", "Phase 5 Windows API helpers", "automation"),
    ("Windows-MCP", "windows_mcp", "windows-mcp", "Phase 5 Windows Automation", "automation"),
    ("MCP SDK", "mcp", "mcp", "Phase 5 MCP client/server", "automation"),
    ("Browser-Use", "browser_use", "browser-use", "Phase 6 Browser Automation", "automation"),
    ("Playwright", "playwright", "playwright", "Phase 6 Browser engine", "automation"),
    ("Mem0", "mem0", "mem0ai", "Phase 7 Long-term Memory", "memory"),
    ("FAISS", "faiss", "faiss-cpu", "Phase 7 Local vector store", "memory"),
    ("PySide6", "PySide6", "PySide6", "Phase 1/8 Desktop GUI", "gui"),
    ("Faster-Whisper", "faster_whisper", "faster-whisper", "Phase 9 Offline STT", "offline"),
    ("OpenAI Whisper", "whisper", "openai-whisper", "Phase 9 Offline STT alt", "offline"),
    ("Piper TTS", "piper", "piper-tts", "Phase 9 Offline TTS", "offline"),
]


class EnvironmentDetector:
    """Inspects local Python packages, GPU hardware, CLI tools, and Ollama state."""

    @staticmethod
    def check_package(
        component: str,
        import_name: str,
        distribution_name: str,
        required_for: str = "",
        category: str = "core",
    ) -> PackageStatus:
        try:
            spec = importlib.util.find_spec(import_name)
        except (ModuleNotFoundError, ValueError):
            spec = None
        installed = spec is not None
        version: str | None = None
        if installed:
            try:
                version = importlib.metadata.version(distribution_name)
            except importlib.metadata.PackageNotFoundError:
                version = "installed (version unknown)"
        return PackageStatus(
            component=component,
            import_name=import_name,
            distribution_name=distribution_name,
            installed=installed,
            version=version,
            required_for=required_for,
            category=category,
        )

    @staticmethod
    def detect_gpu() -> GPUInfo:
        nvidia_smi = shutil.which("nvidia-smi")
        cuda_torch = False
        try:
            if importlib.util.find_spec("torch") is not None:
                import torch  # type: ignore[import-not-found]

                cuda_torch = bool(torch.cuda.is_available())
        except Exception:  # noqa: BLE001
            cuda_torch = False

        if not nvidia_smi:
            return GPUInfo(available=False, cuda_torch_available=cuda_torch)

        try:
            proc = subprocess.run(
                [
                    nvidia_smi,
                    "--query-gpu=name,memory.total,driver_version",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                first_line = proc.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first_line.split(",")]
                if len(parts) >= 3:
                    return GPUInfo(
                        available=True,
                        name=parts[0],
                        vram_total_mb=int(float(parts[1])),
                        driver_version=parts[2],
                        cuda_torch_available=cuda_torch,
                    )
        except (OSError, ValueError, subprocess.SubprocessError):
            pass

        return GPUInfo(available=False, cuda_torch_available=cuda_torch)

    @staticmethod
    def detect_ollama() -> OllamaInfo:
        ollama_path = shutil.which("ollama")
        if not ollama_path:
            return OllamaInfo(cli_available=False)

        models: list[str] = []
        try:
            proc = subprocess.run(
                [ollama_path, "list"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if proc.returncode == 0:
                lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
                for ln in lines[1:]:  # skip header
                    models.append(ln.split()[0])
        except (OSError, subprocess.SubprocessError):
            pass

        return OllamaInfo(cli_available=True, cli_path=ollama_path, models=models)

    @staticmethod
    def detect_tools() -> dict[str, str | None]:
        candidates = ("git", "uv", "ollama", "node", "npm", "ffmpeg", "piper")
        return {tool: shutil.which(tool) for tool in candidates}

    def collect(self) -> EnvironmentReport:
        """Collect complete system and dependency status."""
        packages = [
            self.check_package(comp, imp, dist, req, cat)
            for comp, imp, dist, req, cat in SELECTED_PACKAGES
        ]
        has_key = bool(
            os.environ.get("GEMINI_API_KEY")
            or os.environ.get("JARVIS_GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
        )
        return EnvironmentReport(
            os_name=platform.system(),
            os_release=platform.release(),
            python_version=platform.python_version(),
            python_executable=sys.executable,
            gpu=self.detect_gpu(),
            ollama=self.detect_ollama(),
            gemini_api_key_present=has_key,
            tools=self.detect_tools(),
            packages=packages,
        )
