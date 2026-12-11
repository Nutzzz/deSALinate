#!/usr/bin/env python3

# Wrapper around SAL utilities to decode a Spinnaker Adventure System sound file
# Copyright (C) 2026 Trent Piepho <tpiepho@gmail.com>

import sal
from pathlib import Path
import argparse

if __name__ == "__main__":

    parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="Convert SAL sound file(s) to MID",
		epilog="""
Input can be a single sound file, or all files with game folder or wildcard (? or *), in which
case no output should be specified, and files will be created in a subdir with name \"snd<port>.\"
""")

    parser.add_argument("input", help="Input file, wildcard, or game folder", type=Path)
    parser.add_argument("output", help="Output file (omit if input has ? or * wildcards)", type=Path, nargs="?")
    parser.add_argument("-p", "--port", help="Port that the sound is from (NOTE: atarinew = Amber and Perry format)", choices=sal.PORTS, default="ibm")
    args = parser.parse_args()

    if args.output is None:
        if not (args.input.is_dir() or any(c in str(args.input) for c in "?*")):
            parser.error("output is required unless input is a folder or contains ? or *")
        files = sal.media_files(args.input, args.port, snd=True)
        if not files:
            parser.error(f"no files match {args.input}")
        outdir = Path.cwd() / f"snd{sal.base_port(args.port)}"
        outdir.mkdir(parents=True, exist_ok=True)
        for f in files:
            try:
                print(f)
                sal.sound_save(sal.sound_decode(f, args.port), outdir / (f.name + ".mid"), args.port)
            except Exception as e:
                print(f"  skipped: {e}")
    else:
        snd = sal.sound_decode(args.input, args.port)
        sal.sound_save(snd, args.output, args.port)
