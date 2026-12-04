"""MikroTik ARP/DHCP dump parser — ported from your existing parse_mikrotik_dumps.py concept."""
import re
import csv
import io
from typing import List, Dict


def parse_arp_table(raw: str) -> List[Dict]:
    """Parse RouterOS 'ip arp print' export."""
    entries = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Match: 192.168.88.10  AA:BB:CC:DD:EE:FF  bridge  D
        m = re.match(
            r"(\d+)\s+([\d.]+)\s+([0-9A-Fa-f:]{17})\s+(\S+)",
            line
        )
        if m:
            entries.append({
                "ip": m.group(2),
                "mac": m.group(3).upper(),
                "interface": m.group(4),
            })
    return entries


def parse_dhcp_leases(raw: str) -> List[Dict]:
    """Parse RouterOS 'ip dhcp-server lease print' export."""
    entries = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.search(
            r"([\d.]+)\s+([0-9A-Fa-f:]{17})",
            line
        )
        if m:
            hostname_m = re.search(r"hostname=(\S+)", line)
            entries.append({
                "ip": m.group(1),
                "mac": m.group(2).upper(),
                "hostname": hostname_m.group(1) if hostname_m else "",
            })
    return entries


def reconcile(arp_entries: List[Dict], dhcp_entries: List[Dict]) -> List[Dict]:
    """Merge ARP and DHCP by MAC, return unified list."""
    dhcp_map = {e["mac"]: e for e in dhcp_entries}
    merged = {}
    for entry in arp_entries:
        mac = entry["mac"]
        merged[mac] = {**entry, **dhcp_map.get(mac, {})}
    for entry in dhcp_entries:
        mac = entry["mac"]
        if mac not in merged:
            merged[mac] = entry
    return list(merged.values())


def to_csv(records: List[Dict]) -> str:
    if not records:
        return ""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=records[0].keys())
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()
