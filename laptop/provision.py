"""Set up the ESP32 over USB.

  python provision.py status             show what the board has
  python provision.py csr sensor01.csr   save the board's certificate request
  python provision.py certs ca.crt sensor01.crt
  python provision.py wifi               asks for the hotspot name and password
  python provision.py gateway 192.0.2.20    laptop address on a phone hotspot ("auto" for the laptop's own)
  python provision.py attack fake|topic|flood
  python provision.py watch              show the board's messages
"""
import getpass
import subprocess
import sys
import time

import serial
import serial.tools.list_ports

USB = {0x1A86, 0x10C4, 0x0403, 0x303A}


def open_board():
    ports = [x for x in serial.tools.list_ports.comports() if x.vid in USB]
    ports.sort(key=lambda x: x.vid == 0x303A)      # prefer the COM/UART socket
    if not ports:
        sys.exit("No ESP32 found. Plug it in with a USB data cable.")
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = ports[0].device, 115200, 0.3
    s.dtr = s.rts = False                          # do not reset the board
    try:
        s.open()
    except serial.SerialException:
        sys.exit(f"{s.port} is in use by another window. Close it and try again.")
    time.sleep(0.3)
    s.reset_input_buffer()
    return s


def send(s, text):
    s.write((text + "\n").encode())


def wait(s, starts, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        line = s.readline().decode(errors="ignore").strip()
        if line.startswith("ERR"):
            sys.exit("Board says: " + line[4:])
        if line.startswith(starts):
            return line
    sys.exit("The board did not answer. Is the SHADOWHUNTER firmware on it?")


def put(s, what, file):
    text = open(file, encoding="ascii").read()
    begin = text.index("-----BEGIN CERTIFICATE-----")   # openssl may write a description first
    send(s, "put " + what)
    wait(s, "READY")
    for line in text[begin:].strip().splitlines():
        send(s, line)
        time.sleep(0.01)
    send(s, ".")
    print(wait(s, "OK"))


def current_wifi():
    """Name of the WiFi this laptop is on, so nobody has to type it."""
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
         "(Get-NetConnectionProfile -InterfaceAlias Wi-Fi -ErrorAction SilentlyContinue).Name"],
        capture_output=True).stdout
    return out.decode("utf-8", "ignore").strip()


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    s = open_board()
    cmd = args[0]
    if cmd == "status":
        send(s, "status")
        print(wait(s, "STATUS"))
    elif cmd == "csr":
        send(s, "csr")
        wait(s, "CSR", 20)
        lines = []
        while (line := s.readline().decode().strip()) != "END":
            if line:
                lines.append(line)
        open(args[1], "w", newline="\n").write("\n".join(lines) + "\n")
        print("Saved", args[1])
    elif cmd == "certs":
        put(s, "ca", args[1])
        put(s, "cert", args[2])
        send(s, "reboot")
    elif cmd == "wifi":
        found = current_wifi()
        name = input(f"Hotspot name [{found}]: ").strip("\r\n") or found
        password = getpass.getpass("Hotspot password (hidden): ")
        if len(password) < 8 or not password.isprintable():
            sys.exit("That password did not come through correctly. Type it by hand instead of pasting it.")
        send(s, f"wifi\t{name}\t{password}")
        print(wait(s, "OK"))
        if name != found:                          # the laptop's own hotspot: the gateway is the laptop itself
            send(s, "gw\t")
            wait(s, "OK")
        send(s, "reboot")
        print("Joining the hotspot. This can take 40 seconds.")
        end = time.time() + 45
        while time.time() < end:
            line = s.readline().decode(errors="ignore").strip()
            if line.startswith("WiFi"):
                print(" ", line)
            if line.startswith("WiFi connected"):
                sys.exit("SUCCESS. The board is on the hotspot.")
        sys.exit("NOT CONNECTED. Check the password and that the hotspot screen is open.")
    elif cmd == "gateway":
        send(s, "gw\t" + ("" if args[1] == "auto" else args[1]))
        print(wait(s, "OK"))
        send(s, "reboot")
    elif cmd == "attack":
        send(s, "attack " + args[1])
        print(wait(s, "ATTACK"))
    elif cmd == "watch":
        while True:
            line = s.readline().decode(errors="ignore").rstrip()
            if line:
                print(time.strftime("%H:%M:%S"), line, flush=True)
    else:
        sys.exit(__doc__)


try:
    main()
except KeyboardInterrupt:
    pass
