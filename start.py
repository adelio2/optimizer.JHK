"""Launch from this project directory without generating bytecode files."""
import sys

sys.dont_write_bytecode = True

from optimizer_jhk.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
