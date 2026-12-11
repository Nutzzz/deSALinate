#!/usr/bin/env python3

# Wrapper around SAL utilities to extract Spinnaker Adventure System PDS archives
# Copyright (C) 2026 Trent Piepho <tpiepho@gmail.com>

import sal
from pathlib import Path
import argparse

if __name__ == "__main__":

	parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter,
		description="Extract files from SAL PDS archive file(s) into a \"pds<port>\" subdir (e.g., pdsapple)",
		epilog="""
Input can be a single PDS file, or multiple files with game folder or wildcard (? or *), in which case the PDS files
are found automatically (GRAPHPDS*/MUSICPDS* for Apple II and Atari ST, *.pds for Macintosh).
""")

	parser.add_argument("input", help="PDS file, game folder or wildcard", type=Path)
	parser.add_argument("-p", "--port", help="Port that the archive is from", choices=["apple", "atari", "atarinew", "mac", "macpb"], default="atari")
	parser.add_argument("-l", "--list", help="Only list the contained files", action="store_true")
	args = parser.parse_args()

	if args.input.is_dir():
		files = sal.pds_files(args.input, args.port)
	elif any(c in str(args.input) for c in "?*"):
		files = sorted(f for f in args.input.parent.glob(args.input.name) if f.is_file() and f.name.lower() != "names.pds")
	else:
		files = [args.input]
	if not files:
		parser.error(f"no PDS files found for {args.input}")

	for f in files:
		try:
			if args.list:
				print(f"{f}:")
				for name, begin, end in sal.pds_list(f, args.port):
					print(f"  {name:12s} 0x{begin:06x} to 0x{end:06x}")
			else:
				out = Path.cwd() / f"pds{sal.base_port(args.port)}"
				written = sal.pds_extract(f, args.port, out)
				print(f"{f}: {len(written)} files -> {out}")
		except Exception as e:
			print(f"{f}: skipped: {e}")
