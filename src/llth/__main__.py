"""Starts the LLTH web app: python -m llth."""

import sys

import uvicorn

from llth.app import app, current_state
from llth.servers import port_is_free
from llth.settings import SettingsError, load_app_settings


def main() -> None:
    try:
        port = load_app_settings().port
        current_state()
    except SettingsError as error:
        sys.exit(f"LLTH cannot start: {error}")
    if not port_is_free(port):
        sys.exit(f"Port {port} is already in use.")
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
