#!/usr/bin/env python3
"""Canonical script for managing VLESS-Reality clients in 3x-ui on VPS (109.248.170.181).

Supports --dry-run (default) and --apply modes.
Uses SSH alias 'vps' with BatchMode=yes (no hardcoded secrets).
"""

import argparse
import json
import subprocess
import sys
import urllib.parse


VPS_HOST = "vps"
VPS_IP = "109.248.170.181"
DB_PATH = "/Storage/docker/3x-ui/db/x-ui.db"
INBOUND_PORT = 2053


REMOTE_INSPECT_SCRIPT = r"""
import json, sqlite3
c = sqlite3.connect(DB_PATH)
row = c.execute("SELECT id, settings, stream_settings FROM inbounds WHERE port=?", (INBOUND_PORT,)).fetchone()
if not row:
    raise SystemExit(f"Inbound port {INBOUND_PORT} not found")
settings = json.loads(row[1])
stream = json.loads(row[2])
rs = stream.get("realitySettings", {})
rs_inner = rs.get("settings", {})
out = {
    "id": row[0],
    "clients": settings.get("clients", []),
    "sni": (rs.get("serverNames") or [""])[0],
    "sid": (rs.get("shortIds") or [""])[0],
    "pbk": rs_inner.get("publicKey", ""),
    "fp": rs_inner.get("fingerprint", "chrome"),
    "spx": rs_inner.get("spiderX", "/"),
}
print(json.dumps(out, ensure_ascii=False))
"""


REMOTE_APPLY_SCRIPT = r"""
import json, shutil, sqlite3, subprocess, time, uuid, secrets

ts = time.strftime("%Y%m%d_%H%M%S")
bak_path = f"{DB_PATH}.bak_{ts}"
shutil.copy2(DB_PATH, bak_path)

c = sqlite3.connect(DB_PATH)
row = c.execute("SELECT id, settings, stream_settings FROM inbounds WHERE port=?", (INBOUND_PORT,)).fetchone()
if not row:
    raise SystemExit(f"Inbound port {INBOUND_PORT} not found")

inbound_id = row[0]
settings = json.loads(row[1])
stream = json.loads(row[2])
clients = settings.get("clients", [])
by_email = {cl.get("email"): cl for cl in clients if cl.get("email")}

now_ms = int(time.time() * 1000)
added = []
existing = []

for email in TARGET_EMAILS:
    if email in by_email:
        existing.append(by_email[email])
        continue
    new_client = {
        "comment": "",
        "created_at": now_ms,
        "email": email,
        "enable": True,
        "expiryTime": 0,
        "flow": "xtls-rprx-vision",
        "id": str(uuid.uuid4()),
        "limitIp": 2,
        "reset": 0,
        "subId": secrets.token_hex(8),
        "tgId": "",
        "totalGB": 0,
        "updated_at": now_ms,
    }
    clients.append(new_client)
    added.append(new_client)

if added:
    settings["clients"] = clients
    c.execute("UPDATE inbounds SET settings=? WHERE id=?", (json.dumps(settings, ensure_ascii=False), inbound_id))
    c.commit()
    c.close()
    subprocess.run(["docker", "restart", "3x-ui"], check=True, stdout=subprocess.DEVNULL)
else:
    c.close()

rs = stream.get("realitySettings", {})
rs_inner = rs.get("settings", {})
out = {
    "backup": bak_path,
    "added": [cl["email"] for cl in added],
    "existing": [cl["email"] for cl in existing],
    "clients": [cl for cl in clients if cl.get("email") in TARGET_EMAILS],
    "sni": (rs.get("serverNames") or [""])[0],
    "sid": (rs.get("shortIds") or [""])[0],
    "pbk": rs_inner.get("publicKey", ""),
    "fp": rs_inner.get("fingerprint", "chrome"),
    "spx": rs_inner.get("spiderX", "/"),
}
print(json.dumps(out, ensure_ascii=False))
"""


def run_remote_python(code: str) -> dict:
    cmd = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=10",
        VPS_HOST,
        "python3 -",
    ]
    res = subprocess.run(
        cmd,
        input=code.encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        sys.stderr.write(res.stderr.decode("utf-8", errors="replace"))
        raise SystemExit(res.returncode)
    return json.loads(res.stdout.decode("utf-8"))


def build_vless_uri(client: dict, meta: dict) -> str:
    params = urllib.parse.urlencode(
        {
            "type": "tcp",
            "security": "reality",
            "pbk": meta["pbk"],
            "fp": meta["fp"],
            "sni": meta["sni"],
            "sid": meta["sid"],
            "spx": meta["spx"],
            "flow": client.get("flow", "xtls-rprx-vision"),
        }
    )
    label = urllib.parse.quote(f"KZ-1C-{client['email']}")
    return f"vless://{client['id']}@{VPS_IP}:{INBOUND_PORT}?{params}#{label}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage 3x-ui VLESS-Reality clients")
    parser.add_argument(
        "--clients",
        nargs="+",
        required=True,
        help="Client names (emails in 3x-ui), e.g. alexandra irina",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes to x-ui.db and restart 3x-ui (default is --dry-run)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying VPS (default)",
    )
    args = parser.parse_args()

    if not args.apply:
        header = f"DB_PATH = {DB_PATH!r}\nINBOUND_PORT = {INBOUND_PORT}\n"
        data = run_remote_python(header + REMOTE_INSPECT_SCRIPT)
        by_email = {cl.get("email"): cl for cl in data["clients"]}
        print("[DRY-RUN] Текущие клиенты на порту 2053:", list(by_email.keys()))
        for name in args.clients:
            if name in by_email:
                print(f"[DRY-RUN] Клиент '{name}' уже существует -> будет выдан текущий ключ.")
            else:
                print(f"[DRY-RUN] Будет создан клиент '{name}' (flow=xtls-rprx-vision, limitIp=2), сделан бэкап x-ui.db и выполнен docker restart 3x-ui.")
        return 0

    header = (
        f"DB_PATH = {DB_PATH!r}\n"
        f"INBOUND_PORT = {INBOUND_PORT}\n"
        f"TARGET_EMAILS = {args.clients!r}\n"
    )
    data = run_remote_python(header + REMOTE_APPLY_SCRIPT)
    print(f"[APPLY] Бэкап БД: {data['backup']}")
    print(f"[APPLY] Добавлены: {data['added']}, уже были: {data['existing']}")
    for cl in data["clients"]:
        print(f"{cl['email']}: {build_vless_uri(cl, data)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
