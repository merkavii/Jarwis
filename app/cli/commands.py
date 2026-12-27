"""Typer command-line interface for JARVIS."""

from __future__ import annotations

import asyncio
from typing import Literal, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from app.core.config import save_user_settings
from app.core.exceptions import JarvisError
from app.gui.app import is_pyside6_available, launch_gui
from app.main_app import JarvisApplication
from app.security.secrets import mask_secret

console = Console()
cli_app = typer.Typer(
    name="jarvis",
    help="JARVIS Personal Desktop Assistant CLI (Phase 1+ Core, Diagnostics, Config, Secrets, Chat).",
    no_args_is_help=True,
)
config_app = typer.Typer(help="Inspect and update JARVIS non-secret settings.")
keys_app = typer.Typer(help="Manage encrypted API keys and secrets locally.")
cli_app.add_typer(config_app, name="config")
cli_app.add_typer(keys_app, name="keys")


def _boot_app() -> JarvisApplication:
    app = JarvisApplication()
    app.start()
    return app


@cli_app.command("status")
def status() -> None:
    """Show JARVIS runtime, AI provider, GPU, and subsystem readiness status."""
    app = _boot_app()
    report = app.inspect_environment()
    gemini_key = app.secrets.get_secret(
        "GEMINI_API_KEY",
        env_aliases=("JARVIS_GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )

    table = Table(title="JARVIS System Status", show_header=True, header_style="bold cyan")
    table.add_column("Subsystem", style="bold")
    table.add_column("State")
    table.add_column("Details")

    table.add_row(
        "Core App",
        "[green]Ready[/green]",
        f"v{app.settings.app.version} | env={app.settings.app.environment} | lang={app.settings.app.default_language}",
    )
    table.add_row(
        "GPU",
        "[green]Detected[/green]" if report.gpu.available else "[yellow]Unavailable[/yellow]",
        f"{report.gpu.name} ({report.gpu.vram_total_mb} MiB)" if report.gpu.available else "No NVIDIA GPU detected",
    )
    table.add_row(
        "AI: Gemini Text",
        "[green]Key Configured[/green]" if gemini_key else "[yellow]API Key Missing[/yellow]",
        f"model={app.settings.ai.gemini.model} | key={mask_secret(gemini_key)}",
    )
    table.add_row(
        "AI: Gemini Live",
        "[green]Ready[/green]" if app.gemini_live_provider.is_ready()[0] else "[yellow]Pending[/yellow]",
        app.gemini_live_provider.is_ready()[1],
    )
    table.add_row(
        "AI: Ollama (Local)",
        "[green]Available[/green]" if report.ollama.cli_available else "[yellow]Missing[/yellow]",
        f"models={', '.join(report.ollama.models) or 'none'}",
    )
    table.add_row(
        "Desktop GUI (PySide6)",
        "[green]Installed[/green]" if is_pyside6_available() else "[yellow]Pending Approval[/yellow]",
        "Ready to launch" if is_pyside6_available() else "See reports/PENDING_DOWNLOADS.md",
    )
    table.add_row(
        "Voice (Pipecat)",
        "[green]Installed[/green]" if app.voice_pipeline.is_backend_available() else "[yellow]Interface Only[/yellow]",
        "Ready to wire" if app.voice_pipeline.is_backend_available() else "pipecat-ai pending installation",
    )
    table.add_row(
        "Windows-MCP",
        "[green]Installed[/green]" if app.windows_automation.is_backend_available() else "[yellow]Interface Only[/yellow]",
        "Ready to wire" if app.windows_automation.is_backend_available() else "windows-mcp + mcp pending installation",
    )
    table.add_row(
        "Browser-Use",
        "[green]Installed[/green]" if app.browser_automation.is_backend_available() else "[yellow]Interface Only[/yellow]",
        "Ready to wire" if app.browser_automation.is_backend_available() else "browser-use + playwright pending installation",
    )
    table.add_row(
        "Memory (Mem0)",
        "[green]Installed[/green]" if app.memory.is_backend_available() else "[yellow]Interface Only[/yellow]",
        "Ready to wire" if app.memory.is_backend_available() else "mem0ai pending installation",
    )

    console.print(table)
    app.stop()


@cli_app.command("deps")
def deps() -> None:
    """List installed vs missing dependencies for the selected JARVIS architecture."""
    app = _boot_app()
    report = app.inspect_environment()

    table = Table(title="JARVIS Selected Architecture Dependency Audit", header_style="bold cyan")
    table.add_column("Component")
    table.add_column("Package")
    table.add_column("Status")
    table.add_column("Version")
    table.add_column("Phase / Purpose")

    for pkg in report.packages:
        status_str = "[green]Installed[/green]" if pkg.installed else "[red]Not Installed[/red]"
        table.add_row(
            pkg.component,
            pkg.distribution_name,
            status_str,
            pkg.version or "-",
            pkg.required_for,
        )

    console.print(table)
    missing_count = len(report.missing_selected_architecture())
    console.print(
        f"\nSummary: {len(report.packages) - missing_count} installed, "
        f"{missing_count} missing (see [bold]reports/PENDING_DOWNLOADS.md[/bold])."
    )
    app.stop()


@cli_app.command("speak")
def speak(
    text: str = typer.Argument(..., help="Text to speak aloud using Gemini TTS (Persian or English)."),
    voice: Optional[str] = typer.Option(None, "--voice", "-v", help="Voice name (e.g. Charon, Kore, Puck)."),
) -> None:
    """Synthesize and play speech aloud via Gemini TTS."""
    from app.voice.gemini_tts import play_audio_bytes

    app = _boot_app()
    try:
        audio_bytes, mime_type = asyncio.run(app.tts_provider.synthesize_raw(text, voice_name=voice))
        console.print(f"[cyan]Speaking ({app.settings.ai.gemini.tts_model})...[/cyan]")
        play_audio_bytes(audio_bytes, mime_type)
    except JarvisError as exc:
        console.print(f"[red]Error:[/red] {exc.message}")
        raise typer.Exit(code=1) from exc
    finally:
        app.stop()


@cli_app.command("gui")
def gui() -> None:
    """Launch the PySide6 JARVIS desktop interface."""
    app = _boot_app()
    try:
        code = launch_gui(app)
        raise typer.Exit(code=code)
    except JarvisError as exc:
        console.print(Panel(f"[yellow]{exc.message}[/yellow]", title="GUI Unavailable"))
        raise typer.Exit(code=1) from exc
    finally:
        app.stop()


@cli_app.command("chat")
def chat(
    prompt: Optional[str] = typer.Option(None, "--prompt", "-p", help="Single message to send."),
    provider: Optional[str] = typer.Option(None, "--provider", help="Override AI provider (gemini | ollama)."),
) -> None:
    """Chat with JARVIS via the active AI provider (Gemini or local Ollama)."""
    app = _boot_app()
    try:
        if provider:
            app.ai_router.set_active_provider(provider)

        if prompt:
            response = asyncio.run(app.ai_router.chat(prompt))
            console.print(Panel(response.content, title=f"JARVIS ({response.provider}:{response.model})"))
            return

        console.print(
            f"[cyan]JARVIS Interactive Chat[/cyan] (provider={app.ai_router.active_provider_name}). "
            "Type 'exit' or 'quit' to leave."
        )
        while True:
            user_input = console.input("[bold green]You>[/bold green] ").strip()
            if user_input.lower() in {"exit", "quit", "خروج"}:
                break
            if not user_input:
                continue
            try:
                response = asyncio.run(app.ai_router.chat(user_input))
                console.print(f"[bold cyan]JARVIS>[/bold cyan] {response.content}")
            except JarvisError as exc:
                console.print(f"[red]Error:[/red] {exc.message}")
    except JarvisError as exc:
        console.print(f"[red]Error:[/red] {exc.message}")
        raise typer.Exit(code=1) from exc
    finally:
        app.stop()


@config_app.command("show")
def config_show() -> None:
    """Print active non-secret JARVIS configuration."""
    app = _boot_app()
    console.print_json(data=app.settings.model_dump(exclude={"project_root"}, mode="json"))
    app.stop()


@config_app.command("set-lang")
def config_set_lang(language: str = typer.Argument(..., help="Default language: fa or en")) -> None:
    """Set and persist default UI/assistant language (fa or en)."""
    if language not in ("fa", "en"):
        console.print("[red]Invalid language. Choose 'fa' or 'en'.[/red]")
        raise typer.Exit(code=2)
    app = _boot_app()
    lang_literal: Literal["fa", "en"] = "fa" if language == "fa" else "en"
    app.settings.app.default_language = lang_literal
    saved_to = save_user_settings(app.settings)
    console.print(f"[green]Default language set to '{language}' and saved to {saved_to}.[/green]")
    app.stop()


@config_app.command("set-provider")
def config_set_provider(provider: str = typer.Argument(..., help="AI provider: gemini or ollama")) -> None:
    """Set and persist default AI provider (gemini or ollama)."""
    if provider not in ("gemini", "ollama"):
        console.print("[red]Invalid provider. Choose 'gemini' or 'ollama'.[/red]")
        raise typer.Exit(code=2)
    app = _boot_app()
    provider_literal: Literal["gemini", "ollama"] = "gemini" if provider == "gemini" else "ollama"
    app.settings.ai.active_provider = provider_literal
    saved_to = save_user_settings(app.settings)
    console.print(f"[green]Active provider set to '{provider}' and saved to {saved_to}.[/green]")
    app.stop()


@keys_app.command("status")
def keys_status() -> None:
    """Show configured secret key names (masked)."""
    app = _boot_app()
    gemini_val = app.secrets.get_secret(
        "GEMINI_API_KEY",
        env_aliases=("JARVIS_GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )
    vault_keys = app.secrets.list_keys()
    console.print(f"GEMINI_API_KEY: {mask_secret(gemini_val)}")
    console.print(f"Vault stored keys: {', '.join(vault_keys) if vault_keys else '<none>'}")
    app.stop()


@keys_app.command("set")
def keys_set(
    name: str = typer.Argument(..., help="Secret key name, e.g. GEMINI_API_KEY"),
    value: str = typer.Option(..., "--value", prompt=True, hide_input=True, help="Secret value"),
) -> None:
    """Encrypt and save a secret in the local DPAPI/Fernet vault."""
    app = _boot_app()
    app.secrets.set_secret(name, value)
    console.print(f"[green]Secret '{name}' stored securely in {app.secrets.vault_path}.[/green]")
    app.stop()


@keys_app.command("delete")
def keys_delete(name: str = typer.Argument(..., help="Secret key name to remove from vault")) -> None:
    """Delete a secret from the local encrypted vault."""
    app = _boot_app()
    removed = app.secrets.delete_secret(name)
    if removed:
        console.print(f"[green]Deleted '{name}' from vault.[/green]")
    else:
        console.print(f"[yellow]Key '{name}' was not found in vault.[/yellow]")
    app.stop()


def run_cli() -> None:
    """Entry point for Typer CLI."""
    cli_app()
