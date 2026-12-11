# SAL decoding tools
#
# Copyright (C) 2026 Trent Piepho <tpiepho@gmail.com>
#
from pathlib import Path
import struct
import itertools
from enum import Enum
from typing import Literal, Optional, Callable, Sequence, NamedTuple

def tokens(tokenfile:Path) -> Sequence[str]:
    """ Decode .TOK file, return list of tokens. """
    data = tokenfile.read_bytes()
    size, *offsets = struct.unpack_from("<h128h", data)
    start = struct.calcsize("<128h") + 2
    return [data[s+start:e+start-1].decode() for s, e in zip(offsets, offsets[1:] + [size-start])]

def detok(input:bytes, toks:Sequence[str]) -> str:
    """
    Detokenize a string.
    Stops at terminating NUL byte, which means it decodes the first string in
    `input` and stops.  There can be more data after the first string.
    Needs token list, from tokens(). """
    out = ""
    for b in input:
        if b == 0:
            return out
        if b & 0x80:
            out += f" {toks[b & 0x7f]}"
        else:
            out += chr(b)
    # No terminating NUL byte?!
    return out

def scene(file:Path, tokens:Sequence[str]) -> tuple[Sequence[str], bytes, int]:
    """
    Decode scene file.
    Needs token tabel for decompressing strings, as returned by `tokens()`.
    Returns detokenized list of strings, scene logic data, and offset of scene instructions in file.
    """

    data = file.read_bytes()
    # Four byte magic, then "01 09 00", then file size and string table size
    header = "<4x3xHH"
    headersize = struct.calcsize(header)
    fsize, ssize = struct.unpack_from(header, data)
    if len(data) != fsize:
        raise RuntimeError(f"File size {len(data)} doesn't match header size {fsize}")
    sdata = data[headersize:headersize+ssize]
    tablestart = headersize + ssize

    #offset = 0
    #strings:list[str] = []
    #offs:list[int] = []
    #while offset < size:
    #    string, length = detok(sdata[offset:], tokens)
    #    strings.append(string)
    #    offs.append(offset)
    #    offset += length + 1

    # Number of strings in table, followed by pointers to each string's start
    count, = struct.unpack_from("<H", data, offset=tablestart)
    table = struct.unpack_from(f"<{count}H", data, offset=tablestart+2)
    strings = [detok(sdata[o:], tokens) for o in table]

    if sdata.count(b'\0')-1 != count and sdata.count(b'\0') != count:
        # One NUL per string plus a double NUL to end table
        raise RuntimeError(f"String data has {sdata.count(b'\0')-1} strings but the table has {count}?")

    # Data that follows the string table.  Appears to mostly/entirely be the
    # sequencer program for the game logic in the scene.
    pstart = tablestart+2+count*2
    extra = data[pstart:]

    return strings, extra, pstart

type PartOfSpeech = Literal["noun", "pronoun", "conj", "dansep", "ppronoun",
    "listsep", "delim", "loneword", "verb", "adjective", "prep", "adverb", "article"]
PoSs:list[PartOfSpeech] = ["noun", "pronoun", "conj", "dansep", "ppronoun",
    "listsep", "delim", "loneword", "verb", "adjective", "prep", "adverb", "article"]

# Token ID to list of words with that ID
type TokenList = dict[int, list[str]]

# TokenLists for each part of speech
type Vocab = dict[PartOfSpeech, TokenList]

def vocab(file:Path, verbose=False) -> Vocab:
    """
    Decode the .V vocabulary file.
    Print out list if verbose is set.
    Returns Vocab data.  Each part of speech has a word list.  The word list is indexed by the
    token ID of the word for a given token ID is a list of words that have that ID (i.e., they
    are synonyms).
    """
    data = file.read_bytes()
    # First four bytes look like some kind of magic value.
    # Then index of start of each letters' words (26), plus punctuation (1), and then the total size (1)
    header = "<4x28H"
    index = struct.unpack_from(header, data)
    end = index[-1]
    if len(data) != end:
        raise RuntimeError(f"End of vocab at {end} in header but file is {len(data)} bytes")
    if index[0] != struct.calcsize(header):
        raise RuntimeError(f"Word list (start @ {index[0]:04x}) not after index (end @ {struct.calcsize(header):04x})")
    
    ids:Vocab = {p: {} for p in PoSs}
    def addword(word:str, tid:int, pos:int) -> None:
        pids = ids[PoSs[pos]]
        if tid in pids:
            pids[tid].append(word)
        else:
            pids[tid] = [word]

    i = index[0] # Start of "A" words, index[1] is start of 'B' words, etc.
    while i < end:
        slen = data[i]
        i += 1
        word, = struct.unpack_from(f"{slen}s", data, offset=i)
        i += slen
        word = word.decode("ASCII")
        last = False
        while not last:
            id, pos = struct.unpack_from("BB", data, offset=i)
            i += 2
            last = pos >> 4 == 8
            pos &= 0x7f
            addword(word, id, pos)
            if verbose:
                print(f"{word:11s} {':' if last else '.'} {id:02x} {PoSs[pos]}")
    # Add the ID used to indicate an unknown word
    for pos in ids.values():
        pos[max(pos.keys())+1] = ["*UNK*"]
    return ids

def trace(file:Path) -> Sequence[str]:
    """
    Decode the trace debug word list.
    This is used by the game's trace feature to display the sequencer program
    Returns list of opcode nodes.
    """
    data = file.read_bytes()

    # 4 byte magic value.  Then length of string data.
    size, = struct.unpack_from("<4xH", data)
    start = 6
    end = size+start

    # Number of strings in string data, then offsets of each string's start
    count, = struct.unpack_from("<H", data, offset=end)
    index = struct.unpack_from(f"<{count}H", data, offset=end+2)

    if end + 2 + count*2 != len(data):
        raise RuntimeError(f"File size {len(data)} doesn't match string data {end} plus index {count*2 + 2}")

    return [data[i+start:data.index(b'\0', i+start, end)].decode("ASCII") for i in index]

def scenes(file:Path) -> Sequence[str]:
    """
    Read list of scene files from the .DIB file.
    """
    with open(file, "r") as f: return [n.rstrip() for n in f.readlines() if n != '\x1a']


# Extracted from AMB.T via trace(), above
OpP = Enum('OpP', [
    'NULL', 'p_toggle', 'p_goto', 'p_dense', 'p_sparse', 'TRUE', 'inteq', 'intge', 'intgt', 'intle',
    'intlt', 'refresh', 'streq', 'usreq', 'usrmem', 'vusreq', 'noun_is', 'objroom', 'vobjroom', 'objhave',
    'vobjhave', 'strclose', 'loadtable', 'patt_init', 'ifwind', 'picsoff' ])
