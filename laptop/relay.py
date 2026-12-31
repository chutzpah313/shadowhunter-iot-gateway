"""Carries the ESP32's encrypted traffic from the laptop hotspot to the gateway VM.

The VM is on a private network that WiFi devices cannot reach. This passes the bytes on
without opening them. TLS runs from the ESP32 to the broker, so the relay cannot read or
change a message and holds no keys.

Run:  python relay.py
"""
import argparse
import asyncio
import time

p = argparse.ArgumentParser()
p.add_argument("--listen", default="192.0.2.10", help="laptop address on the hotspot")
p.add_argument("--gateway", default="192.0.2.10")
a = p.parse_args()

# laptop port: gateway port. Windows already uses 8883 on this laptop.
PORTS = {18883: 8883, 18443: 8443}      # readings to the broker, signed updates from the gateway


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


async def pump(reader, writer):
    try:
        while data := await reader.read(4096):
            writer.write(data)
            await writer.drain()
        writer.write_eof()          # this side is done, the other may still be sending
    except OSError:
        writer.close()


async def handle(reader, writer, port):
    who = writer.get_extra_info("peername")[0]
    if who == a.listen:              # our own health check
        writer.close()
        return
    try:
        up_reader, up_writer = await asyncio.wait_for(asyncio.open_connection(a.gateway, port), 5)
    except (OSError, asyncio.TimeoutError):
        say(f"{who} wants to connect but the gateway VM does not answer. Is it running?")
        writer.close()
        return
    if port == 8883:                 # the update check comes every few seconds, so it is not printed
        say(f"{who} connected to the gateway")
    await asyncio.gather(pump(reader, up_writer), pump(up_reader, writer))
    up_writer.close()
    writer.close()
    if port == 8883:
        say(f"{who} disconnected")


async def listening(listen_port):
    """The listener dies silently when the hotspot drops, so test it from this laptop."""
    try:
        _, w = await asyncio.wait_for(asyncio.open_connection(a.listen, listen_port, local_addr=(a.listen, 0)), 3)
        w.close()
        return True
    except (OSError, asyncio.TimeoutError):
        return False


async def forward(listen_port, port):
    waiting = False
    while True:
        try:
            server = await asyncio.start_server(lambda r, w: handle(r, w, port), a.listen, listen_port)
        except OSError as e:
            if not waiting:
                say(f"Waiting for {a.listen}. Check that the hotspot is on. ({e.strerror or e})")
                waiting = True
            await asyncio.sleep(2)
            continue
        waiting = False
        say(f"Relay ready: {a.listen}:{listen_port} to {a.gateway}:{port}")
        while await listening(listen_port):
            await asyncio.sleep(5)
        say("The hotspot dropped. Starting again.")
        server.close()
        await asyncio.sleep(1)


async def main():
    await asyncio.gather(*(forward(x, y) for x, y in PORTS.items()))


try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass
