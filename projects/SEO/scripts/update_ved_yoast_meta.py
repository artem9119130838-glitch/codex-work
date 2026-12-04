# -*- coding: utf-8 -*-
"""
Безопасное разведение каннибализации пары ВЭД (ID 619 и ID 122) через Yoast SEO Title и Meta Description.
Нулевое вмешательство в верстку, PHP и ACF-блоки.
"""

import os
import sys
import json
import base64
import argparse
import urllib.request
import ssl

sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

ENV_FILE = '.env'

def load_env():
    env_vars = {}
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    env_vars[k.strip()] = v.strip()
    return env_vars

def get_auth_header(env_vars):
    user = os.getenv("WP_USER") or env_vars.get("WP_USER", "")
    pwd = os.getenv("WP_APP_PASSWORD") or env_vars.get("WP_APP_PASSWORD", "") or env_vars.get("WP_PASSWORD", "")
    if not user or not pwd:
        raise ValueError("WP_USER or WP_APP_PASSWORD not found")
    token = base64.b64encode(f"{user}:{pwd}".encode('utf-8')).decode('utf-8')
    return f"Basic {token}"

def yoast_request(endpoint, method="GET", data=None, auth_header=None):
    url = f"https://longwang.ru/wp-json/yoast/v1/{endpoint}"
    headers = {
        'User-Agent': 'Mozilla/5.0',
        'Accept': 'application/json',
        'Authorization': auth_header
    }
    encoded = None
    if data is not None:
        headers['Content-Type'] = 'application/json; charset=utf-8'
        encoded = json.dumps(data).encode('utf-8')
    req = urllib.request.Request(url, data=encoded, headers=headers, method=method)
    with urllib.request.urlopen(req, context=ctx, timeout=20) as resp:
        return resp.status, json.loads(resp.read().decode('utf-8'))

TARGETS = [
    {
        "id": 619,
        "slug": "autsorsing-ved",
        "new_seo_title": "Аутсорсинг ВЭД для бизнеса под ключ — 3% от сделки | Long Wang",
        "new_meta_description": "Комплексный аутсорсинг ВЭД на контракт технического импортера (3% от суммы сделки). Валютный контроль, оплата инвойсов, таможенное оформление и закрывающие документы с НДС 22%."
    },
    {
        "id": 122,
        "slug": "ved-s-kitaem",
        "new_seo_title": "ВЭД с Китаем для юридических лиц — контракты и поставки с КНР | Long Wang",
        "new_meta_description": "Организация и ведение ВЭД с Китаем под ключ: прямые контракты с фабриками КНР, оплата в юанях, инспекция отгрузки, белая таможня и поставка в РФ с полным пакетом ГТД и УПД."
    }
]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying WordPress")
    args = parser.parse_args()

    auth = get_auth_header(load_env())
    status, data = yoast_request("bulk_editor/posts?content_type=page&include[]=619&include[]=122", auth_header=auth)
    if status != 200:
        print(f"Error fetching Yoast data: {status}")
        sys.exit(1)

    posts_map = {p["id"]: p for p in data.get("posts", [])}
    items_to_update = []

    for t in TARGETS:
        pid = t["id"]
        cur = posts_map.get(pid, {})
        cur_title = cur.get("seo_title", "")
        cur_desc = cur.get("meta_description", "")
        print(f"\n=== Page ID={pid} ({t['slug']}) ===")
        print(f"  Title БЫЛО : {cur_title}")
        print(f"  Title СТАЛО: {t['new_seo_title']}")
        print(f"  Desc  БЫЛО : {cur_desc}")
        print(f"  Desc  СТАЛО: {t['new_meta_description']}")

        items_to_update.append({
            "id": pid,
            "seo_title": t["new_seo_title"],
            "meta_description": t["new_meta_description"]
        })

    if args.dry_run:
        print("\n[DRY-RUN] Изменения НЕ отправлены на сайт. Вёрстка и ACF не затрагиваются.")
    else:
        st, res = yoast_request("bulk_editor/update_search", method="POST", data={"items": items_to_update}, auth_header=auth)
        print(f"\n[LIVE APPLIED] Status: {st}, Response: {res}")

if __name__ == "__main__":
    main()