OpA = Enum('OpA', [
    'NULL', 'a_toggle', 'a_goto', 'a_invoke', 'a_call', 'cast', 'create', 'intadd', 'intdec', 'intinc',             # 0
    'intset', 'more', 'newdata', 'nomore', 'pause', 'kpause', 'quit', 'restore', 'save', 'strmove',                 # 10
    'strprt', 'strprtn', 'strset', 'usrrnd', 'usrset', 'vintadd', 'vintset', 'vstrprt', 'vstrprtn', 'vstrset',      # 20
    'vusrset', 'getchar_nowait', 'setup', 'strget', 'strprts', 'vstrmove', 'color', 'remblank', 'upcase', 'flookup',# 30
    'chucktable', 'pattern', 'patt_end', 'patt_draw', 'prepare_to_invoke', 'objset', 'objget', 'vobjget', 'objdrop', 'vobjdrop', # 40
    'inventory', 'yes_no', 'spareact', 'musicoff', 'musicon', 'picoff', 'picon', 'traceoff', 'traceon', 'w_open',   # 50
    'show', 'clearpic', 'clearscreen', 'play', 'niplay', 'kill_music', 'end_game', 'parse' ])                       # 60
    
# Strings from "AMB" file.  Referenced from other scenes by setting high bit of string ID.
GLOBAL_STR = [ 'Try rephrasing this.', 'You cannot go that way.',
    'You do not have the ', 'You already have the ', 'You do not see that.', 'Dropped.', 'Taken.',
    "That doesn't help.", 'Your attempt fails.' ]

type BranchType = Literal["C", "G", "B"] | tuple[Literal["S"], int, int]
# Dict key is branch target address, value is dict with branch origin address and the branch type
type ComeFrom = dict[int, dict[int, BranchType]]

_trace, _vocab, _scenes = trace, vocab, scenes

