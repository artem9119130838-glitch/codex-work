"""
Импорт номенклатуры Danfoss, закупочных цен КНР (CNY) и черновика Заказа покупателя в 1С:УНФ.
По умолчанию работает в режиме --dry-run (строго READ-ONLY).
Для записи требуется явный флаг --execute после согласования отчета.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import requests

sys.stdout.reconfigure(encoding="utf-8")


def load_env() -> None:
    env_path = Path(r"C:\Codex\projects\1c_odata\.env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()

ONEC_BASE = os.getenv("ONEC_ODATA_URL", "").rstrip("/")
ONEC_USER = os.getenv("ONEC_ODATA_USER", "")
ONEC_PASS = os.getenv("ONEC_ODATA_PASSWORD", "")
ONEC_WRITER_USER = os.getenv("ONEC_ODATA_WRITER_USER", ONEC_USER)
ONEC_WRITER_PASS = os.getenv("ONEC_ODATA_WRITER_PASSWORD", ONEC_PASS)

# Эталонные GUID из 1С:УНФ (проверены по OData)
FOLDER_DANFOSS_KEY = "68500d75-3db1-11ef-9696-70a8d3ba8753"  # Автоматика -> Danfoss
CATEGORY_CHINA_KEY = "43c2e99d-3ff4-11ed-81cf-7824af8324d7"  # Товары Китай
UNIT_PCS_KEY = "9dbbff65-23c6-11ed-91a8-a068f8f3337c"        # шт
PRICE_TYPE_CNY_KEY = "d9c510d8-a484-11ed-b994-f01898a67170"  # Закупка КНР
PRICE_TYPE_BUYER_KEY = "404f9d26-b38a-11ed-b995-f01898a67170"  # Закупочная цена (как в TLНФ-000146)
CURRENCY_CNY_KEY = "659568b3-3142-11ed-a3f1-3085a9a0f5bf"    # CNY (156)
CURRENCY_RUB_KEY = "c26a4d87-c6e2-4aca-ab05-1b02be6ecaec"    # руб. (643)
VAT_22_KEY = "2bbf2b28-e7ce-11f0-9d36-02006df8aab5"          # 22%

ORG_KEY = "31d09449-a872-11ed-b994-f01898a67170"             # ООО "Ци Линь"
BUYER_KEY = "11273a8c-8e22-11ef-8811-02006df8aab5"           # БАРЕНЦКУЛ ООО (ИНН 5190075177)
CONTRACT_KEY = "29e0a06c-e9cc-11ef-847b-02006df8aab5"        # Договор БАРЕНЦКУЛ ООО
RESPONSIBLE_KEY = "209d4fb0-3142-11ed-a3f1-3085a9a0f5bf"     # Артем
OP_TYPE_KEY = "5dc9c350-3142-11ed-a3f1-3085a9a0f5bf"         # Заказ от покупателя
ORDER_STATE_KEY = "9dbbffb7-23c6-11ed-91a8-a068f8f3337c"     # В работе (как в TLНФ-000146)
UNIT_SALES_KEY = "5ff2ac01-641d-11ed-b980-f01898a67170"      # СтруктурнаяЕдиницаПродажи

DEFAULT_EXCEL = r"D:\Документы Sync E\Рабочее\КП\Готовые КП\Excel\Баренкул Danfoss 21.12. — ООО «Баренкул» -  LongWang ООО Ци Линь.xlsx"


def parse_lead_time_days(text: str) -> int:
    """Перевод текстового срока поставки в число дней для поля СрокПополнения."""
    s = (text or "").lower()
    if "в наличии" in s:
        return 1
    if "12 недель" in s:
        return 84
    if "4-6 недель" in s:
        return 42
    if "3-4 недели" in s or "4 недели" in s:
        return 28
    return 1


def read_excel_items(excel_path: str) -> list[dict]:
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb["Конечное"]
    items = []
    for row in ws.iter_rows(min_row=3, max_row=30, values_only=True):
        idx = row[0]
        name = row[1]
        sku = row[2]
        qty = row[3]
        buy_cny = row[4]
        sell_rub = row[9]
        lead_time = row[11] if len(row) > 11 else ""
        if not isinstance(idx, (int, float)) or not name or not str(name).strip() or not sku or not str(sku).strip():
            continue
        sku_str = str(sku).strip() if sku else ""
        name_str = str(name).strip()
        qty_val = float(qty or 0)
        buy_cny_val = round(float(buy_cny or 0), 2)
        sell_rub_val = round(float(sell_rub or 0), 2)
        sum_rub_val = round(qty_val * sell_rub_val, 2)
        vat_rub_val = round(sum_rub_val * 22.0 / 122.0, 2)
        items.append({
            "idx": idx,
            "name": name_str,
            "sku": sku_str,
            "qty": qty_val,
            "buy_cny": buy_cny_val,
            "sell_rub": sell_rub_val,
            "sum_rub": sum_rub_val,
            "vat_rub": vat_rub_val,
            "lead_time_text": str(lead_time or "").strip(),
            "lead_time_days": parse_lead_time_days(str(lead_time or "")),
        })
    return items


def odata_get(endpoint: str) -> dict:
    r = requests.get(
        f"{ONEC_BASE}/{endpoint}",
        auth=(ONEC_USER, ONEC_PASS),
        headers={"Accept": "application/json"},
        timeout=20,
    )
    r.raise_for_status()
    return r.json()


def odata_post(endpoint: str, payload: dict) -> dict:
    r = requests.post(
        f"{ONEC_BASE}/{endpoint}",
        auth=(ONEC_WRITER_USER, ONEC_WRITER_PASS),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        json=payload,
        timeout=30,
    )
    if r.status_code not in (200, 201):
        raise RuntimeError(f"POST {endpoint} failed {r.status_code}: {r.text[:500]}")
    return r.json()


def odata_patch(endpoint: str, payload: dict) -> dict:
    r = requests.patch(
        f"{ONEC_BASE}/{endpoint}",
        auth=(ONEC_WRITER_USER, ONEC_WRITER_PASS),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        json=payload,
        timeout=30,
    )
    if r.status_code not in (200, 204):
        raise RuntimeError(f"PATCH {endpoint} failed {r.status_code}: {r.text[:500]}")
    return r.json() if r.text else {}


def find_existing_nomenclature(sku: str) -> dict | None:
    # Ищем по точному или основному артикулу (если указано "148B5443 (нов. 148B2110)")
    candidates = [sku]
    if "(" in sku:
        base_sku = sku.split("(")[0].strip()
        candidates.append(base_sku)
    for cand in candidates:
        if not cand.strip():
            continue
        data = odata_get(
            f"Catalog_Номенклатура?$filter=DeletionMark eq false and substringof('{cand}', Артикул)&$select=Ref_Key,Code,Артикул,Description,Parent_Key,КатегорияНоменклатуры_Key,СрокПополнения&$format=json"
        )
        vals = data.get("value", [])
        if vals:
            return vals[0]
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Импорт номенклатуры Danfoss и Заказа покупателя в 1С:УНФ")
    parser.add_argument("--excel", default=DEFAULT_EXCEL, help="Путь к Excel-файлу КП")
    parser.add_argument("--execute", action="store_true", help="Выполнить запись в 1С (без флага работает dry-run)")
    parser.add_argument("--post-prices", action="store_true", help="Провести документ Установка цен номенклатуры")
    parser.add_argument("--skip-prices", action="store_true", help="Пропустить создание документа Установка цен номенклатуры")
    args = parser.parse_args()

    if not ONEC_BASE or not ONEC_USER or not ONEC_PASS:
        print("ОШИБКА: не заданы ONEC_ODATA_URL / ONEC_ODATA_USER / ONEC_ODATA_PASSWORD", file=sys.stderr)
        sys.exit(1)

    items = read_excel_items(args.excel)
    mode = "EXECUTE" if args.execute else "DRY-RUN"
    print(f"=== РЕЖИМ: {mode} ===")
    print(f"Файл: {args.excel}")
    print(f"Позиций в файле: {len(items)}")
    print(f"Покупатель: БАРЕНЦКУЛ ООО (ИНН 5190075177, Ref: {BUYER_KEY})")
    print(f"Папка номенклатуры: Автоматика -> Danfoss ({FOLDER_DANFOSS_KEY})")
    print(f"Категория: Товары Китай ({CATEGORY_CHINA_KEY})")
    print()

    resolved_items = []
    new_count = 0
    existing_count = 0

    for it in items:
        existing = find_existing_nomenclature(it["sku"])
        if existing:
            existing_count += 1
            cur_srok = str(existing.get("СрокПополнения", "0"))
            target_srok = str(it["lead_time_days"])
            srok_note = (
                f"СрокПополн {cur_srok}->{target_srok} (ОБНОВИТЬ)"
                if cur_srok != target_srok
                else f"СрокПополн={cur_srok} (OK)"
            )
            status = f"НАЙДЕНА ({existing['Code']} | {existing['Description']} | {srok_note})"
            ref_key = existing["Ref_Key"]
        else:
            new_count += 1
            status = "БУДЕТ СОЗДАНА"
            ref_key = None

        print(
            f"[{it['idx']:>2}] {it['sku']} | {it['name']} | "
            f"Кол-во: {it['qty']:g} | Закуп CNY: {it['buy_cny']} | Прод RUB: {it['sell_rub']:.2f} | "
            f"Срок: {it['lead_time_text']} ({it['lead_time_days']} дн.) -> {status}"
        )
        resolved_items.append({**it, "existing": existing, "ref_key": ref_key})

    total_rub = round(sum(x["sum_rub"] for x in resolved_items), 2)
    total_vat = round(sum(x["vat_rub"] for x in resolved_items), 2)
    print()
    print(f"Итого номенклатуры: новых к созданию = {new_count}, уже в базе = {existing_count}")
    print(f"Итого по Заказу покупателя (черновик, Posted=False, НДС 22% в т.ч.): {total_rub:,.2f} руб. (в т.ч. НДС {total_vat:,.2f} руб.)")
    print(f"Документ УстановкаЦенНоменклатуры (вид цены: Закупка КНР, валюта: CNY): {len(resolved_items)} строк, Posted={bool(args.post_prices)}")

    if not args.execute:
        print("\n[DRY-RUN ЗАВЕРШЕН] Изменения в 1С не вносились.")
        return

    # 1. Создание отсутствующей номенклатуры и обновление срока у существующей
    for it in resolved_items:
        if it["ref_key"]:
            cur_srok = str(it["existing"].get("СрокПополнения", "0"))
            target_srok = str(it["lead_time_days"])
            if cur_srok != target_srok:
                odata_patch(
                    f"Catalog_Номенклатура(guid'{it['ref_key']}')",
                    {"СрокПополнения": target_srok},
                )
                print(f"Обновлен срок пополнения: {it['existing']['Code']} | {it['sku']} | {cur_srok} -> {target_srok} дн.")
            continue
        payload = {
            "Description": it["name"],
            "НаименованиеПолное": it["name"],
            "Артикул": it["sku"],
            "Parent_Key": FOLDER_DANFOSS_KEY,
            "КатегорияНоменклатуры_Key": CATEGORY_CHINA_KEY,
            "ЕдиницаИзмерения_Key": UNIT_PCS_KEY,
            "СпособПополнения": "Закупка",
            "СрокПополнения": str(it["lead_time_days"]),
            "ВидСтавкиНДС": "Общая",
            "СтавкаНДС_Key": VAT_22_KEY,
            "ТипНоменклатуры": "Запас",
            "ВидМаркировки": "НеМаркируется",
        }
        created = odata_post("Catalog_Номенклатура", payload)
        it["ref_key"] = created["Ref_Key"]
        print(f"Создана номенклатура: {created.get('Code')} | {it['sku']} | {it['ref_key']}")

    # 2. Установка цен номенклатуры (Закупка КНР, CNY)
    now_iso = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    if not args.skip_prices:
        price_rows = []
        for i, it in enumerate(resolved_items, start=1):
            price_rows.append({
                "LineNumber": str(i),
                "Номенклатура_Key": it["ref_key"],
                "Характеристика_Key": "00000000-0000-0000-0000-000000000000",
                "ЕдиницаИзмерения": UNIT_PCS_KEY,
                "ЕдиницаИзмерения_Type": "StandardODATA.Catalog_КлассификаторЕдиницИзмерения",
                "ВидЦены_Key": PRICE_TYPE_CNY_KEY,
                "Цена": it["buy_cny"],
                "Валюта_Key": CURRENCY_CNY_KEY,
            })

        price_doc = odata_post("Document_УстановкаЦенНоменклатуры", {
            "Date": now_iso,
            "Posted": bool(args.post_prices),
            "ЗаписыватьНовыеЦеныПоверхУстановленных": True,
            "ПоказыватьНовуюЦену": True,
            "ПоказыватьЕдиницыИзмерения": True,
            "Комментарий": f"Закупка КНР (CNY) для БАРЕНЦКУЛ ООО из {Path(args.excel).name}",
            "Запасы": price_rows,
        })
        print(f"Создан документ УстановкаЦенНоменклатуры: {price_doc.get('Number')} (Posted={price_doc.get('Posted')}) | {price_doc.get('Ref_Key')}")

    # 3. Создание черновика Заказа покупателя (строго Posted=False)
    order_rows = []
    for i, it in enumerate(resolved_items, start=1):
        order_rows.append({
            "LineNumber": str(i),
            "ТипНоменклатурыЗапас": False,
            "Номенклатура": it["ref_key"],
            "Номенклатура_Type": "StandardODATA.Catalog_Номенклатура",
            "Характеристика_Key": "00000000-0000-0000-0000-000000000000",
            "ЕдиницаИзмерения": UNIT_PCS_KEY,
            "ЕдиницаИзмерения_Type": "StandardODATA.Catalog_КлассификаторЕдиницИзмерения",
            "Количество": it["qty"],
            "Цена": it["sell_rub"],
            "Сумма": it["sum_rub"],
            "СтавкаНДС_Key": VAT_22_KEY,
            "СуммаНДС": it["vat_rub"],
            "Всего": it["sum_rub"],
            "КлючСвязи": str(i),
        })

    order_doc = odata_post("Document_ЗаказПокупателя", {
        "Date": now_iso,
        "Posted": False,
        "Организация_Key": ORG_KEY,
        "Контрагент_Key": BUYER_KEY,
        "Договор_Key": CONTRACT_KEY,
        "ВалютаДокумента_Key": CURRENCY_RUB_KEY,
        "Курс": 1,
        "Кратность": "1",
        "ВидЦен_Key": PRICE_TYPE_BUYER_KEY,
        "СуммаВключаетНДС": True,
        "НалогообложениеНДС": "ОблагаетсяНДС",
        "ХозяйственнаяОперация_Key": OP_TYPE_KEY,
        "СостояниеЗаказа": ORDER_STATE_KEY,
        "СостояниеЗаказа_Type": "StandardODATA.Catalog_СостоянияЗаказовПокупателей",
        "СтруктурнаяЕдиницаПродажи_Key": UNIT_SALES_KEY,
        "Ответственный_Key": RESPONSIBLE_KEY,
        "СуммаДокумента": total_rub,
        "Комментарий": f"Импорт КП {Path(args.excel).name} (черновик)",
        "Запасы": order_rows,
    })
    print(f"Создан черновик ЗаказПокупателя: {order_doc.get('Number')} (Posted={order_doc.get('Posted')}) | {order_doc.get('Ref_Key')}")


if __name__ == "__main__":
    main()
