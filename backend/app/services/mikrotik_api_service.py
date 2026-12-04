"""
Pure-Python MikroTik RouterOS API client (supports RouterOS v7 REST API & v6/v7 binary API).
"""
import socket
import httpx
from typing import List, Dict, Tuple


# ── RouterOS Binary API (Port 8728) ───────────────────────────────────────────

def _encode_len(length: int) -> bytes:
    if length < 0x80:
        return length.to_bytes(1, "big")
    if length < 0x4000:
        return (length | 0x8000).to_bytes(2, "big")
    if length < 0x200000:
        return (length | 0xC00000).to_bytes(3, "big")
    if length < 0x10000000:
        return (length | 0xE0000000).to_bytes(4, "big")
    return b"\xF0" + length.to_bytes(4, "big")


def _encode_word(word: str) -> bytes:
    data = word.encode("utf-8")
    return _encode_len(len(data)) + data


def _read_len(sock: socket.socket) -> int:
    b = sock.recv(1)
    if not b:
        raise ConnectionError("Socket closed by RouterOS")
    c = b[0]
    if (c & 0x80) == 0:
        return c
    if (c & 0xC0) == 0x80:
        return ((c & 0x3F) << 8) + sock.recv(1)[0]
    if (c & 0xE0) == 0xC0:
        r = sock.recv(2)
        return ((c & 0x1F) << 16) + (r[0] << 8) + r[1]
    if (c & 0xF0) == 0xE0:
        r = sock.recv(3)
        return ((c & 0x0F) << 24) + (r[0] << 16) + (r[1] << 8) + r[2]
    return int.from_bytes(sock.recv(4), "big")


def _read_sentence(sock: socket.socket) -> List[str]:
    words = []
    while True:
        length = _read_len(sock)
        if length == 0:
            break
        buf = bytearray()
        while len(buf) < length:
            chunk = sock.recv(length - len(buf))
            if not chunk:
                raise ConnectionError("Socket closed mid-word")
            buf.extend(chunk)
        words.append(buf.decode("utf-8", errors="replace"))
    return words


def _send_sentence(sock: socket.socket, words: List[str]):
    payload = b"".join(_encode_word(w) for w in words) + b"\x00"
    sock.sendall(payload)


def _talk(sock: socket.socket, words: List[str]) -> List[Dict[str, str]]:
    _send_sentence(sock, words)
    rows = []
    while True:
        sentence = _read_sentence(sock)
        if not sentence:
            continue
        tag = sentence[0]
        if tag == "!done":
            break
        if tag in ("!trap", "!fatal"):
            attrs = dict(w[1:].split("=", 1) for w in sentence[1:] if "=" in w[1:])
            raise RuntimeError(attrs.get("message", "RouterOS API error"))
        if tag == "!re":
            row = {}
            for w in sentence[1:]:
                if w.startswith("=") and "=" in w[1:]:
                    k, v = w[1:].split("=", 1)
                    row[k] = v
            rows.append(row)
    return rows


def fetch_via_binary_api(host: str, port: int, user: str, password: str) -> Tuple[List[Dict], List[Dict]]:
    with socket.create_connection((host, port or 8728), timeout=6) as sock:
        sock.settimeout(6)
        _talk(sock, ["/login", f"=name={user}", f"=password={password}"])
        arp_raw = _talk(sock, ["/ip/arp/print"])
        dhcp_raw = _talk(sock, ["/ip/dhcp-server/lease/print"])

    arp = [
        {"ip": r.get("address", ""), "mac": r.get("mac-address", "").upper(), "interface": r.get("interface", "")}
        for r in arp_raw if r.get("address") and r.get("mac-address")
    ]
    dhcp = [
        {"ip": r.get("address", ""), "mac": r.get("mac-address", "").upper(), "hostname": r.get("host-name", "")}
        for r in dhcp_raw if r.get("address") and r.get("mac-address")
    ]
    return arp, dhcp


# ── RouterOS v7 REST API (Ports 80 / 443) ─────────────────────────────────────

def fetch_via_rest_api(host: str, port: int, user: str, password: str) -> Tuple[List[Dict], List[Dict]]:
    scheme = "https" if port == 443 else "http"
    base = f"{scheme}://{host}:{port}/rest"
    with httpx.Client(auth=(user, password), verify=False, timeout=6) as client:
        arp_resp = client.get(f"{base}/ip/arp")
        arp_resp.raise_for_status()
        dhcp_resp = client.get(f"{base}/ip/dhcp-server/lease")
        dhcp_resp.raise_for_status()

    arp = [
        {"ip": r.get("address", ""), "mac": r.get("mac-address", "").upper(), "interface": r.get("interface", "")}
        for r in arp_resp.json() if r.get("address") and r.get("mac-address")
    ]
    dhcp = [
        {"ip": r.get("address", ""), "mac": r.get("mac-address", "").upper(), "hostname": r.get("host-name", "")}
        for r in dhcp_resp.json() if r.get("address") and r.get("mac-address")
    ]
    return arp, dhcp


def fetch_mikrotik_live(host: str, port: int, user: str, password: str) -> Tuple[List[Dict], List[Dict]]:
    """Try REST API when port is 80/443, otherwise binary RouterOS API (default 8728)."""
    if port in (80, 443):
        return fetch_via_rest_api(host, port, user, password)
    return fetch_via_binary_api(host, port or 8728, user, password)


def fetch_mikrotik_health(host: str, port: int, user: str, password: str) -> Dict:
    """Pull system resource stats and active hotspot user count from MikroTik."""
    if port in (80, 443):
        scheme = "https" if port == 443 else "http"
        base = f"{scheme}://{host}:{port}/rest"
        with httpx.Client(auth=(user, password), verify=False, timeout=6) as client:
            res = client.get(f"{base}/system/resource").json()
            hs = client.get(f"{base}/ip/hotspot/active").json()
        resource = res[0] if isinstance(res, list) and res else (res if isinstance(res, dict) else {})
        active_users = len(hs) if isinstance(hs, list) else 0
    else:
        with socket.create_connection((host, port or 8728), timeout=6) as sock:
            sock.settimeout(6)
            _talk(sock, ["/login", f"=name={user}", f"=password={password}"])
            res = _talk(sock, ["/system/resource/print"])
            hs = _talk(sock, ["/ip/hotspot/active/print"])
        resource = res[0] if res else {}
        active_users = len(hs)

    return {
        "board_name": resource.get("board-name", "MikroTik"),
        "version": resource.get("version", ""),
        "uptime": resource.get("uptime", ""),
        "cpu_load": int(resource.get("cpu-load", 0) or 0),
        "free_memory_mb": round(int(resource.get("free-memory", 0) or 0) / (1024 * 1024), 1),
        "total_memory_mb": round(int(resource.get("total-memory", 0) or 0) / (1024 * 1024), 1),
        "active_hotspot_users": active_users,
    }
