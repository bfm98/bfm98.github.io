#!/usr/bin/env python3
"""Launch the Doomsday: Last Survivors command console."""

from __future__ import annotations

import argparse
import webbrowser

from ddls_assistant.server import serve


def main() -> None:
    parser = argparse.ArgumentParser(description="Doomsday Last Survivors command console")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not args.no_browser:
        webbrowser.open(f"http://{args.host}:{args.port}")
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
