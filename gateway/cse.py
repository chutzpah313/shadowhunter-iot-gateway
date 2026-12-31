"""One request to Mobius through the TLS front door, using a client certificate."""
import http.client
import json
import os
import ssl
import uuid

HOST, PORT = "gw.grp9.lab", 8443
PKI = os.path.expanduser("~/pki")


def request(cert, origin, method, path, body=None, ty=None):
    """Returns (HTTP status, oneM2M result code or None, parsed body)."""
    ctx = ssl.create_default_context(cafile=f"{PKI}/ca.crt")
    if cert:
        ctx.load_cert_chain(f"{PKI}/{cert}.crt", f"{PKI}/{cert}.key")
    headers = {"X-M2M-Origin": origin, "X-M2M-RI": uuid.uuid4().hex, "X-M2M-RVI": "3",
               "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json" + (f";ty={ty}" if ty else "")
    c = http.client.HTTPSConnection(HOST, PORT, context=ctx, timeout=8)
    try:
        c.request(method, path, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        raw = r.read()
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        return r.status, r.getheader("X-M2M-RSC"), data
    finally:
        c.close()
