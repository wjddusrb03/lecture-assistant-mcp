#!/usr/bin/env python3
"""Interactive setup wizard for lecture-assistant-mcp Claude Desktop integration."""

import json
import os
import platform
import shutil
import sys
from pathlib import Path


def get_claude_config_path() -> Path:
    """Auto-detect Claude Desktop config path based on OS."""
    system = platform.system()
    if system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        return Path(appdata) / "Claude" / "claude_desktop_config.json"
    elif system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    else:
        # Linux / other
        return Path.home() / ".config" / "Claude" / "claude_desktop_config.json"


def print_header():
    print("=" * 60)
    print("  lecture-assistant-mcp Setup Wizard")
    print("=" * 60)
    print()
    print("[INFO] This wizard helps you configure lecture-assistant-mcp")
    print("       for use with Claude Desktop.")
    print()
    print("[INFO] This tool requires NO API keys at all.")
    print("       All features work out of the box:")
    print("       - YouTube transcript extraction")
    print("       - Wikipedia concept lookup")
    print("       - arXiv paper search")
    print()


def setup_claude_config(project_dir: Path):
    """Add lecture-assistant MCP entry to Claude Desktop config."""
    print("-" * 60)
    print("[INFO] Claude Desktop Configuration")
    print()

    config_path = get_claude_config_path()
    print(f"[INFO] Detected config path: {config_path}")

    server_path = str(project_dir / "server.py")
    python_exe = sys.executable

    # Build the MCP entry
    mcp_entry = {
        "command": python_exe,
        "args": [server_path],
    }

    # Load or create config
    config = {}
    if config_path.exists():
        # Backup existing config
        backup_path = config_path.with_suffix(".json.bak")
        shutil.copy2(config_path, backup_path)
        print(f"[OK] Existing config backed up to: {backup_path}")

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"[!!] Could not parse existing config: {e}")
            print("[INFO] Creating new config.")
            config = {}

    # Ensure mcpServers key exists
    if "mcpServers" not in config:
        config["mcpServers"] = {}

    config["mcpServers"]["lecture-assistant"] = mcp_entry

    # Write config
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    print(f"[OK] MCP entry added to: {config_path}")


def print_success():
    print()
    print("=" * 60)
    print("[OK] Setup complete!")
    print("=" * 60)
    print()
    print("Usage examples in Claude Desktop:")
    print()
    print('  "Get the transcript of this YouTube lecture: <URL>"')
    print('  "Explain the key concepts from this lecture"')
    print('  "Search arXiv for papers related to this topic"')
    print('  "Look up the Wikipedia article on neural networks"')
    print()
    print("[INFO] Restart Claude Desktop to load the new MCP server.")
    print()


def main():
    print_header()

    project_dir = Path(__file__).resolve().parent

    setup_claude_config(project_dir)
    print_success()


if __name__ == "__main__":
    main()