def decode(strings:list[str], data:bytes, loc=0x0, 
           quiet=False, comefrom:ComeFrom = {},
           t:Optional[Sequence[str]]=None, voc:Optional[Vocab]=None, scenes:Optional[Sequence[str]]=None) -> ComeFrom:
    """ 
    Attempt to decode the sequencer opcodes.
    Pass in the string list and the program data from scene()'s return value.
    The start location offset can be provided so that the instruction addresses match the
    location in the file or the location in memory when the scene is being run.

    Also uses the trace term list, vocabulary and scene list.  These will be read from files if
    not provided.

    Setting quiet will not print anything, but still return the comefrom data.  This allows
    a two pass mode to get backward jump addresses.
    """
    if t is None: t = _trace(Path("AMB.T"))
    if voc is None: voc = _vocab(Path("AMB.V"))
    if scenes is None: scenes = _scenes(Path("AMB.DIB"))

    # Seems like there are two lists of opcodes, each begins with NULL
    aops = t[t.index('NULL', 1):]
    pops = t[:t.index('NULL', 1)]

    # Seems like variable 2 has the verb and 6 the noun, from the last parse.  Not sure if
    # there's sequencer code to put them there, and it might not always do the same thing, or if
    # that's just where the parser puts them all the time.
    VPoS = { 1: voc['noun'], 2: voc['verb'], 3: voc['adverb'], 6: voc['noun'], 7: voc['noun'], 11: voc['noun'], 16: voc['loneword'] }

    found = set()       # Keep track of strings we find used somewhere

    i = 0 # Current position in data
    offset = 0 # Start of current instruction
    mode = 'P'
    start = True # Start of new sequence
    end = False # End of the sequence

    def prfrom(whence:int, how:BranchType) -> str:
        nonlocal loc
        if how == "G":
            return f"{whence+loc:04x}"
        elif how == "C":
            return f"↻{whence+loc:04x}"
        elif how == "B":
            return f"⌥{whence+loc:04x}"
        elif isinstance(how, tuple):
            if how[0] == 'S':
                if how[2] == -1:
                    return f"{whence+loc:04x}←??"
                words = VPoS.get(how[1])
                if words:
                    return f"{whence+loc:04x}←'{words[how[2]][0]}'"
                else:
                    return f"{whence+loc:04x}←{how[2]:02x}"
        return f"{whence+loc:04x}?"

    # Convert string ID to string
    def sidstr(sid:int, ex:str="") -> str:
        if ex.startswith('!'):
            if sid < len(GLOBAL_STR):
                return f"<{ex}{sid:02x}>{GLOBAL_STR[sid]}"
        return f"<{ex}{sid:02x}>{strings[sid]}"

    # Print an instruction.
    def pr(text:str="") -> None:
        nonlocal data
        nonlocal i
        nonlocal offset
        nonlocal start
        nonlocal end
        next = [f"{d:02x}" for d in data[i:i+2]]
        ops = [f"{d:02x}" for d in data[offset:i]]

        if start: ch = ' '
        else: ch = '|'
        if offset in comefrom:
            print(f"{ch}     ↙ {" ".join(prfrom(o, b) for o, b in comefrom[offset].items())}")

        if start: ch = '⮦'
        elif end: ch = '⮡'
        else: ch = '⍿'
        print(f"{ch} {offset+loc:04x} | {data[offset-1]:02x} ← ", end='')
        for j, block in enumerate(itertools.batched(ops, 8)):
            print(f"{"\n              " if j else ""}{" ".join(block):23s}", end='')
        print(f" → {" ".join(next):5s} {mode}: {text}")

    # Print extra instruction text
    def prtext(text:str) -> None:
        print(f"| {text}")

    # Quiet mode, just parse instructions
    if quiet:
        pr = lambda text="": None
        prtext = lambda text: None

    # Consume a 1 or 2 byte offset
    def getoffset() -> int:
        nonlocal data
        nonlocal i
        o = data[i]
        i += 1
        if o & 0x80:
            o = (o & 0x7f) << 8 | data[i]
            i += 1
        return o

    # Consume a 1 or 2 byte string ID
    def getstr() -> tuple[int, str]:
        nonlocal data
        nonlocal i
        ex = ""
        sid = data[i] & 0x7f
        if data[i] & 0x80: ex += "!"
        i += 1
        if sid & 0x40:
            ex += "+"
            sid = (sid & 0x3f) << 8 | data[i]
            if sid < 0x40:
                raise RuntimeError(f"Unexpected String ID {data[i-1]:02x} {data[i]:02x}")
            i += 1
        return sid, ex

    # Turn offset into string.  Follows the offset if it goes to a goto instruction.
    def offstr(o:int, base:Optional[int]=None, delta=True) -> str:
        if base is None: base = offset
        if base+o > len(data): note = " SEGFAULT"
        elif data[base+o] == 0: note = " RET"
        # Maybe we can always assume mode P after a jump?
        elif data[base+o] not in OpA and data[base+o] not in OpP: note = " ILL"
        elif data[base+o] == 0x02:
            # it's a goto
            next = data[base+o+1]
            if next & 0x80:
                next = (next & 0x7f) << 8 | data[base+o+2]
            note = f" ⇒ {offstr(next+1, base+o, False)}"
        else: note = ""
        prefix = f"+{o} " if delta else ""
        return f"{prefix}@{base+o+loc:04x}{note}"
        #return f"{prefix}{base+o:04x} (@{base+o+loc:04x}){note}"

    # Mark an address as the target of a jump instruction
    def jmptarget(where:int, what:BranchType, base:Optional[int]=None) -> None:
        nonlocal comefrom
        nonlocal offset
        if base is None: base = offset
        where += base
        if where not in comefrom: comefrom[where] = dict()
        comefrom[where][offset] = what

    while i < len(data):
        b = data[i]
        offset = i
        i += 1

        if end:
            start = True
            end = False

        try:
            op = OpA(b+1) if mode == 'A' else OpP(b+1)
        except ValueError:
            pr("Error")
            continue

        if op == OpA.strprt or op == OpA.strprtn:
            ss:list[str] = []
            i -= 1
            # Join print op sequences together
            while b == 0x14 or b == 0x15:
                i += 1
                sid, ex = getstr()
                found.add(sid)
                nl = "\n" if len(ss) > 0 and b == 0x14 else ""
                ss.append(f"{nl}{sidstr(sid, ex)}")
                b = data[i]
            pr(f"Print (length {len(ss)})")
            prtext("".join(ss))

        elif op in [OpA.vstrprt, OpA.vstrprtn]:
            f = data[i]
            i += 1
            pr(f"Print str {f:02x}")

        elif op == OpA.yes_no:
            sid, ex = getstr()
            f = data[i]
            found.add(sid)
            i += 1
            pr(f"Yes/No usr {f:02x} {sidstr(sid, ex)}")

        elif op in [OpA.vusrset, OpA.vintset, OpA.vstrset, OpA.usrset, OpA.objset, OpA.intset]:
            f = data[i]
            v = data[i+1]
            i += 2
            # Get usr, int, str type
            vartype = op.name[1:4] if op.name[0] == 'v' else op.name[0:3]
            pr(f"Set {vartype} {f:02x} = {vartype+' ' if op.name[0] == 'v' else ''}{v:02x}")

        elif op == OpA.strmove:
            f = data[i]
            i += 1
            sid, ex = getstr()
            found.add(sid)
            pr(f"Set str {f:02x} = {sidstr(sid, ex)}")
        elif op == OpA.vstrmove:
            f = data[i]
            v = data[i+1]
            i += 2
            pr(f"Set str {f:02x} = str {v:02x}")

        elif op in [OpA.intinc, OpA.intdec]:
            f = data[i]
            i += 1
            pr(f"{op.name[3:]} int {f:02x}")

        elif op in [OpA.vintadd, OpA.intadd]:
            f = data[i]
            v = data[i+1]
            i += 2
            pr(f"Add int {f:02x} += {"int " if op == OpA.vintadd else ""}{v:02x}")

        elif op == OpA.usrrnd:
            f = data[i]
            v = data[i+1]
            v2 = data[i+2]
            i += 3
            pr(f"Random usr {f:02x} = {v}-{v2}")

        elif op in [OpP.usreq]:
            f = data[i]
            v = data[i+1]
            i += 2
            o = getoffset() + 3
            jmptarget(o, 'B')
            word = VPoS[f][v] if f in VPoS else ""
            pr(f"Test {op.name[:3]} {f:02x} == {v:02x}, else {offstr(o)} {word}")

        elif op in [OpP.inteq, OpP.intgt, OpP.intge, OpP.intlt, OpP.intle]:
            f = data[i]
            v = data[i+1]
            i += 2
            o = getoffset() + 3
            jmptarget(o, 'B')
            pr(f"Compare int {f:02x} {op.name[3:]} {v}, else {offstr(o)}")

        elif op in [OpP.strclose, OpP.streq]:
            f = data[i]
            i += 1
            sid, ex = getstr()
            o = i - offset # Location based on start of offset byte
            o += getoffset()
            jmptarget(o, 'B')
            pr(f"{"Equal" if op == OpP.streq else "Close"} str {f:02x} to {sidstr(sid, ex)}, else goto {offstr(o)}")
            found.add(sid)

        elif op in [OpP.objroom, OpP.objhave]:
            f = data[i]
            i += 1
            o = getoffset() + 2
            jmptarget(o, 'B')
            word = voc['noun'][f]
            pr(f"{op.name[3:]}? obj {f:02x} else {offstr(o)} {word}")
        elif op in [OpP.vobjhave, OpP.vobjroom]:
            f = data[i]
            i += 1
            o = getoffset() + 2
            jmptarget(o, 'B')
            pr(f"{op.name[4:]}? obj usr {f:02x}, else {offstr(o)}")

        elif op in [OpA.vobjdrop, OpA.vobjget]:
            f = data[i]
            i += 1
            pr(f"{op.name[4:].capitalize()} obj usr {f:02x}")
        elif op in [OpA.objdrop, OpA.objget]:
            f = data[i]
            i += 1
            word = voc['noun'][f]
            pr(f"{op.name[3:]} obj {f:02x} {word}")

        elif op == OpP.p_dense:
            f = data[i]
            n = data[i+1]
            i += 2
            end = True
            dtable:list[int] = []
            for j in range(n+1):
                o = data[i] << 8 | data[i+1]   # big endian
                o += i - offset
                i += 2
                dtable.append(o)
                jmptarget(o, ('S', f, j if j != n else -1))
            pr(f"Dense usr {f:02x} ({len(dtable)-1} entries)")
            for j, o in enumerate(dtable):
                prtext(f"{'-' if j == len(dtable)-1 else j} ⇒ {offstr(o)}")
            del dtable

        elif op == OpP.p_sparse:
            f = data[i]
            n = data[i+1]
            i += 2
            end = True
            stable:list[tuple[int,int]] = []
            for _ in range(n):
                v = data[i]
                i += 1
                b = i - offset # Base for offset, from start of instruction
                o = getoffset() + b
                jmptarget(o, ('S', f, v))
                stable.append((v, o))
            b = i - offset
            default = getoffset() + b
            jmptarget(default, ('S', f, -1))
            pr(f"Sparse usr {f:02x} ({n} entries)")

            words = VPoS.get(f)
            for v, o in stable:
                word = words[v] if words else ""
                prtext(f"{v:02x} ⇒ {offstr(o)} {word}")
            prtext(f"-- ⇒ {offstr(default)}")
            del stable

        elif op == OpP.TRUE:
            o = getoffset()  # unused, but we need to decode the length
            pr(f"NOP")

        elif op == OpP.refresh:
            o = getoffset() + 1
            jmptarget(o, 'C')
            pr(f"Refresh? {offstr(o)}")

        elif op == OpP.usrmem:
            f = data[i]
            v = data[i+1]
            v2 = data[i+2]
            i += 3
            o = getoffset() + 4
            jmptarget(o, 'B')
            pr(f"Between usr {f:02x} {v:02x}–{v2:02x}, else {offstr(o)}")

        elif op == OpA.a_call:
            o = getoffset()
            jmptarget(o, 'C', 0)
            pr(f"Call {offstr(o, 0)}")
            # Not end, it can return to here
            # mode = 'P'
        elif op == OpA.prepare_to_invoke:
            f = data[i]
            i += 1
            # Not sure if this uses the scene list or not.
            pr(f"Prepare to Invoke {f:02x} '{scenes[f]}'")

        elif op == OpA.a_invoke:
            f = data[i]
            i += 1
            if f & 0x80:
                pr(f"Invoke {f:02x}")
            else:
                pr(f"Invoke {f:02x} '{scenes[f]}'")
            # I think a return goes back to the next instruction

        elif op == OpA.show:
            v = data[i]
            i += 1
            if v & 0x80:
                # theory is high bit indicates two byte value
                v = (v & 0x7f) << 8 | data[i]
                i += 1
            # high bit here too?
            f = data[i]
            i += 1
            p, ex = getstr()
            pr(f"Show {v},{f} {sidstr(p, ex)}")
            found.add(p)

        elif op == OpA.w_open:
            f = data[i]
            i += 1
            pr(f"Window Open {f:02x}")

        # Misc one byte argument actions
        elif op in [OpA.kpause, OpA.upcase, OpA.clearpic]:
            f = data[i]
            i += 1
            pr(f"{op.name} {f:02x}")

        # Misc no argument actions
        elif op in [OpA.newdata, OpA.inventory, OpA.setup, OpA.create, OpA.more, OpA.nomore, OpA.picon, OpA.picoff, OpA.quit, OpA.musicon, OpA.musicoff, OpA.traceon, OpA.traceoff, OpA.restore, OpA.save, OpA.chucktable]:
            pr(op.name)
            
        elif op == OpA.play:
            f, ex = getstr()
            found.add(f)
            pr(f"Play sound {sidstr(f, ex)}")

        elif op == OpP.ifwind:
            v = data[i]
            i += 1
            o = getoffset() + 2
            jmptarget(o, 'B')
            # Don't know the meaning of the value
            pr(f"If window {v}, else goto {offstr(o)}")

        elif op == OpP.noun_is:
            v = data[i]
            i += 1
            o = getoffset() + 2
            jmptarget(o, 'B')
            pr(f"Noun is {v:02x} '{voc['noun'][v]}', else goto {offstr(o)}")

        elif op == OpP.picsoff:
            o = getoffset() + 1
            jmptarget(o, 'B')
            pr(f"{op.name}, else goto {offstr(o)}")

        elif op == OpA.cast:
            p1 = data[i]
            v = data[i+1]
            p2 = data[i+2]
            v2 = data[i+3]
            i += 4
            pr(f"Cast usr {v:02x} from {PoSs[p1]} to {PoSs[p2] if p2 < len(PoSs) else "??"}")

        elif op == OpP.loadtable:
            sid, ex = getstr()
            o = getoffset() + 2
            jmptarget(o, 'B')
            pr(f"Loadtable {sidstr(sid, ex)}, else {offstr(o)}")
            found.add(sid)

        elif op == OpA.flookup:
            f = data[i]
            i += 1
            pr(f"Flookup {f:02x}")

        elif op == OpA.parse:
            i += 39 # Seems like it's this big?
            pr(f"Parse")

        elif b == 0x00:
            end = True
            pr("Return")
            mode = 'P'
        elif b == 0x01:
            pr("Toggle")
            mode = 'A' if mode == 'P' else 'P'
        elif b == 0x02:
            o = getoffset() + 1
            jmptarget(o, 'G')
            end = True
            pr(f"Goto {offstr(o)}")
            mode = 'P'
        else:
            # Undecoded instructions
            acode = "" if b >= len(aops) else aops[b]
            pcode = "" if b >= len(pops) else pops[b]
            if acode != "" or pcode != "":
                pr(f"Opcode {acode} {pcode}")

        start = False

    # Print strings that never got used
    if not quiet:
        unused = set(range(len(strings))) - found
        if unused:
            print("Unused strings:")
            for i in unused: print(f"<{i:02x}>{strings[i]}")

    return comefrom

