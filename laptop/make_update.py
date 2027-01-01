"""Builds and signs firmware updates.   python make_update.py REAL_BIN REAL_VERSION NEXT_BIN NEXT_VERSION

Makes four offers in gateway/updates_ready for the demo:
  real     genuine update                        the board installs it
  fake     signed with an attacker's own key     refused
  changed  genuine signature, file edited later  refused
  old      genuine, but an older version         refused
The signing key stays in the user's home folder, never in the project or on the gateway.
"""
import hashlib
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "gateway", "updates_ready")
KEY = os.path.expanduser("~/.shadowhunter/update_signing.key")


def offer(name, version, data, key=KEY, send=None):
    body = f"version={version}\nsize={len(data)}\nsha256={hashlib.sha256(data).hexdigest()}\n".encode()
    sig = subprocess.run(["openssl", "dgst", "-sha256", "-sign", key], input=body, capture_output=True, check=True).stdout
    folder = os.path.join(OUT, name)
    os.makedirs(folder, exist_ok=True)
    open(os.path.join(folder, "manifest.txt"), "wb").write(sig.hex().encode() + b"\n" + body)
    open(os.path.join(folder, "firmware.bin"), "wb").write(send or data)
    print(f"{name}: version {version}, {len(data)} bytes")


real, nxt = open(sys.argv[1], "rb").read(), open(sys.argv[3], "rb").read()
version, next_version = int(sys.argv[2]), int(sys.argv[4])
offer("real", version, real)
offer("old", 1, real)
edited = bytearray(nxt)
edited[len(edited) // 2] ^= 0xFF
offer("changed", next_version, nxt, send=bytes(edited))
with tempfile.TemporaryDirectory() as t:
    bad = os.path.join(t, "attacker.key")
    subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", bad], check=True)
    offer("fake", 99, nxt, key=bad)
