"""Starts the whole demo from the laptop.   python demo.py

1. finds the laptop's address on the hotspot
2. starts the services on the gateway VM
3. tells the board where the laptop is (only if it is plugged into this laptop)
4. opens the dashboard and keeps the relay running. Keep this window open.
"""
import os
import subprocess
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
VM = "192.0.2.10"
KEY = os.path.expanduser("~/.ssh/shadowhunter_vm")

ip = subprocess.run(["powershell", "-NoProfile", "-Command",
                     "(Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred -ErrorAction SilentlyContinue | "
                     "Where-Object { $_.InterfaceAlias -eq 'Wi-Fi' -or $_.IPAddress -eq '192.0.2.20' }).IPAddress"],
                    capture_output=True, text=True).stdout.split()
OWN = "192.0.2.20"              # the laptop's own Mobile hotspot
if OWN in ip:
    ip = [OWN]
if not ip:
    sys.exit("The laptop is not on WiFi. Join the hotspot first.")
print("Laptop address on the hotspot:", ip[0])

print("Starting the gateway...")
if subprocess.run(["ssh", "-i", KEY, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
                   f"labadmin@{VM}", "shadowhunter/start.sh"]).returncode:
    sys.exit("The gateway VM did not answer. Start it in VMware and try again.")

sys.stdout.flush()
subprocess.run([sys.executable, os.path.join(HERE, "provision.py"), "gateway", "auto" if ip[0] == OWN else ip[0]])
webbrowser.open("http://127.0.0.1:8091")        # dashboard/start.py
try:
    subprocess.run([sys.executable, "-u", os.path.join(HERE, "relay.py"), "--listen", ip[0]])
except KeyboardInterrupt:
    pass