def decode2(strings:list[str], data:bytes, loc=0x0, 
            t:Optional[Sequence[str]]=None, voc:Optional[Vocab]=None, scenes:Optional[Sequence[str]]=None) -> None:
    """ Two pass decode.
    First pass finds all the branch targets, second pass prints the program and annotates
    branch targets with data from the first pass.
    """
    if t is None: t = _trace(Path("AMB.T"))
    if voc is None: voc = _vocab(Path("AMB.V"))
    if scenes is None: scenes = _scenes(Path("AMB.DIB"))

    comefrom = decode(strings, data, loc, quiet=True, t=t, voc=voc, scenes=scenes)
    decode(strings, data, loc, quiet=False, comefrom=comefrom, t=t, voc=voc, scenes=scenes)

from PIL import Image

def image_ibm(file:Path) -> Image.Image:
    """
    Decode an IBM (CGA) image file into a PIL image
    """
    data = file.read_bytes()

    pal, bg, count, height, width = struct.unpack_from("<BBhBB", data)

    if bg != 0:
        raise RuntimeError(f"Background/intensity value {bg} not supported")

    i = Image.new(mode="P", size=(width*2, height), color=0)
    # Low intensity CGA palettes 0 and 1
    cga = [[0,0,0, 0,0xaa,0, 0xaa,0,0, 0xaa,0x55,0],
           [0,0,0, 0,0xaa,0xaa, 0xaa,00,0xaa, 0xaa,0xaa,0xaa] ]
    i.putpalette(cga[pal])

    # Byte with four packed doublepixels into to 8x1 pixel image
    def toimage(p:int) -> Image.Image:
        block = bytearray(8)
        for n in range(4):
            color = p & 3
            block[7-2*n] = color
            block[6-2*n] = color
            p >>= 2
        return Image.frombytes(mode="P", size=(8,1), data=block)

    x = 0
    y = 0
    total = 0
    for t in itertools.batched(data[6:], 3):
        if x >= width*2:
            raise RuntimeError(f"Image finished but there's still data left")
        if len(t) == 2:
            total += 1
            t = (t[0], t[1], 0)
        else:
            total += 2
        c1, l, c2 = t
        l2 = l & 0x0f
        l1 = l >> 4
        for l, c in ((l1, c1), (l2, c2)):
            block = toimage(c)
            for n in range(l):
                i.paste(block, (x, y))
                y += 1
                if y == height:
                    y = 0
                    x += 8
    if count != total:
        raise RuntimeError(f"Expected {count} pixels but image finished with only {total}")

    return i

AII_PALETTE = [(0,0,0), (0x38,0xb0,0x2b), (0xc5,0x4d,0xc1), (255,255,255),
               (0,0,0), (0xd1,0x65,0x32), (0x2d,0x98,0xcb), (255,255,255)]

C64_PALETTE = [(0,0,0), (255,255,255), (0x9b,0x3b,0x2b), (0x68,0xb7,0xc9), (0x8f,0x39,0xad), (0x4b,0x9e,0x33),
               (0x32,0x22,0x99), (0xd2,0xe6,0x5e), (0x9e,0x62,0x1b), (0x57,0x44,0x00), (0xce,0x7c,0x68),
               (0x4a,0x4a,0x4a), (0x7a,0x7a,0x7a), (0x8f,0xe6,0x6e), (0x7b,0x68,0xe6), (0xa8,0xa8,0xa8)]
C64_FAIL_COLOR = 4

