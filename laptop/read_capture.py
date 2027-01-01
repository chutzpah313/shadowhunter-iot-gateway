"""Shows what someone sniffing the network can read.   python read_capture.py OLD_PLAIN.pcap NEW_TLS.pcap"""
import re
import struct
import sys
from collections import Counter


def packets(path):
    d = open(path, "rb").read()
    e = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">", b"\x4d\x3c\xb2\xa1": "<", b"\xa1\xb2\x3c\x4d": ">"}[d[:4]]
    link, at = struct.unpack(e + "I", d[20:24])[0], 24
    while at + 16 <= len(d):
        size = struct.unpack(e + "I", d[at + 8:at + 12])[0]
        yield link, d[at + 16:at + 16 + size]
        at += 16 + size


def payload(link, p):
    p = p[{1: 14, 113: 16, 276: 20, 0: 4}[link]:]
    if len(p) < 40 or p[0] >> 4 != 4 or p[9] != 6:
        return None
    t = p[(p[0] & 15) * 4:struct.unpack(">H", p[2:4])[0]]
    return struct.unpack(">HH", t[:4]), t[(t[12] >> 4) * 4:]


KINDS = {20: "ChangeCipherSpec", 21: "Alert", 22: "Handshake", 23: "Application Data (encrypted)"}
for path in sys.argv[1:]:
    parts = [x for x in (payload(*p) for p in packets(path)) if x and x[1]]
    raw = b"".join(x[1] for x in parts)
    ports = Counter(min(x[0]) for x in parts)
    print(f"== {path.replace(chr(92), '/').split('/')[-1]}: {len(parts)} packets with data, server port {ports.most_common(1)[0][0]}")
    found = re.findall(rb"campus/[ -~]{10,130}", raw)
    print(f"topics or readings that can be read: {len(found)}")
    for x in found[:2]:
        print("   ", x.decode())
    records = Counter(KINDS[x[1][0]] for x in parts if x[1][0] in KINDS and x[1][1:2] == b"\x03")
    if records:
        print("TLS records:", ", ".join(f"{n} {k}" for k, n in records.items()))
        big = next((x[1] for x in parts if x[1][0] == 23 and len(x[1]) > 100), None)
        if big:
            print("one message as seen on the network:")
            for i in range(0, 96, 16):
                b = big[i:i + 16]
                print(f"    {i:04x}  {b.hex(' '):<48} {''.join(chr(c) if 32 <= c < 127 else '.' for c in b)}")
    print()
