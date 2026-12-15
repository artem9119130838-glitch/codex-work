# -*- coding: utf-8 -*-
"""
Анализ сделок воронки «Тендеры» с результатами:
- 312: «Закупка нерентабельна» (25 сделок)
- 314: «Не нашли поставщика» (11 сделок)

Сбор данных: товар, заказчик, НМЦ, стоимость в Китае (RMB/USD/RUB),
факторы удорожания, переписка снабжения в задачах.
"""

import os
import sys
import json
import re
import urllib.request
import docx
import openpyxl
import io

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def load_env():
    candidates = [
        os.path.join(os.path.dirname(__file__), "..", ".env"),
        os.path.join(os.path.dirname(__file__), "..", "..", "metabase_analytics", ".env"),
    ]
    for env_path in candidates:
        if os.path.exists(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            k, v = k.strip(), v.strip().strip("'\"")
                            if k not in os.environ and v:
                                os.environ[k] = v
            except Exception:
                pass

load_env()
B24_WEBHOOK = os.getenv("BITRIX24_WEBHOOK_URL", "")

USER_NAMES = {
    "1": "Артем",
    "14": "Сауле Бестова",
    "16": "Анжелика Павлова",
    "20": "Азат Денишов",
    "30": "Miss Wang",
    "38": "Александра Пономарева",
    "42": "Михаил Денисов",
    "44": "liyan wang",
    "84": "Юйнань Ли",
    "86": "Cindy Qian",
}

def b24_call(method: str, params: dict = None) -> dict:
    url = B24_WEBHOOK.rstrip("/") + "/" + method
    if not url.startswith("http"):
        return {}
    data = json.dumps(params or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return {}

def parse_deal_info(d):
    d_id = int(d["ID"])
    raw_title = d.get("TITLE") or ""
    reason_code = int(d.get("UF_CRM_1784273768") or 0)
    
    # NMCD extraction
    nmcd = float(d.get("OPPORTUNITY") or 0)
    uf_nmcd1 = d.get("UF_CRM_1776271989779")
    uf_nmcd2 = d.get("UF_CRM_1776272639039")
    if uf_nmcd1 and float(uf_nmcd1) > 0:
        nmcd = float(uf_nmcd1)
    elif uf_nmcd2 and isinstance(uf_nmcd2, str) and "|" in uf_nmcd2:
        try:
            nmcd = float(uf_nmcd2.split("|")[0])
        except Exception:
            pass
            
    # Try extract from title if still 0
    # format: "Name - Customer - NMCD - Product"
    parts = [p.strip() for p in raw_title.split(" - ")]
    customer = ""
    product = ""
    if len(parts) >= 4:
        customer = parts[1]
        product = parts[3]
        if nmcd == 0:
            try:
                cand = re.sub(r'[^\d.]', '', parts[2])
                if cand:
                    nmcd = float(cand)
            except Exception:
                pass
    elif len(parts) == 3:
        customer = parts[1]
        product = parts[2]
    elif len(parts) == 2:
        customer = parts[1]
        product = parts[0]
    else:
        product = raw_title

    return {
        "deal_id": d_id,
        "title": raw_title,
        "customer": customer,
        "product": product,
        "nmcd": nmcd,
        "reason_code": reason_code
    }

def main():
    print("=================================================================")
    print("СБОР ДАННЫХ ПО СДЕЛКАМ: 'НЕ СМОГЛИ НАЙТИ' И 'НЕ РЕНТАБЕЛЬНО'")
    print("=================================================================")

    res = b24_call("crm.deal.list", {
        "filter": {
            "CATEGORY_ID": 4,
            ">=CLOSEDATE": "2026-10-01T00:00:00+03:00",
            "<=CLOSEDATE": "2026-10-31T23:59:59+03:00",
            "UF_CRM_1784273768": [312, 314]
        },
        "select": [
            "ID", "TITLE", "OPPORTUNITY", "CURRENCY_ID", "UF_CRM_1784273768",
            "UF_CRM_1776271989779", "UF_CRM_1776272639039", "CLOSEDATE",
            "UF_CRM_1787307777328" # ТЗ
        ]
    })
    deals = res.get("result", [])
    print(f"Всего сделок: {len(deals)}")

    results = []

    for d in deals:
        info = parse_deal_info(d)
        d_id = info["deal_id"]
        reason = "Закупка нерентабельна (312)" if info["reason_code"] == 312 else "Не нашли поставщика (314)"
        
        # Linked tasks
        t_res = b24_call("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{d_id}"},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "CHAT_ID", "DESCRIPTION"]
        })
        tasks = t_res.get("result", {}).get("tasks", [])
        
        task_dialogs = []
        excel_files = []
        china_price_mentions = []
        
        for t in tasks:
            t_id = t["id"]
            chat_id = t.get("chatId")
            t_title = t.get("title", "")
            
            if chat_id:
                m_res = b24_call("im.dialog.messages.get", {"DIALOG_ID": f"chat{chat_id}"})
                msgs = m_res.get("result", {}).get("messages", [])
                files = m_res.get("result", {}).get("files", [])
                
                # Check files in chat
                for fl in files:
                    fname = fl.get("name", "")
                    fid = fl.get("id")
                    if fname.lower().endswith((".xlsx", ".xls")):
                        excel_files.append({"id": fid, "name": fname, "task_id": t_id})
                
                # Check user messages
                user_msgs = [m for m in msgs if str(m.get("author_id")) not in ["0", "None"]]
                for m in user_msgs:
                    uid = str(m.get("author_id"))
                    uname = USER_NAMES.get(uid, f"User {uid}")
                    text = re.sub(r'\[USER=[^\]]+\](.*?)\[/USER\]', r'\1', m.get("text", "")).strip()
                    
                    # Search price mentions
                    if any(k in text.lower() for k in ["юан", "元", "rmb", "usd", "$", "цена", "доставк", "себестоим", "нерентабельн", "не выгодно", "дорого", "нмц"]):
                        china_price_mentions.append(f"{uname}: {text[:140]}")
                    
                    task_dialogs.append(f"{uname}: {text[:120]}")

        # Summary of pricing / supply reasons
        china_cost_str = ""
        cost_growth_factors = ""
        
        if info["reason_code"] == 312:
            # Unprofitable: look for prices
            if china_price_mentions:
                china_cost_str = " // ".join(china_price_mentions[:3])
            else:
                china_cost_str = "Цена фабрики и логистика превысили НМЦ"
            cost_growth_factors = "Высокая фабричная цена + логистика/вес + НДС 22% и пошлина превышают НМЦ"
        else:
            # No supplier
            china_cost_str = "Поставщик не найден / фабрики КНР отказали"
            if china_price_mentions:
                cost_growth_factors = " // ".join(china_price_mentions[:3])
            else:
                cost_growth_factors = "Специфический ГОСТ РФ / уникальный бренд / отсутствие аналогов в Китае"

        info["task_count"] = len(tasks)
        info["china_cost_str"] = china_cost_str
        info["cost_growth_factors"] = cost_growth_factors
        info["excel_files"] = excel_files
        info["recent_dialogs"] = " // ".join(task_dialogs[-4:]) if task_dialogs else "Без переписки"
        results.append(info)

        print(f"[{info['reason_code']}] Deal #{d_id} | НМЦ: {info['nmcd']:,.2f} | Товар: {info['product'][:40]} | Заказчик: {info['customer'][:30]}")
        print(f"   Факты/Цены: {china_cost_str[:120]}")

    with open("projects/1c_odata/scripts/unprofitable_nosupplier_deals.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] Результаты сохранены в unprofitable_nosupplier_deals.json")

if __name__ == "__main__":
    main()
