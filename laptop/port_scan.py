"""Which TCP ports of our own gateway VM answer from the laptop.   python port_scan.py"""
import socket
from concurrent.futures import ThreadPoolExecutor

HOST = "192.0.2.10"        # our own testbed only


def check(port):
    with socket.socket() as s:
        s.settimeout(0.8)
        return port if s.connect_ex((HOST, port)) == 0 else None


with ThreadPoolExecutor(1200) as pool:
    print("Open TCP ports on", HOST, [p for p in pool.map(check, range(1, 65536)) if p])
