"""Signed settings for the simulated sensor (Lab 3, Part E). Only the public key is on the device.

A file is used only if the vendor's signature is right, the version is newer and the values are sensible.
"""
import json
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "node_config")                 # kept on the device, survives a restart
START = {"version": 2, "interval_s": 5, "temp_alarm": 35}  # what the device was made with


def current(store=STORE):
    try:
        with open(os.path.join(store, "config.json"), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return dict(START)


def apply_update(folder, store=STORE, public_key=os.path.join(HERE, "update_key.pub")):
    """Checks config.json and config.sig in folder. Returns (accepted, what happened)."""
    with open(public_key, "rb") as f:
        key = serialization.load_pem_public_key(f.read())
    with open(os.path.join(folder, "config.json"), "rb") as f:
        data = f.read(4096)
    with open(os.path.join(folder, "config.sig"), "rb") as f:
        signature = f.read(256)
    try:
        key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False, "refused: the signature is not valid"
    new, old = json.loads(data), current(store)
    if new["version"] <= old["version"]:
        return False, f"refused: rollback, version {new['version']} is not newer than {old['version']}"
    if not 1 <= new["interval_s"] <= 60:
        return False, "refused: the interval is out of range"
    os.makedirs(store, exist_ok=True)
    part = os.path.join(store, "config.part")
    with open(part, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(part, os.path.join(store, "config.json"))   # all or nothing, even if the power goes
    return True, f"applied version {new['version']}, was {old['version']}"