def image_apple(file:Path) -> Image.Image:
    """ Decode an Apple II image (280x192 HIRES artifact colors, width is halved). """
    data = file.read_bytes()
    height, width = data[5], data[6]
    if not (0 < width <= 140 and 0 < height <= 192):
        raise RuntimeError(f"Image size {width}x{height} out of range")

    mono:dict[tuple[int, int], tuple[bool, bool]] = {}
    mx = my = 0
    def emit(b:int, run:int) -> None:
        nonlocal mx, my
        for _ in range(run):
            for p in range(7):
                mono.setdefault((mx + p, my), ((b >> p) & 1 == 1, b & 0x80 != 0))
            my += 1
            if my >= height:
                my = 0
                mx += 7

    for t in itertools.batched(data[7:], 3):
        emit(t[0], (t[1] >> 4) if len(t) > 1 else 1)
        if len(t) == 3:
            emit(t[2], t[1] & 0xf)

    img = Image.new("RGB", (width, height))
    for y in range(height):
        for x in range(width):
            (p1, pal1) = mono.get((x*2, y), (False, False))
            (p2, pal2) = mono.get((x*2+1, y), (False, False))
            c1 = 4 if pal1 else 0
            c2 = 4 if pal2 else 0
            if p1 and p2: c = c2 + 3
            elif p2: c = c2 + 1
            elif p1: c = c1 + 2
            else: c = c1
            img.putpixel((x, y), AII_PALETTE[c])
    return img

