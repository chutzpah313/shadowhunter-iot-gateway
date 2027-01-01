"""Shows Grafana and Node-RED inside the dashboard without changing the VM.

Each tool gets a port on 127.0.0.1, so only this laptop can open it. Everything is passed on as it is,
and you still sign in to Grafana and Node-RED yourself. One thing changes: Grafana forbids every page
from framing it. Here that becomes "only the dashboard on this laptop may frame it".
A tool can also get a small script added to its first page. Node-RED uses that to open the tab that holds
the flow, because it otherwise starts on its empty "Flow 1". The script only switches tabs and saves nothing.
"""
import socket
import threading

LIMIT = 65536

# opens the Node-RED tab with the most nodes, once, after sign-in
OPEN_FLOW = b"""<script>(function(){var n=0,t=setInterval(function(){try{
if(++n>1200)return clearInterval(t);var best=null,most=1;
RED.nodes.eachWorkspace(function(w){var c=RED.nodes.filterNodes({z:w.id}).length;if(c>most){most=c;best=w.id}});
if(best&&RED.workspaces.active()){clearInterval(t);if(RED.workspaces.active()!==best)RED.workspaces.show(best)}
}catch(e){}},500)})()</script>"""


def read_head(sock):
    data = b""
    while b"\r\n\r\n" not in data:
        part = sock.recv(8192)
        if not part or len(data) > LIMIT:
            return None, b""
        data += part
    head, rest = data.split(b"\r\n\r\n", 1)
    return head.split(b"\r\n"), rest


def field(lines, name):
    for line in lines[1:]:
        key, _, value = line.partition(b":")
        if key.strip().lower() == name:
            return value.strip()
    return b""


def without(lines, *names):
    return [lines[0]] + [x for x in lines[1:] if x.partition(b":")[0].strip().lower() not in names]


def pump(src, dst):
    try:
        while data := src.recv(LIMIT):
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def answer(sock, code, text):
    sock.sendall(f"HTTP/1.1 {code}\r\nContent-Type: text/plain\r\nContent-Length: {len(text)}\r\nConnection: close\r\n\r\n{text}".encode())


def add_script(server, lines, rest, script):
    """Reads the whole page and puts the script at its end."""
    while part := server.recv(LIMIT):
        rest += part
        if len(rest) > 4_000_000:
            break
    at = rest.rfind(b"</body>")
    if at >= 0:
        rest = rest[:at] + script + rest[at:]
    lines = without(lines, b"content-length", b"etag", b"last-modified", b"cache-control")
    return lines + [b"Cache-Control: no-store", b"Content-Length: " + str(len(rest)).encode()], rest


def handle(client, target, port, frame_from, script):
    server = None
    try:
        client.settimeout(30)
        lines, rest = read_head(client)
        if not lines:
            return
        # refuse other names, so a website cannot point its own name at this port
        if field(lines, b"host") not in (f"127.0.0.1:{port}".encode(), f"localhost:{port}".encode()):
            return answer(client, "403 Forbidden", "Open this through the dashboard.")
        try:
            server = socket.create_connection(target, timeout=5)
        except OSError:
            return answer(client, "502 Bad Gateway", "The gateway VM does not answer.")
        socket_upgrade = field(lines, b"upgrade").lower() == b"websocket"
        if not socket_upgrade:                  # one request per connection keeps this simple
            lines = without(lines, b"connection", b"keep-alive") + [b"Connection: close"]
        first_page = script and lines[0].startswith((b"GET / ", b"GET /? "))
        if first_page:                          # plain and complete, so the script can be added
            lines = without(lines, b"accept-encoding", b"if-none-match", b"if-modified-since")
        server.sendall(b"\r\n".join(lines) + b"\r\n\r\n" + rest)
        client.settimeout(None)
        server.settimeout(None)
        up = threading.Thread(target=pump, args=(client, server), daemon=True)
        up.start()
        lines, rest = read_head(server)
        if not lines:
            return
        lines = without(lines, b"x-frame-options") + [b"Content-Security-Policy: frame-ancestors " + frame_from.encode()]
        if first_page and b" 200" in lines[0] and not field(lines, b"transfer-encoding"):
            lines, rest = add_script(server, lines, rest, script)
        client.sendall(b"\r\n".join(lines) + b"\r\n\r\n" + rest)
        pump(server, client)
    except OSError:
        pass
    finally:
        for s in (client, server):
            if s:
                s.close()


def serve(port, target, frame_from, script=b""):
    """Starts one tool in the background. Raises OSError when the port is taken."""
    listener = socket.create_server(("127.0.0.1", port), backlog=64)

    def loop():
        while True:
            try:
                client, _ = listener.accept()
            except OSError:
                return
            threading.Thread(target=handle, args=(client, target, port, frame_from, script), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return listener
