"""GNews MCP server package."""

from pathlib import Path

from dotenv import load_dotenv


def _load_dotenv() -> None:
    """Load the nearest .env, preferring the working directory.

    Existing environment variables are not overridden, so shell or MCP-host
    configuration always wins. Searching from the package location makes the
    project .env work even when the host launches the server from another
    directory.
    """
    for directory in (Path.cwd(), *Path(__file__).resolve().parents):
        env_file = directory / ".env"
        if env_file.is_file():
            load_dotenv(env_file, override=False)
            return


_load_dotenv()

__all__ = ["main"]


def main() -> None:
    """Run the server over stdio, the default MCP transport."""
    from gnews_server.server import mcp

    mcp.run()
