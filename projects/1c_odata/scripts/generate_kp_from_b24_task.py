# -*- coding: utf-8 -*-
"""
generate_kp_from_b24_task.py
Канонический скрипт для автоматического формирования расчета КП в Excel
на основе сделки и задачи снабжения КНР в Битрикс24.

Использование:
    py projects/1c_odata/scripts/generate_kp_from_b24_task.py --deal-id 3536 --dry-run
    py projects/1c_odata/scripts/generate_kp_from_b24_task.py --deal-id 3536
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from inspect_b24_task import load_env, b24_call, download_file_by_id  # noqa: E402

import openpyxl
DEFAULT_TEMPLATE = r"D:\Документы Sync E\Рабочее\КП\Готовые КП\Шаблон расчета КП NEW.xlsx"
DEFAULT_OUTPUT_DIR = r"D:\Документы Sync E\Рабочее\КП\Готовые КП\Excel"


def sanitize_filename(name: str) -> str:
    """Replace Windows-forbidden filename characters while keeping Russian guillemets."""
    name = name.replace('"', "")
    name = re.sub(r'[\\/*?:<>|]', "_", name)
    name = re.sub(r"\s{3,}", "  ", name).strip()
    return name


def fetch_deal_context(deal_id: int, task_id: int | None = None) -> dict:
    """Fetch deal, company/contact, and linked supply task from Bitrix24."""
    deal = b24_call("crm.deal.get", {"id": deal_id}).get("result", {})
    if not deal:
        raise ValueError(f"Сделка #{deal_id} не найдена в Битрикс24")

    company_title = ""
    if deal.get("COMPANY_ID") and str(deal.get("COMPANY_ID")) != "0":
        comp = b24_call("crm.company.get", {"id": deal["COMPANY_ID"]}).get("result", {})
        company_title = (comp.get("TITLE") or "").strip()

    if not company_title and deal.get("CONTACT_ID") and str(deal.get("CONTACT_ID")) != "0":
        cont = b24_call("crm.contact.get", {"id": deal["CONTACT_ID"]}).get("result", {})
        company_title = f"{cont.get('LAST_NAME', '')} {cont.get('NAME', '')}".strip()

    if not task_id:
        tasks = (
            b24_call(
                "tasks.task.list",
                {
                    "filter": {"UF_CRM_TASK": f"D_{deal_id}"},
                    "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID"],
                },
            )
            .get("result", {})
            .get("tasks", [])
        )
        if not tasks:
            raise ValueError(f"К сделке #{deal_id} не привязана ни одна задача")
        # Prefer the most recent task
        task_id = int(sorted(tasks, key=lambda t: int(t["id"]))[-1]["id"])

    task_info = (
        b24_call(
            "tasks.task.get",
            {
                "taskId": task_id,
                "select": ["ID", "TITLE", "DESCRIPTION", "RESPONSIBLE_ID", "STATUS"],
            },
        )
        .get("result", {})
        .get("task", {})
    )

    return {
        "deal": deal,
        "company_title": company_title,
        "task_id": task_id,
        "task": task_info,
    }


def fetch_task_messages_and_files(task_id: int, download_dir: str) -> tuple[list[dict], list[str]]:
    """Fetch task chat messages (and classical comments) plus attached Excel specs."""
    messages = []
    downloaded_excels = []

    # Classical comments
    comments = b24_call("task.commentitem.getlist", [task_id]).get("result", []) or []
    for c in comments:
        messages.append(
            {
                "source": "comment",
                "date": c.get("POST_DATE", ""),
                "author_id": str(c.get("AUTHOR_ID", "")),
                "author_name": c.get("AUTHOR_NAME", ""),
                "text": c.get("POST_MESSAGE", "") or "",
            }
        )

    # Modern task chat
    res_chat = b24_call("im.chat.get", {"ENTITY_TYPE": "TASKS_TASK", "ENTITY_ID": task_id}).get("result")
    chat_id = res_chat.get("ID") if isinstance(res_chat, dict) else None
    if chat_id:
        r_msgs = b24_call(
            "im.dialog.messages.get",
            {"DIALOG_ID": f"chat{chat_id}", "LIMIT": 100},
        ).get("result", {})
        users_map = {str(u.get("id")): u.get("name") for u in (r_msgs.get("users") or [])}
        files_raw = r_msgs.get("files") or {}
        files_iter = (
            files_raw.items()
            if isinstance(files_raw, dict)
            else ((f.get("id"), f) for f in files_raw if isinstance(f, dict))
        )
        raw_msgs = sorted(r_msgs.get("messages") or [], key=lambda m: m.get("id", 0))

        for m in raw_msgs:
            author_id = str(m.get("author_id", ""))
            messages.append(
                {
                    "source": "chat",
                    "date": m.get("date", ""),
                    "author_id": author_id,
                    "author_name": users_map.get(author_id, f"User {author_id}"),
                    "text": m.get("text", "") or "",
                }
            )

        for f_id, f_meta in files_iter:
            fname = f_meta.get("name") or ""
            if f_id and fname.lower().endswith((".xlsx", ".xls")):
                path = download_file_by_id(f_id, download_dir, prefix=f"task{task_id}")
                if path:
                    downloaded_excels.append(path)

    return messages, downloaded_excels


def parse_request_excel(excel_path: str) -> list[dict]:
    """Parse requested items from the bilingual RFQ Excel file."""
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb.worksheets[0]
    items = []
    # Find header row
    header_row = None
    col_map = {}
    for r in range(1, min(ws.max_row + 1, 15)):
        row_vals = [str(ws.cell(r, c).value or "").strip().lower() for c in range(1, ws.max_column + 1)]
        if any("модель" in v or "артикул" in v or "model" in v for v in row_vals):
            header_row = r
            for c, val in enumerate(row_vals, start=1):
                if "модель" in val or "артикул" in val or "model" in val:
                    col_map["article"] = c
                elif "описание" in val or "description" in val or "наименование" in val:
                    # Prefer RU description if multiple
                    if "ru" in val or "описание" in val or "article" not in col_map:
                        col_map["name"] = c
                elif "кол-во" in val or "qty" in val or "количество" in val:
                    col_map["qty"] = c
                elif "бренд" in val or "brand" in val:
                    col_map["brand"] = c
            break

    if not header_row:
        return items

    for r in range(header_row + 1, ws.max_row + 1):
        name_val = ws.cell(r, col_map.get("name", 2)).value
        art_val = ws.cell(r, col_map.get("article", 4)).value
        qty_val = ws.cell(r, col_map.get("qty", 6)).value
        brand_val = ws.cell(r, col_map.get("brand", 2)).value if "brand" in col_map else ""
        if not name_val and not art_val:
            continue
        try:
            qty_num = float(qty_val) if qty_val is not None else 1.0
            if qty_num.is_integer():
                qty_num = int(qty_num)
        except (ValueError, TypeError):
            qty_num = 1
        items.append(
            {
                "index": len(items) + 1,
                "brand": str(brand_val or "").strip(),
                "name": str(name_val or "").strip(),
                "article": str(art_val or "").strip(),
                "qty": qty_num,
            }
        )
    return items


def parse_supplier_quotes(messages: list[dict], responsible_id: str) -> dict:
    """
    Extract structured supplier quotes from chat messages.
    Separates original (原装/德国/regular) quotes from domestic alternatives (国产/替代品).
    """
    orig_blocks = []
    analog_blocks = []

    for m in messages:
        text = m["text"]
        if m["author_id"] != str(responsible_id):
            continue
        # Skip short status messages
        if not any(k in text for k in ("单价", "价位", "元", "含税")):
            continue

        is_analog = any(k in text for k in ("国产", "替代品"))
        # Strip Bitrix24 BB-code tags like [USER=1]Артем[/USER] so leading "1）..." is at line start
        clean_text = re.sub(r"\[USER=\d+\].*?\[/USER\]", "", text)
        clean_text = re.sub(r"\[/?[A-Z]+(?:=[^\]]*)?\]", "", clean_text).strip()
        # Split numbered items like "1）..." or "2）..."
        parts = re.split(r"(?m)(?=^\s*\d+\s*[）\).])", clean_text)
        for p in parts:
            p = p.strip()
            if not p:
                continue
            num_match = re.match(r"^(\d+)\s*[）\).]\s*(.*)", p, re.S)
            if not num_match:
                # Handle unnumbered messages (e.g., partial analog quotes in chat)
                if is_analog or "还没有报价" in clean_text:
                    price_m = re.search(r"(?:一套就是|含税运价位|含税单价|价位)[：:\s]*(\d+(?:[.,]\d+)?)", p)
                    if price_m:
                        context_before_price = p[: price_m.start()]
                        idx_hint = None
                        if re.search(r"第\s*2\s*个|Rupex\s*320|2LC0131", context_before_price, re.I):
                            idx_hint = 2
                        elif re.search(r"第\s*1\s*个|弹性块|A250|N-EUPEX", context_before_price, re.I):
                            idx_hint = 1
                        pack_m = re.search(r"(?:一套|一组|装箱)\s*(\d+)\s*(?:个|块|件|шт)", p)
                        if idx_hint:
                            analog_blocks.append(
                                {
                                    "item_no": idx_hint,
                                    "model": "",
                                    "price_cny": float(price_m.group(1).replace(",", ".")),
                                    "pack_size": int(pack_m.group(1)) if pack_m else 1,
                                    "raw": p,
                                }
                            )
                continue
            idx = int(num_match.group(1))
            body = num_match.group(2).strip()

            # Extract price: 含税单价：728 or 含税单价：2900 or 单价25
            price = None
            price_m = re.search(r"(?:含税单价|单价|价位)[：:\s]*(\d+(?:[.,]\d+)?)", body)
            if price_m:
                price = float(price_m.group(1).replace(",", "."))

            # Extract pack size: 装箱 8 块 / 套 or 装箱 12 件 / 套 or 一套8个
            pack_size = 1
            pack_m = re.search(r"(?:装箱|一套|一组)\s*(\d+)\s*(?:块|件|个|шт)", body)
            if pack_m:
                pack_size = int(pack_m.group(1))

            # Extract model
            model = ""
            model_m = re.search(r"型号\s*([^\n；;]+)", body)
            if model_m:
                model = model_m.group(1).strip()

            entry = {
                "item_no": idx,
                "model": model,
                "price_cny": price,
                "pack_size": pack_size,
                "raw": p,
            }
            if is_analog:
                analog_blocks.append(entry)
            else:
                orig_blocks.append(entry)

    return {"original": orig_blocks, "analog": analog_blocks}


def build_kp_rows(req_items: list[dict], quotes: dict, variant: str = "orig") -> tuple[list[dict], list[str]]:
    """
    Match requested items with parsed supplier quotes and check pack-size unit conversions.
    Returns (rows, warnings).
    """
    selected_quotes = quotes["original"] if variant == "orig" else quotes["analog"]
    warnings = []
    rows = []

    for item in req_items:
        idx = item["index"]
        matched = next((q for q in selected_quotes if q.get("item_no") == idx), None)
        if not matched:
            warnings.append(f"Позиция #{idx} ({item['name']}): не найдена цена в выбранном варианте ({variant}).")
            rows.append(
                {
                    "name": item["name"],
                    "article": item["article"],
                    "qty": item["qty"],
                    "price_cny": 0,
                }
            )
            continue

        price = matched["price_cny"] or 0
        if price.is_integer():
            price = int(price)

        pack_size = matched.get("pack_size", 1)
        qty = item["qty"]
        name = item["name"]

        # Check if request is already in sets ("комплект") vs pieces ("шт.")
        is_set_in_name = "комплект" in name.lower() or "набор" in name.lower()
        if pack_size > 1 and not is_set_in_name and isinstance(qty, int) and qty >= pack_size and qty % pack_size == 0:
            sets_qty = qty // pack_size
            warnings.append(
                f"Позиция #{idx}: запрос в штуках ({qty} шт.), а цена поставщика указана за комплект из {pack_size} шт. "
                f"Выполнен пересчет: {qty} шт. -> {sets_qty} компл. по {price} юаней/компл."
            )
            name = f"{name} (комплект {pack_size} шт.)"
            qty = sets_qty
        elif pack_size > 1 and is_set_in_name:
            name = f"{name} ({pack_size} шт./компл.)"

        if variant == "analog":
            name = f"{name} [Китайский аналог]"

        rows.append(
            {
                "name": name,
                "article": item["article"],
                "qty": qty,
                "price_cny": price,
            }
        )

    return rows, warnings


def derive_output_filename(deal_title: str, company_title: str, variant: str = "orig") -> str:
    """Build filename: '<Название запроса (бренд)> — <название компании> -  LongWang ООО Ци Линь.xlsx'."""
    # Strip trailing "— <Company>" from deal title if present
    clean_req = re.split(r"\s*[—–-]\s*ООО|\s*[—–-]\s*АО|\s*[—–-]\s*ПАО|\s*[—–-]\s*ИП", deal_title)[0].strip()
    if variant == "analog":
        clean_req = f"{clean_req} (Аналог)"
    clean_comp = company_title.replace('"', "").strip()
    # Normalize quotes in company title if needed
    if "ООО " in clean_comp and "«" not in clean_comp:
        parts = clean_comp.split("ООО ", 1)
        clean_comp = f"ООО «{parts[1].strip()}»"
    raw_name = f"{clean_req} — {clean_comp} -  LongWang ООО Ци Линь.xlsx"
    return sanitize_filename(raw_name)


def fill_kp_template(template_path: str, output_path: str, rows: list[dict]) -> None:
    """Fill sheet 1 ('Конечное') natively via Excel COM so ArrayFormulas, currency formats and links stay intact."""
    if len(rows) > 21:
        raise ValueError("Шаблон поддерживает максимум 21 позицию (строки 3..23)")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(rows, tf, ensure_ascii=False)
        json_path = tf.name

    ps_script = r'''
$ErrorActionPreference = "Stop"
$rows = Get-Content -Raw -Encoding UTF8 -Path $env:KP_JSON_PATH | ConvertFrom-Json
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
try {
    $wb = $excel.Workbooks.Open($env:KP_TEMPLATE_PATH, 0, $true)
    $ws = $wb.Worksheets.Item(1)
    # Clear sample values in B3:E23 and L3:L23 without touching formulas in F:K or formatting
    for ($r = 3; $r -le 23; $r++) {
        $ws.Cells.Item($r, 2).ClearContents()
        $ws.Cells.Item($r, 3).ClearContents()
        $ws.Cells.Item($r, 4).ClearContents()
        $ws.Cells.Item($r, 5).ClearContents()
        $ws.Cells.Item($r, 12).ClearContents()
    }
    $hasLead = $false
    foreach ($item in $rows) {
        if ($item.PSObject.Properties.Name -contains "lead_time" -and $item.lead_time) { $hasLead = $true; break }
    }
    if ($hasLead) {
        $ws.Cells.Item(2, 11).Copy() | Out-Null
        $ws.Cells.Item(2, 12).PasteSpecial(-4122) | Out-Null
        $ws.Cells.Item(2, 12).Value2 = "Срок поставки"
        $ws.Columns.Item(12).ColumnWidth = 24
    }
    for ($i = 0; $i -lt $rows.Count; $i++) {
        $r = 3 + $i
        $item = $rows[$i]
        $ws.Cells.Item($r, 2).Value2 = [string]$item.name
        $ws.Cells.Item($r, 3).Value2 = [string]$item.article
        $ws.Cells.Item($r, 4).Value2 = [double]$item.qty
        $ws.Cells.Item($r, 5).Value2 = [double]$item.price_cny
        if ($hasLead -and $item.lead_time) {
            $ws.Cells.Item($r, 3).Copy() | Out-Null
            $ws.Cells.Item($r, 12).PasteSpecial(-4122) | Out-Null
            $ws.Cells.Item($r, 12).Value2 = [string]$item.lead_time
        }
    }
    $excel.CalculateFull()
    if (Test-Path $env:KP_OUTPUT_PATH) { Remove-Item -Force $env:KP_OUTPUT_PATH }
    $wb.SaveAs($env:KP_OUTPUT_PATH, 51)
    $wb.Close($false)
} finally {
    $excel.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null
}
'''
    env = os.environ.copy()
    env["KP_JSON_PATH"] = json_path
    env["KP_TEMPLATE_PATH"] = template_path
    env["KP_OUTPUT_PATH"] = output_path
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Excel COM error: {res.stderr}\n{res.stdout}")
    finally:
        if os.path.exists(json_path):
            os.remove(json_path)


def main():
    parser = argparse.ArgumentParser(description="Формирование Excel КП из сделки и задачи Битрикс24")
    parser.add_argument("--deal-id", type=int, required=True, help="ID сделки в Битрикс24")
    parser.add_argument("--task-id", type=int, default=None, help="ID задачи (если не указан, ищется по сделке)")
    parser.add_argument("--template", default=DEFAULT_TEMPLATE, help="Путь к шаблону КП")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR, help="Папка сохранения готового КП")
    parser.add_argument("--variant", choices=["orig", "analog"], default="orig", help="Вариант: оригинал или аналог")
    parser.add_argument("--dry-run", action="store_true", help="Предпросмотр без сохранения файла")
    args = parser.parse_args()

    load_env()
    ctx = fetch_deal_context(args.deal_id, args.task_id)
    print(f"Сделка #{args.deal_id}: {ctx['deal'].get('TITLE')}")
    print(f"Клиент: {ctx['company_title']}")
    print(f"Задача #{ctx['task_id']}: {ctx['task'].get('title') or ctx['task'].get('TITLE')}")

    with tempfile.TemporaryDirectory() as tmpdir:
        messages, excel_files = fetch_task_messages_and_files(ctx["task_id"], tmpdir)
        if not excel_files:
            raise RuntimeError("В задаче не найден Excel-файл запроса КП")
        req_items = parse_request_excel(excel_files[0])

    quotes = parse_supplier_quotes(messages, ctx["task"].get("responsibleId", ""))
    rows, warnings = build_kp_rows(req_items, quotes, variant=args.variant)

    print("\n--- Распознанные позиции для КП ---")
    for i, r in enumerate(rows, start=1):
        print(f"  {i}. {r['name']} | Арт: {r['article']} | Кол-во: {r['qty']} | Цена (юань): {r['price_cny']}")

    if warnings:
        print("\n--- Предупреждения и пересчеты ---")
        for w in warnings:
            print(f"  [!] {w}")

    if quotes["analog"]:
        print("\n--- Обнаружена также альтернатива (Китай, 国产) ---")
        for a in quotes["analog"]:
            print(f"  - {a['raw']}")

    filename = derive_output_filename(ctx["deal"].get("TITLE", ""), ctx["company_title"], variant=args.variant)
    output_path = os.path.join(args.output_dir, filename)
    print(f"\nЦелевой файл: {output_path}")

    if args.dry_run:
        print("[DRY-RUN] Файл не сохранен.")
    else:
        fill_kp_template(args.template, output_path, rows)
        print("[OK] Файл успешно сформирован и сохранен.")


if __name__ == "__main__":
    main()
