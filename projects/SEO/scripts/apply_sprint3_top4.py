# -*- coding: utf-8 -*-
"""
Sprint 3 (Top-4): B2B Callout injection, cannibalization anchor fix, and VAT 20% -> 22% update
for longwang.ru posts: 1655, 1722, 2504, 1585.
"""
import os
import sys
import json
import base64
import argparse
import urllib.request
import ssl
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

ENV_FILE = r'C:\Codex\projects\SEO\.env'
BACKUP_DIR = r'C:\Codex\projects\SEO\backup'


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


def wp_request(endpoint, method="GET", data=None, auth_header=None):
    url = f"https://longwang.ru/wp-json/wp/v2/{endpoint}"
    headers = {
        'User-Agent': 'Mozilla/5.0',
        'Authorization': auth_header,
        'Content-Type': 'application/json; charset=utf-8',
    }
    body = json.dumps(data, ensure_ascii=False).encode('utf-8') if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, context=ctx, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


CALLOUT_1655 = """<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #dc2626; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">🔍 Нужен прямой завод на 1688, Alibaba или Made-in-China без посредников?</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    На открытых площадках до 60% карточек принадлежат торговым перекупщикам. Наши специалисты в Китае проводят поиск прямых производителей, проверяют экспортные лицензии, выбивают заводской прайс и организуют инспекцию образцов перед оплатой.
  </p>
  <a href="/supplies-services-china/poisk-i-podbor-postavshika/" style="display:inline-block; background:#dc2626; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Заказать подбор и проверку поставщика в Китае →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

"""

CALLOUT_1722 = """<!-- wp:html -->
<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #dc2626; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">📦 Точный расчёт белой доставки и таможни под ключ за 24 часа</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    Итоговая себестоимость зависит от точного кода ТН ВЭД, ставки пошлины, НДС 22% и выбранного маршрута (авто, ЖД, море или авиа). Чтобы не ошибиться с бюджетом и получить полный пакет документов (ГТД, ЭПТ) для юрлица, закажите расчёт у логистов Long Wang или воспользуйтесь <a href="/supplies-services-china/equipment-from-china/#calculator" style="color:#dc2626; font-weight:600; text-decoration:underline;">онлайн-калькулятором себестоимости</a>.
  </p>
  <a href="/supplies-services-china/dostavka-is-kitaya/" style="display:inline-block; background:#dc2626; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Рассчитать стоимость доставки груза из Китая →
  </a>
</div>
<!-- [END B2B CALLOUT] -->
<!-- /wp:html -->

"""

CALLOUT_2504 = """<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #dc2626; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">📑 Белая доставка из Китая с ГТД и НДС 22% к вычету</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    Официальный ввоз по прямому контракту ВЭД снимает риски блокировок по 115-ФЗ, конфискации товара и штрафов на маркетплейсах. Long Wang берёт на себя валютные платежи, таможенное оформление и доставку до вашего склада с полным пакетом закрывающих документов.
  </p>
  <a href="/supplies-services-china/belaya-dostavka-iz-kitaya/" style="display:inline-block; background:#dc2626; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Заказать белую доставку из Китая →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

"""

CALLOUT_1585 = """<!-- [START B2B CALLOUT] -->
<div class="b2b-callout" style="background:#f8fafc; border-left:4px solid #dc2626; padding:18px 22px; margin:28px 0; border-radius:6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
  <h4 style="margin:0 0 8px 0; color:#0f172a; font-size:17px; font-weight:700;">💰 Хотите закупать в Китае с экспортным возвратом НДС (VAT Refund)?</h4>
  <p style="margin:0 0 12px 0; color:#475569; font-size:14px; line-height:1.6;">
    Если у фабрики нет экспортной лицензии или она не готова оформлять возврат НДС, вы переплачиваете до 13% от стоимости партии. Наша китайская компания-экспортёр в рамках аутсорсинга ВЭД выкупает товар внутри КНР, официально оформляет экспорт и возвращает НДС.
  </p>
  <a href="/supplies-services-china/autsorsing-ved/" style="display:inline-block; background:#dc2626; color:#ffffff; padding:10px 20px; border-radius:4px; text-decoration:none; font-weight:600; font-size:14px;">
    Узнать условия аутсорсинга ВЭД с возвратом НДС →
  </a>
</div>
<!-- [END B2B CALLOUT] -->

"""


