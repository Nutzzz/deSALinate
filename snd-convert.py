#!/usr/bin/env python3

# Wrapper around SAL utilities to decode a Spinnaker Adventure System sound file
# Copyright (C) 2026 Trent Piepho <tpiepho@gmail.com>

import sal
from pathlib import Path
import argparse

if __name__ == "__main__":

    parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="Convert SAL sound file to MID",
        epilog="""
""")

    parser.add_argument("input", help="Input file", type=Path)
    parser.add_argument("output", help="Output file", type=Path)
    parser.add_argument("-p", "--port", help="Port that the sound is from (NOTE: atarinew = Amber and Perry format)", choices=sal.PORTS, default="ibm")
    args = parser.parse_args()

    snd = sal.sound_decode(args.input, args.port)
    sal.sound_save(snd, args.output, args.port)
