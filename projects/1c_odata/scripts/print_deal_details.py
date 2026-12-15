# -*- coding: utf-8 -*-
import json
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

with open("projects/1c_odata/scripts/unprofitable_nosupplier_deals.json", encoding="utf-8") as f:
    deals = json.load(f)

print("================================================================================")
print("ДЕТАЛИЗАЦИЯ: 312 (ЗАКУПКА НЕРЕНТАБЕЛЬНА) - 25 СДЕЛОК")
print("================================================================================")
for d in deals:
    if d["reason_code"] == 312:
        print(f"Сделка #{d['deal_id']} | НМЦ: {d['nmcd']:,.2f} руб.")
        print(f"  Заказчик: {d['customer']}")
        print(f"  Товар: {d['product']}")
        print(f"  Факты по цене / переписка: {d['china_cost_str']}")
        print(f"  Последние сообщения: {d['recent_dialogs']}")
        print("-" * 80)

print("\n================================================================================")
print("ДЕТАЛИЗАЦИЯ: 314 (НЕ НАШЛИ ПОСТАВЩИКА) - 11 СДЕЛОК")
print("================================================================================")
for d in deals:
    if d["reason_code"] == 314:
        print(f"Сделка #{d['deal_id']} | НМЦ: {d['nmcd']:,.2f} руб.")
        print(f"  Заказчик: {d['customer']}")
        print(f"  Товар: {d['product']}")
        print(f"  Факты / переписка: {d['cost_growth_factors']}")
        print(f"  Последние сообщения: {d['recent_dialogs']}")
        print("-" * 80)