def image_atari(file:Path) -> Image.Image:
    """ Decode an Atari ST image (16 color, four sequential bitplanes of 4x2 blocks). """
    data = file.read_bytes()
    width = (data[2] << 8) | data[3]
    height = (data[4] << 8) | data[5]
    if not (0 < width <= 160 and 0 < height <= 200):
        raise RuntimeError(f"Image size {width}x{height} out of range")

    pal = data[6:0x36]
    palette = [(( pal[i] & 15) * 17, (pal[i+16] & 15) * 17, (pal[i+32] & 15) * 17) for i in range(16)]

    maxx = width // 4
    maxy = height // 2
    planes = [bytearray(width * height) for _ in range(4)]
    ptr = 0x36
    bx = by = 0
    extra = 0

    def advance() -> bool:
        """ Move to next block; False once past the bottom. """
        nonlocal bx, by
        bx += 1
        if bx > maxx:
            bx -= maxx + 1
            by += 1
            return by <= maxy
        return True

    for plane in planes:
        if by > maxy:
            by -= maxy + 1
        while ptr < len(data) - 2:
            b = data[ptr]
            ptr += 1
            if b == 0:
                skip = data[ptr]
                ptr += 1
                if skip == 0:   # double zero adds 256 to the next skip
                    extra += 1
                    continue
                skip += extra * 256
                extra = 0
                if not all(advance() for _ in range(skip)):
                    break
                continue
            if b == 0xff:
                fill = data[ptr]
                ptr += 1
                done = False
                for _ in range(fill):
                    for p in range(4):
                        x, y = bx * 4 + p, by * 2
                        if x < width and y + 1 < height:
                            plane[y * width + x] = 1
                            plane[(y + 1) * width + x] = 1
                    if not advance():
                        done = True
                        break
                if done:
                    break
                continue
            if bx < maxx and by < maxy:
                for p in range(4):
                    x, y = bx * 4 + p, by * 2
                    if x < width and y + 1 < height:
                        plane[y * width + x] = (b >> (7 - p)) & 1
                        plane[(y + 1) * width + x] = (b >> (3 - p)) & 1
            if not advance():
                break

    img = Image.new("RGB", (width, height))
    for i in range(width * height):
        idx = planes[0][i] | (planes[1][i] << 1) | (planes[2][i] << 2) | (planes[3][i] << 3)
        img.putpixel((i % width, i // width), palette[idx])
    return img

def image_c64(file:Path) -> Image.Image:
    """ Decode a Commodore 64 multicolor image (160x200, 4x8 blocks with two color maps and a bitmask stream). """
    data = file.read_bytes()
    n = len(data)
    height, width = data[4], data[5]
    if not (0 < width <= 160 and 0 < height <= 200):
        raise RuntimeError(f"Image size {width}x{height} out of range")

    # Header (hh ww) marks the start of each section; at least four sections are required
    sections = 2
    off = 0x0A
    while off < n - 1:
        if off + 2 < n and data[off] == height and data[off+1] == width:
            sections += 1
            off += 2
        off += 1
    if sections < 4:
        raise RuntimeError(f"4 sections required, only {sections} found")

    total = width // 4 * (height // 8)
    cmap = [[C64_FAIL_COLOR] * 4 for _ in range(total)]

    def make_map(section2:bool, ptr:int) -> int:
        """ Fill color map from RLE nibbles; returns new read pointer. """
        idx = 0
        def add(ca:int, cb:int, run:int) -> bool:
            nonlocal idx
            if idx + run > total and ca == 15 and cb == 15:
                return True
            for _ in range(run):
                if idx >= total:
                    return True
                if section2:
                    cmap[idx][0:2] = [ca, cb]
                else:
                    cmap[idx][2:4] = [ca, cb]
                idx += 1
            return False

        i = ptr
        while i < n - 1 and idx < total:
            b = data[i]
            i += 1
            b2 = data[i]
            if add(b >> 4, b & 15, b2 >> 4):
                return i
            if i < n - 1 and idx < total:
                i += 1
                b3 = data[i]
                if add(b3 >> 4, b3 & 15, b2 & 15):
                    return i
            i += 1
        return min(i + 1, n)

    ptr = 0x0A
    for s in range(2):
        ptr = make_map(s == 1, ptr)
        check = ptr + 3
        while ptr <= check and ptr < n:
            if ptr < n - 1 and data[ptr] == height and data[ptr+1] == width:
                ptr += 2
                break
            ptr += 1
    if ptr >= n:
        raise RuntimeError("4 sections required, only 3 found")
    s3 = data[ptr:]

    # Unset last block (padding run skipped) copies the previous one
    if total > 1 and cmap[-1] == [C64_FAIL_COLOR] * 4:
        cmap[-1] = list(cmap[-2])

    img = Image.new("RGB", (width, height))
    idx3 = 0
    run = 0
    mask = 0
    pend_mask = pend_run = 0
    pending = False
    high = height // 8
    for x in range(0, width, 4):
        for y in range(height):
            if run <= 0:
                if pending and pend_run > 0:
                    mask, run, pending = pend_mask, pend_run, False
                elif idx3 + 1 < len(s3):
                    mask = s3[idx3]
                    lengths = s3[idx3+1]
                    idx3 += 2
                    pend_mask = s3[idx3] if idx3 < len(s3) else 0
                    idx3 += 1 if idx3 < len(s3) else 0
                    run = lengths >> 4
                    pend_run = lengths & 15
                    pending = pend_run > 0
                    if run <= 0:
                        mask, run, pending = pend_mask, pend_run, False
                else:
                    mask, run, pending = 0xff, 1, False
            blk = (x // 4) * high + y // 8
            if blk < total:
                for xo in range(4):
                    pair = (mask >> ((3 - xo) * 2)) & 3
                    c = cmap[blk]
                    color = (0, c[0], c[1], c[3])[pair]
                    img.putpixel((x + xo, y), C64_PALETTE[color])
            run -= 1
    return img

MAC_MAX_WIDTH, MAC_MAX_HEIGHT = 480, 300

def image_mac(file:Path, packbits=False) -> Image.Image:
    """ Decode a Macintosh 1bpp image, either SAL nibble-RLE or PackBits compressed. """
    data = file.read_bytes()
    if len(data) < 0x16:
        raise RuntimeError("Not a Mac image: file too short")
    width = (data[0] << 8) | data[1]
    height = (data[2] << 8) | data[3]
    if not (0 < width <= MAC_MAX_WIDTH and 0 < height <= MAC_MAX_HEIGHT):
        raise RuntimeError(f"Not a Mac image: size {width}x{height} is out of range")
    img = Image.new("1", (width, height), 1)

    if packbits:
        stride = width // 8
        raw = bytearray()
        i = 4
        while i < len(data) and len(raw) < stride * height:
            h = data[i] - 256 if data[i] > 127 else data[i]
            i += 1
            if h >= 0:
                raw += data[i:i+h+1]
                i += h + 1
            elif h != -128 and i < len(data):
                raw += bytes([data[i]]) * (1 - h)
                i += 1
        for y in range(height):
            for x in range(width):
                k = y * stride + x // 8
                if k < len(raw) and (raw[k] >> (7 - x % 8)) & 1:
                    img.putpixel((x, y), 0)
        return img

    rotated = data[5] != 0
    bm = data[6:0x16]
    bitmaps = bm[8:16] + bm[0:8]
    nibbles = [v for b in data[0x16:] for v in (b >> 4, b & 15)]
    x = y = 0
    n = 0
    while n < len(nibbles) - 1:
        nib = nibbles[n]
        pattern = bitmaps[nib]
        run = 1
        if nib < 8:
            n += 1
            run = nibbles[n]
        if nib in (0, 8) and n < len(nibbles) - 2:
            pattern = (nibbles[n+1] << 4) | nibbles[n+2]
            n += 2
        n += 1
        for _ in range(run):
            for b in range(7, -1, -1):
                if 0 <= x < width and 0 <= y < height and (pattern >> b) & 1:
                    img.putpixel((x, y), 0)
                if rotated:
                    y += 1
                    if y >= height:
                        y = 0
                        x += 1
                else:
                    x += 1
                    if x >= width:
                        x = 0
                        y += 1
    return img

PORTS = ["ibm", "apple", "atari", "atarinew", "c64", "mac", "macpb", "msx"]

PATCH_SQUARE, PATCH_SAW, PATCH_TRIANGLE, PATCH_NOISE, PATCH_DOUBLE = 80, 81, 82, 126, 87

class Note(NamedTuple):
    pos: int
    byte: int
    channel: int
    note: int       # MIDI note, 0 if none
    length: int     # in 1/32 note units
    patch: int

def sound_decode(file:Path, port:str="ibm") -> tuple[int, list[Note]]:
    """
    Decode a sound file.
    Returns the beat length (ms) and the list of Notes.
    """
    if port not in PORTS:
        raise ValueError(f"Unknown port {port}")
    
    if port == "msx":
        raise ValueError(f"MSX ports not yet supported")
    
    extra = {"apple": 3, "c64": 2}.get(port, 0)
    time_off, lens_off, note_off = 0x02 + extra, 0x0a + extra, 0x1a + extra
    
    # `alt_seq` selects the alternate channel sequence used by Amber and Perry on Atari ST.
    alt_seq = port == "atarinew"
    
    data = file.read_bytes()
    beat_len = 128
    lengths:list[int] = []
    notes:list[Note] = []
    control = key_chg = dbl = new_ch = new_ch_alt = pitch = False
    midi = channel = num_ctrl = 0

    def next_channel() -> int:
        c = channel + 1
        if c == 10:     # skip percussion channel (shouldn't be necessary; max channels should be 4)
            c += 1
        return min(c, 16)

    for i, b in enumerate(data):
        patch = 0
        rest = False
        if i == time_off:
            beat_len = b * 0x10
            continue
        if lens_off <= i < note_off:
            lengths.append(b)
            continue
        if i < note_off:
            continue

        length = 0
        n1, n2 = b >> 4, b & 0xf

        if not control and b == 0x50:
            new_ch, new_ch_alt = True, alt_seq
            key_chg, control, num_ctrl = False, True, 1
            channel = next_channel()
        elif alt_seq and not control and b == 0x60:
            new_ch = new_ch_alt = True
            key_chg, control, num_ctrl = False, True, 1
            channel = next_channel()
        elif not control and b == 0x80:
            new_ch, control, num_ctrl = True, False, 0
        elif not new_ch and not key_chg and b == 0x00:
            num_ctrl, key_chg, control = 0, True, True
        elif new_ch_alt and num_ctrl < 9:
            if b in (0x00, 0x60, 0x38):
                continue
            patch = {0x0d: PATCH_SQUARE, 0x0e: PATCH_SAW, 0x0f: PATCH_TRIANGLE, 0x10: PATCH_NOISE}.get(b, 0)
            num_ctrl = 6
            new_ch_alt = False
        elif new_ch and not new_ch_alt and num_ctrl == 2:
            dbl = b == 0x0f
            if dbl:
                patch = PATCH_DOUBLE
            num_ctrl += 1
        elif new_ch and not new_ch_alt and num_ctrl == 3:
            if not dbl:
                patch = {0x10: PATCH_TRIANGLE, 0x20: PATCH_SAW, 0x40: PATCH_SQUARE, 0x80: PATCH_NOISE}.get(b, 0)
            num_ctrl += 1
        elif new_ch and num_ctrl > 5:
            num_ctrl += 1
            if b >= 0xA3:       # absolute pitch
                new_ch = new_ch_alt = control = False
                pitch = True
                midi = b - 0xA3 + 12
            elif n1 == 0x8 and n2 != 0 and n2 < len(lengths):
                rest = True
                length = lengths[n2]
            elif b == 0x00:
                pass
            else:
                new_ch = new_ch_alt = control = False
                num_ctrl = 0
        elif new_ch and not new_ch_alt and (num_ctrl < 2 or num_ctrl > 3):
            num_ctrl += 1
        elif key_chg:
            new_ch = new_ch_alt = False
            pitch = True
            num_ctrl = 0
            key_chg = control = False
            if b in (0x00, 0x80):
                pass
            elif n1 & 8 == 0:
                midi += b
            else:
                midi -= 0x100 - b
        else:
            new_ch = new_ch_alt = key_chg = control = False
            if not pitch:
                if n1 == 0x8:
                    if n2 == 0:
                        control = True
                        num_ctrl += 1
                    else:
                        rest = True
                elif n1 & 8 == 0:
                    midi += n1
                else:
                    midi -= 0x10 - n1
            if pitch:
                length = b
            elif 0 < n2 < len(lengths):
                length = lengths[n2]
            pitch = False

        midi = max(0, min(127, midi))
        if pitch:
            notes.append(Note(i, b, channel, midi, 0, 0))
        elif key_chg:
            notes.append(Note(i, b, channel, 0, 0, 0))
        elif rest:
            notes.append(Note(i, b, channel, 0, length, 0))
        elif new_ch:
            notes.append(Note(i, b, channel, 0, 0, patch))
        elif control:
            notes.append(Note(i, b, channel, 0, 0, 0))
        else:
            notes.append(Note(i, b, channel, midi, length, 0))

    return beat_len, notes

def to_midi(beat_len:int, notes:Sequence[Note]) -> bytes:
    """ Convert decoded notes to a Standard MIDI File (one track per channel). """
    if beat_len <= 0:
        raise RuntimeError("Invalid beat length")

    def vlq(v:int) -> bytes:
        out = [v & 0x7f]
        v >>= 7
        while v:
            out.append((v & 0x7f) | 0x80)
            v >>= 7
        return bytes(reversed(out))

    tracks:list[bytearray] = []
    cur:Optional[bytearray] = None
    ch = time = last = 0

    def add(t:int, ev:bytes) -> None:
        nonlocal last
        assert cur is not None
        cur.extend(vlq(t - last) + ev)
        last = t

    for n in notes:
        if n.channel != ch:
            if cur is not None:
                add(time, b"\xff\x2f\x00")
                cur = None
            ch = n.channel
            if ch == 0:
                continue
            cur = bytearray()
            tracks.append(cur)
            time = last = 0
        if cur is None:
            continue
        status = ch - 1
        if n.patch:
            add(time, bytes([0xc0 | status, n.patch]))
        if n.length > 0:
            dur = round(n.length * beat_len)
            if n.note:
                add(time, bytes([0x90 | status, n.note, 127]))
                add(time + dur, bytes([0x80 | status, n.note, 0]))
            time += dur
    if cur is not None:
        add(time, b"\xff\x2f\x00")

    out = b"MThd" + struct.pack(">IHHH", 6, 0 if len(tracks) <= 1 else 1, len(tracks), 480)
    for t in tracks:
        out += b"MTrk" + struct.pack(">I", len(t)) + bytes(t)
    return out

def sound(file:Path, port:str="ibm") -> tuple[int, list[Note]]:
    """ Decode a sound file; returns beat length (ms) and notes. """
    return sound_decode(file, port)

def sound_save(snd:tuple[int, list[Note]], filename:Path, port:str="ibm") -> None:
    """ Write the result of sound() as a MIDI file. """
    beat_len, notes = snd
    Path(filename).write_bytes(to_midi(beat_len, notes))

GAMES = ["AMZ", "DGW", "F451", "AMB", "PMN", "RDV", "TRI", "WOZ"]

# Non-media files, as in Program.cs's ScreenMediaFiles()/addlStrFiles
_ADDL_STR_FILES = {"0", "1", "A", "B", "C", "DIR", "NEWDATA", "SAVED", "TRILL", "VOLT"}
_NOT_MEDIA = {
    "apple": {"IO", "PARAM", "STARTUP", "ENGINE_RO", "LIGHTTXT", "HELLO", "V", "WOODSHED"},
    "c64": {"KERN_C64", "STAGE2", "9 PRINCESS AMBER", "BRANDFEN", "BRANDFIG", "CARDPIX", "JUL_LIB", "JULIANFE",
            "RANDENTER", "AMAZON", "DISK", "FAHRENHEIT 451", "PERRY MASON", "REND.WITH RAMA", "TREASURE ISLAND",
            "WIZARD OF OZ"},
    "ibm": {"CARDPIX", "8", "CAVERN2"},
    "mac": {"DUMMY1", "PARAM"},
}

def is_media(file:Path, port:str, snd:bool, game:Optional[str]=None) -> bool:
    """
    Guess whether a file is a picture (snd=False) or sound (snd=True) file for the port.
    Adapted from GetMediaFileList()/ScreenMediaFiles() in Program.cs; there can be false positives.
    `game` is the game abbreviation (see GAMES); if None, all games are considered.
    """
    port = base_port(port)
    name = file.name.upper()
    ext = file.suffix.upper()
    stem = file.stem.upper() if ext else name
    abbrevs = [game.upper()] if game else GAMES

    # Extension-based rules
    if port == "ibm" and (ext in (".IB", ".JR")):
        return snd
    if port == "atari" and ext in (".GST", ".MST"):
        return snd == (ext == ".MST")
    if port == "msx":
        if ext == ".MUS":
            return snd
        if ext == ".DIB":
            return not snd
        # MSX pictures are <prefix><digit> with no extension, e.g. P1, D12
        if not ext and name.startswith("MUS"):
            return snd
        if not ext and len(name) > 1 and name[0] in "PD" and name[1].isdigit():
            return not snd
        return False
    if ext:
        return False

    if name in _ADDL_STR_FILES or name in abbrevs or name in _NOT_MEDIA.get(port, set()):
        return False
    if port == "apple" and name.startswith("TWOZ0"):
        return False
    if port == "ibm" and (name.startswith("R_DECK") or (name.startswith("CEL") and name.endswith("Q"))):
        return False

    if "AMB" in abbrevs:
        if name in ("AMBGLOB", "AMBINIT"):
            return False
        if name == "AMBER":
            return not snd
    if "F451" in abbrevs and name.startswith("F4") and len(name) > 5:
        return snd
    if "WOZ" in abbrevs and (name.startswith("WM") or name.startswith("TRIOP")):
        return snd
    if name in ("TRILLIUM", "TELARIUM", "WINDHAM"):
        return snd
    if any(name.startswith(a) for a in abbrevs):
        return snd
    return not snd

def room_path(folder:Path, port:str, game:str) -> Path:
    """ Path of the room directory file, as in GetRoomPath() in Program.cs. """
    port = {"macpb": "mac", "atarinew": "atari"}.get(port, port)
    if port == "atari":
        return folder / ("DIR" if game == "F451" else f"{game}.DST")
    if game in ("AMB", "PMN"):
        ext = {"apple": ".DAP", "c64": ".DC6", "ibm": ".DIB"}.get(port)
        if ext:
            return folder / (game + ext)
    return folder / "DIR"

def rooms(folder:Path, port:str, game:Optional[str]=None) -> dict[int, tuple[str, str]]:
    """
    Read room list (number -> (disk, room name)) from the room directory file(s) in `folder`,
    as in GetRooms() in Program.cs.  Entries are "<disk>:<roomname>" lines ended by 0x1A.
    Special rooms (e.g., global/setup files) are numbered from 0x80.  MSX isn't supported,
    since its room list is inside the executable.  If `game` is None, all games are tried.
    """
    port = base_port(port)
    result:dict[int, tuple[str, str]] = {}
    if port == "msx":
        return result
    special = {"AMB": {"ambopen", "ambglob", "defaults"}, "PMN": {"find_per", "gmsetup"},
               "WOZ": {"demo", "globals", "flavor", "examine"}}
    for g in ([game.upper()] if game else GAMES):
        for base in (folder, folder / g):
            path = room_path(base, port, g)
            if not path.is_file():
                continue
            data = path.read_bytes()
            if port == "apple":
                data = data[3:]
            elif port == "c64":
                data = data[2:]
            i, j = len(result), 0x80
            for room in data.split(b"\r\n"):
                if not room or room[0] == 0x1A:
                    break
                s = room.decode("ascii", errors="replace")
                if len(s) <= 2:
                    continue
                disk, name = s[0], s[2:]
                if name in special.get(g, ()):
                    while j in result: j += 1
                    result[j] = (disk, name)
                else:
                    while i in result: i += 1
                    result[i] = (disk, name)
            break
    return result

def infer_game(folder:Path) -> Optional[str]:
    """
    Infer the game abbreviation from the contents of a folder: a file named after the game
    (e.g., "AMB" or "AMB.V"), or, for Atari ST, a subfolder named after the game.
    Returns None if there isn't exactly one match.
    """
    try:
        entries = {e.name.upper(): e for e in folder.iterdir()}
    except OSError:
        return None
    found = [g for g in GAMES
             if (g in entries and (entries[g].is_file() or entries[g].is_dir()))
             or any(n.startswith(g + ".") and e.is_file() for n, e in entries.items())]
    return found[0] if len(found) == 1 else None

def base_port(port:str) -> str:
    """ Normalize port variants (macpb, atarinew) and C# abbreviations (AII, AST, ...) to a base port name. """
    p = port.lower()
    p = {"aii": "apple", "ast": "atari", "ibm": "ibm", "msx": "msx"}.get(p, p)
    return {"macpb": "mac", "atarinew": "atari"}.get(p, p)

def pds_list(file:Path, port:str) -> list[tuple[str, int, int]]:
    """
    Read the directory of a PDS container file, as in OpenPds() in Program.cs.
    Returns (name, begin, end) for each contained file, with end being inclusive.
    """
    port = base_port(port)
    data = file.read_bytes()
    eof = len(data) - 1

    def name_at(pos:int, size:int) -> str:
        name = ""
        for k, b in enumerate(data[pos:pos+size]):
            if k > 0 and b in (0, 0x20):
                break
            name += chr(b)
        return name

    files:list[tuple[str, int, int]] = []
    if port == "mac":
        # Header is the first file address (as 2 bytes, repeated), then 12-byte entries: name[8], ???, length[2]
        first = (data[0] << 8) | data[1]
        count = (first - 8 - 2) // 12
        begin = first
        for n in range(count):
            e = 10 + n * 12
            length = (data[e+10] << 8) | data[e+11]
            end = min(begin + length - 1, eof)
            files.append((name_at(e, 8), begin, end))
            begin = end + 1
        return files

    off = 3 if port == "apple" else 0   # Apple II has a 3-byte prefix
    count = data[off]
    entries = []
    for n in range(count + 1):          # last entry is the end of the final file
        e = off + 2 + n * 18
        addr = min(data[e+14] | (data[e+15] << 8) | (data[e+16] << 16), eof + 1)
        entries.append((name_at(e, 12), addr))
    for (name, begin), (_, nxt) in zip(entries, entries[1:]):
        # Apple II file regions overlap the next file by 3 bytes
        end = min(nxt + 2, eof) if port == "apple" else nxt - 1
        files.append((name, begin, end))
    return files

def pds_extract(file:Path, port:str, outdir:Path) -> list[Path]:
    """ Extract all files in a PDS container into `outdir`; returns the paths written. """
    data = file.read_bytes()
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, begin, end in pds_list(file, port):
        safe = "".join(c if c.isalnum() or c in "._- " else "_" for c in name).strip() or "unnamed"
        out = outdir / safe
        out.write_bytes(data[begin:end+1])
        written.append(out)
    return written

def pds_files(folder:Path, port:str) -> list[Path]:
    """ Find PDS container files in a game folder (GRAPHPDS*/MUSICPDS* on Apple II/Atari ST, *.pds on Mac). """
    port = {"macpb": "mac", "atarinew": "atari"}.get(port, port)
    if port == "mac":
        pats = ["*.pds"]
    elif port in ("apple", "atari"):
        pats = ["GRAPHPDS*", "MUSICPDS*"]
    else:
        return []
    return sorted(f for p in pats for f in folder.glob(p) if f.is_file() and f.name.lower() != "names.pds")

def media_files(pattern:Path, port:str, snd:bool, game:Optional[str]=None) -> list[Path]:
    """ Expand a wildcard path, keeping only files that look like picture or sound files (not rooms).
    If `game` isn't given, it's inferred from the path when possible. """
    if pattern.is_dir():
        pattern = pattern / "*"
    game = game or infer_game(pattern.parent)
    names = {n.upper() for _, n in rooms(pattern.parent, port, game).values()}
    return sorted(f for f in pattern.parent.glob(pattern.name)
                  if f.is_file() and f.name.upper() not in names and is_media(f, port, snd, game))


def image(file:Path, port:str="ibm") -> Image.Image:
    """ Decode an image file for the given port (see PORTS) into a PIL image. """
    match port:
        case "ibm": return image_ibm(file)
        case "apple": return image_apple(file)
        case "atari": return image_atari(file)
        case "atarinew": return image_atari(file) # atarinew is for sound files, but allow it here
        case "c64": return image_c64(file)
        case "mac": return image_mac(file)
        case "macpb": return image_mac(file, packbits=True)
        case "msx": raise ValueError("MSX ports not yet supported")
    raise ValueError(f"Unknown port {port}")

def image_save(img:Image.Image, filename:Path, port:str="ibm", scale:int=1, keepaspect:bool=False):
    # Scale up and correct aspect ratio
    correction:float=1.0

    match port:
        case "ibm": correction = 5 / 6      # IBM CGA: ~0.83
        case "apple": correction = 64 / 35  # Apple II HIRES: ~1.83 (32:35 x2)
        case "atari": correction = 10 / 6   # Atari ST Low Resolution: ~1.67 (5:6 x2)
        case "atarinew": correction = 10 / 6 # atarinew is for sound files, but allow it here
        case "c64": correction = 3 / 2      # Commodore 64 Multicolor: NTSC=1.5; PAL 118:63=~1.87
        case "mac": correction = 1.0        # Mac: square pixels
        case "macpb": correction = 1.0      # Mac: square pixels
        case "msx": correction = 7 / 5      # ??? MSX2: PAL=1.4; NTSC=8:7 ~1.143

    if keepaspect:
        width = img.size[0] * scale
    else:
        width = int(img.size[0] * scale * correction)
    height:int=img.size[1] * scale

    print(f"Dimensions: {img.size[0]}x{img.size[1]}")
    if not keepaspect:
        print(f"Aspect correction for {port}: {correction}")
    if scale > 1:
        print(f"After scaling: {width}x{height}")

    img.resize((width, height), Image.Resampling.NEAREST).save(filename)
