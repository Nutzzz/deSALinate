#!/usr/bin/env python3

# Wrapper around SAL utilities to decode a Spinnaker Adventure System image file
# Copyright (C) 2026 Trent Piepho <tpiepho@gmail.com>

import sal
from pathlib import Path
import argparse

if __name__ == "__main__":

    parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="Convert SAL image file to PNG (or other format)",
        epilog="""
The output filename extension is used to determine the image format of the output.  The formats
supported depends on PIL, but at least PNG should work.

Other than the Macintosh, pixels weren't square, so by default this is compensated for so that
output images don't look stretched on a modern screen.  This can be turned off by using the "-1"
option to have the output pixels match the input pixels exactly as in the image.

The image is also blown up, since the resolution is quite small by modern standards and this
helps the aspect ratio correction work.  A scale of 1 can be used to get the original size.
""")

    parser.add_argument("input", help="Input file", type=Path)
    parser.add_argument("output", help="Output file", type=Path)
    parser.add_argument("-p", "--port", help="Port that the image is from (NOTE: macpb = Fahrenheit 451 PackBits-compression)", choices=sal.PORTS, default="ibm")
    parser.add_argument("-s", "--scale", help="Scale up image", type=int, default=3)
    parser.add_argument("-1", "--onetoone", help="Keep 1:1 input to output aspect ratio", action='store_true')
    args = parser.parse_args()

    img = sal.image(args.input, args.port)
    sal.image_save(img, args.output, args.port, scale=args.scale, keepaspect=args.onetoone)
