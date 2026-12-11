# Spinnaker Adventure Language (SAL)

This was a system used for some illustrated text adventure games made by
Trillium/Telarium and Windham Classics in the mid 80s.

AFAIK, no one has reverse engineered the virtual machine it used nor are there
any surviving examples of the source for a game using it.  While many other
systems have been decoded, notably those used by Infocom and Sierra in the same
era, this system remains unknown.

I've focused on the game *Nine Princes in Amber*, as it was the only one I had
as a child, and haven't looked into the similarities and differences between it
an the other SAL games.

## The Virtual Machine

Common for the era, whatever language the games was written in was "compiled"
into a program that ran on a virtual CPU, or sequencer.  It's not really much
like a real CPU, there are no loops, and more like I would call a sequencer.  It
runs a series of mid to high level instructions with branches and jumps.

I have reverse engineered a great deal of how it works, see [Detailed
information about SAL sequencer](./docs/sequencer.md)

The "scenes" of the game can be decoded with the `decode.py` program.  It will
print out a disassembly of the code.  It's annotate with source location of
jumps, words assigned to token ID when making comparisons, automatically follows
goto chains, etc.

## PDS Archives

The program `pds-extract.py` will extract the contents of PDS archives. These
files contain images and sounds for the Apple II version of *Amber*, and all
of the Mac and Atari ST ports.

## Images and Sounds

The program `img-convert.py` will convert SAL images into modern image files
(e.g., PNGs). Likewise, the program `snd-convert.py` will convert SAL sounds
into MIDI files.  As for the images, all SAL games and ports are currently
working, except the MSX ports.  The sounds are still WIP; most work at this
point, but there are a few that are not yet correctly decoded.

## Games

### *Nine Princes in Amber* (1985) (Apple II, Atari ST, Commodore 64, IBM)

Information about how this games works, e.g. specific variables used for game
state and the details of the fencing game.

[Amber information](./docs/amber.md)

## Other SAL Games

#### *Amazon* (1984) (Commodore 64, IBM, Atari ST, Macintosh)*
#### *Dragonworld* (1984) (Apple II, Commodore 64, IBM, Macintosh)
#### *Fahrenheit 451* (1984) (Apple II, Commodore 64, IBM, Atari ST, Macintosh)
#### *Perry Mason: The Case of the Mandarin Murder* (1985) (Apple II, Commodore 64, IBM, Atari ST)
#### *Rendezvous with Rama* (1984) (Apple II, Commodore 64, IBM)
#### *Treasure Island* (1985) (Apple II, Commodore 64, IBM, Atari ST)
#### *Wizard of Oz* (1984) (Apple II, Commodore 64, IBM)

* = Note the Apple II version of Amazon was not a SAL game; this was a
game that Spinnaker purchased from Michael Crichton which they later
converted to SAL for the other ports.