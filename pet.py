#!/usr/bin/env python3
"""Ricky, the Wibblet desktop pet. Also serves the start page and Fun Zone on 127.0.0.1:7777.

The code lives in wibblet/pet/; this file just starts it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from wibblet.pet.pet import main  # noqa: E402

if __name__ == "__main__":
    main()
