#!/usr/bin/env python3
"""Provider-neutral entry point. Existing codex_dispatch.py callers remain supported."""

from codex_dispatch import main

if __name__ == "__main__":
    raise SystemExit(main())
