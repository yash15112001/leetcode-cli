"""Shim so you can run `python main.py ...` after `pip install -e .`. Prefer `lc`."""

from lc_cli.main import main

if __name__ == "__main__":
    main()