def transform_post(post_id, raw):
    if 'b2b-callout' in raw:
        return raw, ["Already has b2b-callout (skipped)"]

    notes = []
    updated = raw

    if post_id == 1655:
        anchor = "<h2>Ключевые типы китайских онлайн-площадок</h2>"
        assert anchor in updated, f"Anchor not found in {post_id}"
        updated = updated.replace(anchor, CALLOUT_1655 + anchor, 1)
        notes.append("Inserted B2B Callout -> /poisk-i-podbor-postavshika/")

    elif post_id == 1722:
        anchor = '<!-- wp:heading -->\n<h2 class="wp-block-heading">Пример расчета стоимости доставки:</h2>'
        if anchor not in updated:
            anchor = '<!-- wp:heading --> <h2 class="wp-block-heading">Пример расчета стоимости доставки:</h2>'
        if anchor not in updated:
            anchor = '<h2 class="wp-block-heading">Пример расчета стоимости доставки:</h2>'
        assert anchor in updated, f"Anchor not found in {post_id}"
        updated = updated.replace(anchor, CALLOUT_1722 + anchor, 1)
        notes.append("Inserted B2B Callout -> /dostavka-is-kitaya/ + #calculator")

        # Fix VAT 20% -> 22% and math
        repls = [
            ("ставка пошлины на этот товар составляет 10%, а НДС — 20%.",
             "ставка пошлины на этот товар составляет 10%, а НДС — 22%."),
            ("НДС = (стоимость товара + стоимость доставки + пошлина) * НДС = ($20 000 + $700 + $2000) * 20% = $4380.",
             "НДС = (стоимость товара + стоимость доставки + пошлина) * НДС = ($20 000 + $700 + $2 000) * 22% = $4 994."),
            ("Стоимость доставки + пошлина + НДС = $900 + $2000 + $4380 = $7280. Но надо понимать, что при таком же товаре, стоимость которого за единицу составляла бы не 100, а 10 долларов за штуку, вся стоимость была бы уже такой: 700 + (2 000*10%) + 620 (НДС), то есть уже всего лишь 1520 долларов",
             "Стоимость доставки + пошлина + НДС = $700 + $2 000 + $4 994 = $7 694. Но надо понимать, что при таком же товаре, стоимость которого за единицу составляла бы не 100, а 10 долларов за штуку, вся стоимость была бы уже такой: 700 + (2 000*10%) + 638 (НДС 22%), то есть уже 1 538 долларов"),
        ]
        for old, new in repls:
            assert old in updated, f"Expected fragment not found in {post_id}: {old[:60]}"
            updated = updated.replace(old, new, 1)
        notes.append("Updated VAT 20% -> 22% and fixed example calculation math")

    elif post_id == 2504:
        anchor = "<h2>Что такое белая доставка из Китая на практике</h2>"
        assert anchor in updated, f"Anchor not found in {post_id}"
        updated = updated.replace(anchor, CALLOUT_2504 + anchor, 1)
        notes.append("Inserted B2B Callout -> /belaya-dostavka-iz-kitaya/")

        vat_old = "НДС (20%, но можно принять к вычету)"
        vat_new = "НДС (22%, но можно принять к вычету)"
        assert vat_old in updated, f"VAT 20% fragment not found in {post_id}"
        updated = updated.replace(vat_old, vat_new, 1)
        notes.append("Updated VAT 20% -> 22%")

        cannibal_old = "<p>Для бизнеса это означает более стабильную и предсказуемую модель работы с поставками.</p>"
        cannibal_new = '<p>Для бизнеса <a title="Белая доставка из Китая под ключ" href="/supplies-services-china/belaya-dostavka-iz-kitaya/">белая доставка из Китая под ключ</a> означает более стабильную и предсказуемую модель работы с поставками.</p>'
        assert cannibal_old in updated, f"Cannibal anchor paragraph not found in {post_id}"
        updated = updated.replace(cannibal_old, cannibal_new, 1)
        notes.append("Added commercial anchor 'белая доставка из Китая под ключ' -> hub")

    elif post_id == 1585:
        anchor = "<h2>Кто имеет право на возврат НДС при экспорте из Китая</h2>"
        assert anchor in updated, f"Anchor not found in {post_id}"
        updated = updated.replace(anchor, CALLOUT_1585 + anchor, 1)
        notes.append("Inserted B2B Callout -> /autsorsing-ved/")

    return updated, notes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true', help='Apply changes to WordPress')
    args = parser.parse_args()

    env_vars = load_env()
    auth = get_auth_header(env_vars)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')

    post_ids = [1655, 1722, 2504, 1585]
    for pid in post_ids:
        post = wp_request(f"posts/{pid}?context=edit", auth_header=auth)
        raw = post['content']['raw']
        slug = post['slug']
        updated, notes = transform_post(pid, raw)

        print(f"=== Post {pid} ({slug}) ===")
        for n in notes:
            print(f"  - {n}")
        print(f"  Length: {len(raw)} -> {len(updated)} chars")

        if updated == raw:
            print("  No changes needed.")
            continue

        if args.apply:
            backup_path = os.path.join(BACKUP_DIR, f"post_{pid}_pre_edit_{ts}.html")
            with open(backup_path, 'w', encoding='utf-8') as bf:
                bf.write(raw)
            res = wp_request(f"posts/{pid}", method="POST", data={"content": updated}, auth_header=auth)
            print(f"  [APPLIED_SUCCESS] Backup: {backup_path} | Modified: {res.get('modified')}")
        else:
            print("  [DRY-RUN] Ready to apply.")


if __name__ == "__main__":
    main()
