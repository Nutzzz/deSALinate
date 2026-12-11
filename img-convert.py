#!/usr/bin/env python3

# Wrapper around SAL utilities to decode a Spinnaker Adventure System image file
# Copyright (C) 2026 Trent Piepho <tpiepho@gmail.com>

import sal
from pathlib import Path
import argparse

if __name__ == "__main__":

    parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="Convert SAL image file(s) to PNG (or other format)",
        epilog="""
Input can be a single sound file, or all files with game folder or wildcard (? or *), in which
case no output should be specified, and files will be created in a subdir with name \"img<port>.\"

The output filename extension is used to determine the image format of the output.  The formats
supported depends on PIL, but at least PNG should work.

Except for the Macintosh, pixels weren't square, so by default this is compensated for so that
output images don't look stretched on a modern screen.  This can be turned off by using the "-1"
option to have the output pixels match the input pixels exactly as in the image.

The image is also blown up, since the resolution is quite small by modern standards and this
helps the aspect ratio correction work.  A scale of 1 can be used to get the original size.
""")

    parser.add_argument("input", help="Input file, wildcard, or game folder", type=Path)
    parser.add_argument("output", help="Output file (omit if input has ? or * wildcards)", type=Path, nargs="?")
    parser.add_argument("-p", "--port", help="Port that the image is from (NOTE: macpb = Fahrenheit 451 PackBits-compression)", choices=sal.PORTS, default="ibm")
    parser.add_argument("-s", "--scale", help="Scale up image", type=int, default=3)
    parser.add_argument("-1", "--onetoone", help="Keep 1:1 input to output aspect ratio", action='store_true')
    args = parser.parse_args()

    if args.output is None:
        if not (args.input.is_dir() or any(c in str(args.input) for c in "?*")):
            parser.error("output is required unless input is a folder or contains ? or *")
        files = sal.media_files(args.input, args.port, snd=False)
        if not files:
            parser.error(f"no files match {args.input}")
        outdir = Path.cwd() / f"img{sal.base_port(args.port)}"
        outdir.mkdir(parents=True, exist_ok=True)
        for f in files:
            try:
                print(f)
                img = sal.image(f, args.port)
                sal.image_save(img, outdir / (f.name + ".png"), args.port, scale=args.scale, keepaspect=args.onetoone)
            except Exception as e:
                print(f"  skipped: {e}")
    else:
        img = sal.image(args.input, args.port)
        sal.image_save(img, args.output, args.port, scale=args.scale, keepaspect=args.onetoone)
