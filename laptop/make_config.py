"""Signs settings for the simulated sensor (Lab 3, Part E).   python make_config.py [VERSION]

Makes four offers in gateway/config_updates. The signing key never leaves the user's home folder.
  valid      genuine                                      accepted
  fake       signed with an attacker's own key            refused
  changed    genuine signature, 35 edited to 95 later     refused
  old        genuine, but version 1                       refused
"""
import json
import os
import subprocess
import sys
import tempfile

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gateway")
KEY = os.path.expanduser("~/.shadowhunter/update_signing.key")
version = int(sys.argv[1]) if len(sys.argv) > 1 else 3
ssl = lambda *a, **k: subprocess.run(["openssl", *a], check=True, capture_output=True, **k).stdout


def offer(name, version, key=KEY, edit=None):
    data = json.dumps({"version": version, "interval_s": 4, "temp_alarm": 35}).encode()
    sig = ssl("dgst", "-sha256", "-sign", key, input=data)
    folder = os.path.join(OUT, "config_updates", name)
    os.makedirs(folder, exist_ok=True)
    open(os.path.join(folder, "config.json"), "wb").write(data.replace(*edit) if edit else data)
    open(os.path.join(folder, "config.sig"), "wb").write(sig)


open(os.path.join(OUT, "update_key.pub"), "wb").write(ssl("ec", "-in", KEY, "-pubout"))
offer("valid", version)
offer("changed", version, edit=(b"35", b"95"))
offer("old", 1)
with tempfile.TemporaryDirectory() as t:
    bad = os.path.join(t, "attacker.key")
    ssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", bad)
    offer("fake", 99, key=bad)
print("Signed offers are in gateway/config_updates")
