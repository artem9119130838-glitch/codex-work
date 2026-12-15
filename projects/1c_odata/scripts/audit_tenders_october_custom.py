# -*- coding: utf-8 -*-
"""
Аудит сделок воронки «Тендеры» за октябрь 2026 года.
Анализирует сделки, привязанные задачи, комментарии и протоколы отклонения.
"""

import os
import sys
import json
import urllib.request
import urllib.error
from datetime import datetime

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
        print(f"[API ERROR] {method}: {e}", file=sys.stderr)
        return {}

def main():
    if not B24_WEBHOOK:
        print("Error: BITRIX24_WEBHOOK_URL not set")
        return

    # Check category 4 stages
    stages_res = b24_call("crm.dealcategory.stage.list", {"id": 4})
    stages_map = {s["STATUS_ID"]: s["NAME"] for s in stages_res.get("result", [])}
    print(f"Loaded stages for Category 4: {len(stages_map)}")
    for sid, sname in stages_map.items():
        print(f"  {sid}: {sname}")

    # 1. Deals created in Oct 2026
    start = 0
    created_deals = []
    while True:
        res = b24_call("crm.deal.list", {
            "filter": {
                "CATEGORY_ID": 4,
                ">=DATE_CREATE": "2026-10-01T00:00:00+03:00",
                "<=DATE_CREATE": "2026-10-31T23:59:59+03:00"
            },
            "select": [
                "ID", "TITLE", "STAGE_ID", "DATE_CREATE", "CLOSEDATE",
                "OPPORTUNITY", "CURRENCY_ID", "ASSIGNED_BY_ID", "CREATED_BY_ID",
                "COMPANY_ID", "CONTACT_ID", "UF_CRM_1784273768", "UF_CRM_1782228718348", "UF_CRM_1787307777328"
            ],
            "start": start
        })
        batch = res.get("result", [])
        if not batch:
            break
        created_deals.extend(batch)
        if len(batch) < 50:
            break
        start += len(batch)

    print(f"\nDeals created in Oct 2026: {len(created_deals)}")

    # 2. Deals closed in Oct 2026 (including those created earlier)
    start = 0
    closed_deals = []
    while True:
        res = b24_call("crm.deal.list", {
            "filter": {
                "CATEGORY_ID": 4,
                ">=CLOSEDATE": "2026-10-01T00:00:00+03:00",
                "<=CLOSEDATE": "2026-10-31T23:59:59+03:00"
            },
            "select": [
                "ID", "TITLE", "STAGE_ID", "DATE_CREATE", "CLOSEDATE",
                "OPPORTUNITY", "CURRENCY_ID", "ASSIGNED_BY_ID", "CREATED_BY_ID",
                "COMPANY_ID", "CONTACT_ID", "UF_CRM_1784273768", "UF_CRM_1782228718348", "UF_CRM_1787307777328"
            ],
            "start": start
        })
        batch = res.get("result", [])
        if not batch:
            break
        closed_deals.extend(batch)
        if len(batch) < 50:
            break
        start += len(batch)

    print(f"Deals with CLOSEDATE in Oct 2026: {len(closed_deals)}")

    # Print summary of created deals stages
    stage_counts = {}
    for d in created_deals:
        st = d.get("STAGE_ID")
        stage_counts[st] = stage_counts.get(st, 0) + 1
    print("\nBreakdown of deals CREATED in Oct 2026 by stage:")
    for st, cnt in stage_counts.items():
        print(f"  {st} ({stages_map.get(st, 'Unknown')}): {cnt}")

    # Print summary of closed deals stages
    closed_stage_counts = {}
    for d in closed_deals:
        st = d.get("STAGE_ID")
        closed_stage_counts[st] = closed_stage_counts.get(st, 0) + 1
    print("\nBreakdown of deals CLOSED in Oct 2026 by stage:")
    for st, cnt in closed_stage_counts.items():
        print(f"  {st} ({stages_map.get(st, 'Unknown')}): {cnt}")

def inspect_sample_deals():
    # Let's inspect all deals closed in Oct 2026 or created in Oct 2026 that have non-won status first, then a few WON deals
    print("\n--- Inspecting Deals ---")
    res = b24_call("crm.deal.list", {
        "filter": {
            "CATEGORY_ID": 4,
            ">=DATE_CREATE": "2026-10-01T00:00:00+03:00",
            "STAGE_ID": ["C4:LOSE", "C4:APOLOGY", "C4:UC_VSDEUH", "C4:EXECUTING", "C4:PREPAYMENT_INVOICE"]
        },
        "select": ["ID", "TITLE", "STAGE_ID", "OPPORTUNITY", "CURRENCY_ID", "CLOSEDATE", "DATE_CREATE", "UF_*", "COMPANY_ID"]
    })
    deals = res.get("result", [])
    print(f"Target stage deals created since Oct 1: {len(deals)}")
    for d in deals:
        print(f"Deal {d['ID']} | Stage: {d['STAGE_ID']} | Opp: {d.get('OPPORTUNITY')} | Title: {d.get('TITLE')}")
        # check linked tasks
        t_res = b24_call("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{d['ID']}"},
            "select": ["ID", "TITLE", "STATUS", "CREATED_DATE", "CLOSED_DATE", "RESPONSIBLE_ID", "DESCRIPTION", "COMMENTS_COUNT"]
        })
        tasks = t_res.get("result", {}).get("tasks", [])
        print(f"  Linked tasks count: {len(tasks)}")
        for t in tasks:
            print(f"    Task {t['id']}: {t['title']} (Status: {t['status']}, Responsible: {t['responsibleId']}, Comments: {t.get('commentsCount')})")

    # Also inspect CLOSED in Oct 2026 regardless of creation date with LOSE / UC_VSDEUH / APOLOGY
    res_closed = b24_call("crm.deal.list", {
        "filter": {
            "CATEGORY_ID": 4,
            ">=CLOSEDATE": "2026-10-01T00:00:00+03:00",
            "<=CLOSEDATE": "2026-10-31T23:59:59+03:00",
            "STAGE_ID": ["C4:LOSE", "C4:APOLOGY", "C4:UC_VSDEUH"]
        },
        "select": ["ID", "TITLE", "STAGE_ID", "OPPORTUNITY", "DATE_CREATE", "CLOSEDATE", "UF_*", "COMPANY_ID"]
    })
    closed_other = res_closed.get("result", [])
    print(f"\nDeals closed in Oct with LOSE/APOLOGY/UC_VSDEUH: {len(closed_other)}")
    for d in closed_other:
        print(f"Closed Deal {d['ID']} | Stage: {d['STAGE_ID']} | Created: {d.get('DATE_CREATE')[:10]} | Closed: {d.get('CLOSEDATE')[:10]} | Title: {d.get('TITLE')}")

def inspect_won_deals():
    print("\n--- Inspecting C4:WON Deals ---")
    res = b24_call("crm.deal.list", {
        "filter": {"CATEGORY_ID": 4, "STAGE_ID": "C4:WON", ">=DATE_CREATE": "2026-10-01T00:00:00+03:00"},
        "select": ["ID", "TITLE", "OPPORTUNITY", "UF_CRM_1784273768", "UF_CRM_1782228718348"]
    })
    won_deals = res.get("result", [])
    print(f"WON (Не взяли в работу) deals created in Oct: {len(won_deals)}")
    for d in won_deals[:10]:
        d_id = d['ID']
        t_res = b24_call("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{d_id}"},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "COMMENTS_COUNT"]
        })
        tasks = t_res.get("result", {}).get("tasks", [])
        print(f"Deal {d_id} | Reason: {d.get('UF_CRM_1784273768')} | Tasks count: {len(tasks)} | Title: {d.get('TITLE')[:70]}")
        for t in tasks:
            print(f"   Task {t['id']}: {t['title']} (status {t['status']})")
            # check comments
            c_res = b24_call("task.commentitem.getlist", [t['id']])
            comments = c_res.get("result", [])
            print(f"     Comments count: {len(comments)}")
            for c in comments:
                author_id = c.get("AUTHOR_ID")
                text = c.get("POST_MESSAGE", "").replace("\n", " ")[:100]
                print(f"       [{author_id}]: {text}")

def inspect_lose_and_canceled_details():
    print("\n--- Inspecting LOSE & CANCELED Deals Details ---")
    res = b24_call("crm.deal.list", {
        "filter": {
            "CATEGORY_ID": 4,
            ">=CLOSEDATE": "2026-10-01T00:00:00+03:00",
            "<=CLOSEDATE": "2026-10-31T23:59:59+03:00",
            "STAGE_ID": ["C4:LOSE", "C4:APOLOGY", "C4:UC_VSDEUH"]
        },
        "select": ["ID", "TITLE", "STAGE_ID", "OPPORTUNITY", "CURRENCY_ID", "DATE_CREATE", "CLOSEDATE", "UF_CRM_1784273768", "COMPANY_ID", "CONTACT_ID"]
    })
    deals = res.get("result", [])
    print(f"Total target closed deals: {len(deals)}")
    for d in deals:
        d_id = d["ID"]
        print(f"\n==================================================")
        print(f"DEAL ID: {d_id} | Stage: {d['STAGE_ID']} | Opp: {d.get('OPPORTUNITY')} {d.get('CURRENCY_ID')} | Title: {d.get('TITLE')}")
        print(f"Reason Code: {d.get('UF_CRM_1784273768')} | Created: {d.get('DATE_CREATE')} | Closed: {d.get('CLOSEDATE')}")

        # Deal fields detailed (to see if files attached to deal)
        d_full = b24_call("crm.deal.get", {"id": d_id}).get("result", {})
        # check all UF fields with files
        uf_files = {k: v for k, v in d_full.items() if k.startswith("UF_") and v and isinstance(v, (dict, list))}
        if uf_files:
            print(f"  Deal UF File Fields: {uf_files}")

        # Check timeline comments on deal
        timeline = b24_call("crm.timeline.comment.list", {"filter": {"ENTITY_ID": d_id, "ENTITY_TYPE": "deal"}})
        t_comments = timeline.get("result", [])
        print(f"  Deal Timeline Comments: {len(t_comments)}")
        for tc in t_comments:
            print(f"    Comment by {tc.get('AUTHOR_ID')}: {tc.get('COMMENT')[:150]} (files: {tc.get('FILES')})")

        # Check linked tasks
        t_res = b24_call("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{d_id}"},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "COMMENTS_COUNT", "DESCRIPTION"]
        })
        tasks = t_res.get("result", {}).get("tasks", [])
        print(f"  Linked Tasks: {len(tasks)}")
        for t in tasks:
            t_id = t["id"]
            print(f"  -> Task {t_id}: {t['title']} | Status: {t['status']} | Resp: {t['responsibleId']}")
            if t.get("description"):
                print(f"     Desc: {t['description'][:150]}...")
            # Comments
            c_res = b24_call("task.commentitem.getlist", [t_id])
            comments = c_res.get("result", [])
            print(f"     Comments ({len(comments)}):")
            for c in comments:
                author = c.get("AUTHOR_ID")
                post = c.get("POST_MESSAGE", "")
                files = c.get("ATTACHED_OBJECTS")
                print(f"       [{author}]: {post[:200]}")
                if files:
                    print(f"         ATTACHED FILES: {files}")

def debug_task_and_deal_chat():
    print("\n--- DEBUG TASK & CHAT ---")
    t_id = 4684
    res = b24_call("tasks.task.get", {"taskId": t_id, "select": ["*", "UF_*"]})
    task_data = res.get("result", {}).get("task", {})
    print(f"Task {t_id} keys: {list(task_data.keys())}")
    for k in ["title", "description", "forumTopicId", "chatId", "ufTaskWebdavFiles", "commentsCount"]:
        print(f"  {k}: {task_data.get(k)}")

    ft_id = task_data.get("forumTopicId")
    if ft_id:
        fm_res = b24_call("task.commentitem.getlist", {"TASKID": t_id})
        print(f"task.commentitem.getlist with dict: {fm_res}")
        fm_res2 = b24_call("task.commentitem.getlist", [t_id])
        print(f"task.commentitem.getlist with list: {fm_res2}")

    # Check deal files for Deal 2259
    d_res = b24_call("crm.deal.get", {"id": 2259})
    d_data = d_res.get("result", {})
    for k, v in d_data.items():
        if k.startswith("UF_CRM_") and v:
            print(f"Deal 2259 field {k}: {v}")

    # Check deal 2406 as well
    d_res2 = b24_call("crm.deal.get", {"id": 2406})
    d_data2 = d_res2.get("result", {})
    for k, v in d_data2.items():
        if k.startswith("UF_CRM_") and v:
            print(f"Deal 2406 field {k}: {v}")

    # Check deal chat or activities
    act_res = b24_call("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 2, "OWNER_ID": 2259}})
    print(f"CRM activities count for deal 2259: {len(act_res.get('result', []))}")
    for a in act_res.get("result", []):
        print(f"  Activity {a.get('ID')}: {a.get('TYPE_ID')} | {a.get('SUBJECT')} | {a.get('DESCRIPTION')[:100] if a.get('DESCRIPTION') else ''}")

    # Check if there is an IM chat for Deal 2259 or Task 4684
    # B24 im.chat.get / im.dialog.messages.get with ENTITY_TYPE / ENTITY_ID
    # In B24 CRM, deal chat is often chat with entity_type='CRM' and entity_id='DEAL|2259' or similar
    im_chats = b24_call("im.chat.get", {"ENTITY_TYPE": "CRM", "ENTITY_ID": "DEAL|2259"})
    print(f"im.chat.get DEAL|2259: {im_chats}")
    im_chats2 = b24_call("im.chat.get", {"ENTITY_TYPE": "TASKS", "ENTITY_ID": str(t_id)})
    print(f"im.chat.get TASKS|{t_id}: {im_chats2}")

def debug_chats_and_fields():
    print("\n--- FIELD LABELS ---")
    uf_list = b24_call("crm.deal.userfield.list", {})
    uf_map = {}
    for f in uf_list.get("result", []):
        name = f.get("FIELD_NAME")
        label = f.get("EDIT_FORM_LABEL")
        if isinstance(label, dict):
            label = label.get("ru") or label.get("en")
        uf_map[name] = label

    for fld in ["UF_CRM_1785473761455", "UF_CRM_1787024458735", "UF_CRM_1787205274621", "UF_CRM_1787307777328", "UF_CRM_1784273768"]:
        print(f"  {fld}: {uf_map.get(fld)}")

    print("\n--- CHAT MESSAGES ---")
    # Deal chat 7682
    msg_deal = b24_call("im.dialog.messages.get", {"DIALOG_ID": "chat7682"})
    msgs = msg_deal.get("result", {}).get("messages", [])
    files = msg_deal.get("result", {}).get("files", [])
    print(f"Deal chat 7682 messages: {len(msgs)}, files: {len(files)}")
    for m in msgs:
        print(f"  [{m.get('author_id')}]: {m.get('text')[:200]}")
    for fl in files:
        print(f"  FILE in deal chat: {fl.get('name')} | url: {fl.get('urlDownload') or fl.get('urlShow')}")

    # Task chat 7406
    msg_task = b24_call("im.dialog.messages.get", {"DIALOG_ID": "chat7406"})
    msgs_t = msg_task.get("result", {}).get("messages", [])
    files_t = msg_task.get("result", {}).get("files", [])
    print(f"\nTask chat 7406 messages: {len(msgs_t)}, files: {len(files_t)}")
    for m in msgs_t:
        print(f"  [{m.get('author_id')}]: {m.get('text')[:200]}")
    for fl in files_t:
        print(f"  FILE in task chat: {fl.get('name')} | url: {fl.get('urlDownload') or fl.get('urlShow')}")

def print_all_uf_labels():
    res = b24_call("crm.deal.userfield.list", {})
    for f in res.get("result", []):
        fid = f.get("ID")
        fname = f.get("FIELD_NAME")
        if fname.startswith("UF_CRM_178"):
            det = b24_call("crm.deal.userfield.get", {"id": fid}).get("result", {})
            lbl = det.get("EDIT_FORM_LABEL", {}).get("ru")
            utype = f.get("USER_TYPE_ID")
            print(f"{fname} (ID {fid}): {lbl} [{utype}]")

def test_deal_tasks_chat(deal_id=2259):
    print(f"\n--- ALL TASKS & CHATS FOR DEAL {deal_id} ---")
    t_res = b24_call("tasks.task.list", {
        "filter": {"UF_CRM_TASK": f"D_{deal_id}"},
        "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "CREATED_DATE", "CLOSED_DATE", "CHAT_ID", "DESCRIPTION"]
    })
    tasks = t_res.get("result", {}).get("tasks", [])
    for t in tasks:
        t_id = t["id"]
        chat_id = t.get("chatId")
        print(f"\nTask {t_id}: {t['title']} | Resp: {t.get('responsibleId')} | ChatId: {chat_id}")
        desc = t.get("description", "").strip()
        if desc:
            print(f"  Description: {desc[:200]}")
        if chat_id:
            msg_res = b24_call("im.dialog.messages.get", {"DIALOG_ID": f"chat{chat_id}"})
            msgs = msg_res.get("result", {}).get("messages", [])
            files = msg_res.get("result", {}).get("files", [])
            user_msgs = [m for m in msgs if m.get("author_id") not in [0, "0", None]]
            print(f"  Total chat messages: {len(msgs)}, User messages: {len(user_msgs)}, Files: {len(files)}")
            for m in user_msgs:
                print(f"    User {m.get('author_id')}: {m.get('text')[:200]}")
            for fl in files:
                print(f"    File: {fl.get('name')} | id: {fl.get('id')} | url: {fl.get('urlDownload') or fl.get('urlShow')}")

def inspect_all_closed_non_won():
    print("\n=======================================================")
    print("АНАЛИЗ ВСЕХ СДЕЛОК СО СТАТУСАМИ LOSE, APOLOGY, UC_VSDEUH ЗА ОКТЯБРЬ 2026")
    print("=======================================================")

    # Get all deals closed in Oct 2026 with LOSE, APOLOGY, UC_VSDEUH
    res = b24_call("crm.deal.list", {
        "filter": {
            "CATEGORY_ID": 4,
            ">=CLOSEDATE": "2026-10-01T00:00:00+03:00",
            "<=CLOSEDATE": "2026-10-31T23:59:59+03:00",
            "STAGE_ID": ["C4:LOSE", "C4:APOLOGY", "C4:UC_VSDEUH"]
        },
        "select": [
            "ID", "TITLE", "STAGE_ID", "OPPORTUNITY", "CURRENCY_ID", "DATE_CREATE", "CLOSEDATE",
            "UF_CRM_1784273768", "COMPANY_ID", "CONTACT_ID",
            "UF_CRM_1787205274621", "UF_CRM_1787024458735", "UF_CRM_1787307777328"
        ]
    })
    deals = res.get("result", [])
    print(f"Всего найдено таких сделок: {len(deals)}")

    for d in deals:
        d_id = d["ID"]
        title = d.get("TITLE")
        stage = d.get("STAGE_ID")
        opp = d.get("OPPORTUNITY")
        curr = d.get("CURRENCY_ID")
        reason_code = d.get("UF_CRM_1784273768")
        res_file = d.get("UF_CRM_1787205274621") # Результат (протокол)
        docs_file = d.get("UF_CRM_1787024458735") # Документы на подачу

        print(f"\n-------------------------------------------------------------")
        print(f"Сделка #{d_id} | Стадия: {stage} | Сумма: {opp} {curr}")
        print(f"Название: {title}")
        print(f"Код причины: {reason_code} | Поле Результат (файл): {res_file is not None}")
        if res_file:
            print(f"   Файл в Результат: {res_file}")

        # Linked tasks
        t_res = b24_call("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{d_id}"},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "CHAT_ID", "DESCRIPTION", "CREATED_DATE", "CLOSED_DATE"]
        })
        tasks = t_res.get("result", {}).get("tasks", [])
        print(f"Привязанных задач: {len(tasks)}")
        for t in tasks:
            t_id = t["id"]
            chat_id = t.get("chatId")
            print(f"  * Задача {t_id}: {t['title']} (Статус: {t['status']}, Отв: {t['responsibleId']}, ChatId: {chat_id})")
            
            # Check chat messages and files
            if chat_id:
                m_res = b24_call("im.dialog.messages.get", {"DIALOG_ID": f"chat{chat_id}"})
                msgs = m_res.get("result", {}).get("messages", [])
                files = m_res.get("result", {}).get("files", [])
                user_msgs = [m for m in msgs if str(m.get("author_id")) not in ["0", "None"]]
                if user_msgs:
                    print(f"    [Сообщения в чате задачи {t_id}]:")
                    for um in user_msgs:
                        print(f"      - От {um.get('author_id')}: {um.get('text')[:180]}")
                if files:
                    print(f"    [Файлы в чате задачи {t_id}]:")
                    for f in files:
                        print(f"      - {f.get('name')} (id: {f.get('id')})")

import docx
import io
import re

def extract_docx_text(file_bytes):
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        lines = []
        for p in doc.paragraphs:
            txt = p.text.strip()
            if txt:
                lines.append(txt)
        for t in doc.tables:
            for row in t.rows:
                row_cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                if any(row_cells):
                    lines.append(" | ".join(row_cells))
        return "\n".join(lines)
    except Exception as e:
        return f"[Docx parse error: {e}]"

def analyze_all_closed_october_deals():
    print("=====================================================================")
    print("ГЛУБОКИЙ АУДИТ ЗАКРЫТЫХ ТЕНДЕРНЫХ СДЕЛОК ЗА ОКТЯБРЬ 2026 ГОДА")
    print("=====================================================================")

    # 1. Distribution of all closed deals in Oct 2026
    all_closed = []
    start = 0
    while True:
        res = b24_call("crm.deal.list", {
            "filter": {
                "CATEGORY_ID": 4,
                ">=CLOSEDATE": "2026-10-01T00:00:00+03:00",
                "<=CLOSEDATE": "2026-10-31T23:59:59+03:00",
                "STAGE_SEMANTIC_ID": ["S", "F"]
            },
            "select": ["ID", "TITLE", "STAGE_ID", "OPPORTUNITY", "CURRENCY_ID", "DATE_CREATE", "CLOSEDATE", "UF_CRM_1784273768"],
            "start": start
        })
        batch = res.get("result", [])
        if not batch:
            break
        all_closed.extend(batch)
        if len(batch) < 50:
            break
        start += len(batch)

    print(f"\nВсего закрытых сделок за октябрь 2026: {len(all_closed)}")
    
    # Reason map
    res_uf = b24_call("crm.deal.userfield.get", {"id": 588})
    reasons_dict = {i["ID"]: i["VALUE"] for i in res_uf.get("result", {}).get("LIST", [])}

    # Group by stage and reason
    by_stage = {}
    for d in all_closed:
        st = d.get("STAGE_ID")
        rcode = d.get("UF_CRM_1784273768")
        rtext = reasons_dict.get(rcode, f"Без причины / Код {rcode}")
        by_stage.setdefault(st, {})
        by_stage[st][rtext] = by_stage[st].get(rtext, 0) + 1

    print("\nРаспределение причин закрытия по стадиям:")
    for st, rdict in by_stage.items():
        print(f"\nСтадия {st} (всего {sum(rdict.values())}):")
        for rtext, cnt in sorted(rdict.items(), key=lambda x: x[1], reverse=True):
            print(f"  - {rtext}: {cnt}")

    # 2. Detailed audit of LOSE, APOLOGY, UC_VSDEUH deals
    target_deals = [d for d in all_closed if d.get("STAGE_ID") in ["C4:LOSE", "C4:APOLOGY", "C4:UC_VSDEUH"]]
    print(f"\n=====================================================================")
    print(f"ДЕТАЛЬНЫЙ РАЗБОР 12 КЛЮЧЕВЫХ ЗАКРЫТЫХ СДЕЛОК (LOSE, APOLOGY, UC_VSDEUH)")
    print(f"=====================================================================")

    details_report = []

    for d in target_deals:
        d_id = int(d["ID"])
        stage_id = d.get("STAGE_ID")
        opp = float(d.get("OPPORTUNITY") or 0)
        curr = d.get("CURRENCY_ID") or "RUB"
        raw_title = d.get("TITLE") or ""
        reason_code = d.get("UF_CRM_1784273768")
        reason_title = reasons_dict.get(reason_code, f"Не указана (Код {reason_code})")

        # Parse title: mask is often "[Chinese/Model] - [Customer] - [Sum] - [Product]" or similar
        # E.g. "钻孔和铣削工具的供应 - Акционерное общество «Корпорация «Московский институт теплотехники» (АО «Корпорация «МИТ») - 651256.3 - Поставка инструмента для сверления и фрезерования"
        parts = [p.strip() for p in raw_title.split(" - ")]
        customer = ""
        product = ""
        if len(parts) >= 4:
            customer = parts[1]
            product = parts[3]
        elif len(parts) == 3:
            customer = parts[1]
            product = parts[2]
        elif len(parts) == 2:
            customer = parts[1]
            product = parts[0]
        else:
            product = raw_title

        # Get full deal item to check files
        item_res = b24_call("crm.item.get", {"entityTypeId": 2, "id": d_id})
        item_data = item_res.get("result", {}).get("item", {})
        res_file_info = item_data.get("ufCrm_1787205274621") # Результат (протокол)

        protocol_attached = False
        protocol_filename = ""
        protocol_content_summary = ""

        if res_file_info and isinstance(res_file_info, dict):
            protocol_attached = True
            url_machine = res_file_info.get("urlMachine")
            if url_machine:
                try:
                    with urllib.request.urlopen(url_machine, timeout=30) as resp:
                        file_data = resp.read()
                        hdr_disp = resp.headers.get("Content-Disposition", "")
                        match_fn = re.search(r'filename="([^"]+)"', hdr_disp)
                        if match_fn:
                            protocol_filename = match_fn.group(1)
                        else:
                            protocol_filename = f"protocol_{d_id}.bin"

                        # Parse docx/pdf
                        if protocol_filename.lower().endswith((".docx", ".doc")):
                            text = extract_docx_text(file_data)
                        elif protocol_filename.lower().endswith(".pdf"):
                            text = "[PDF файл]"
                        else:
                            text = extract_docx_text(file_data) # attempt docx
                        
                        # Find rejection / decision lines in text
                        clean_lines = [l for l in text.split("\n") if l.strip()]
                        # Search key decision points
                        rejection_snippets = []
                        for l in clean_lines:
                            if any(k in l.lower() for k in ["отклон", "отказ", "не соответств", "победител", "признан", "15.8.5", "ошиб", "допуск", "решение комиссии"]):
                                rejection_snippets.append(l)
                        
                        protocol_content_summary = " | ".join(rejection_snippets[:5])
                        if not protocol_content_summary:
                            protocol_content_summary = " | ".join(clean_lines[:4])
                except Exception as e:
                    protocol_content_summary = f"[Ошибка загрузки/парсинга: {e}]"

        # Check linked tasks and messages
        t_res = b24_call("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{d_id}"},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "CHAT_ID", "DESCRIPTION", "CREATED_DATE"]
        })
        tasks = t_res.get("result", {}).get("tasks", [])
        
        task_events = []
        for t in tasks:
            t_id = t["id"]
            chat_id = t.get("chatId")
            t_title = t.get("title", "")
            
            # Short summary of task title
            short_t_title = t_title.split(" - ")[0]
            
            if chat_id:
                m_res = b24_call("im.dialog.messages.get", {"DIALOG_ID": f"chat{chat_id}"})
                msgs = m_res.get("result", {}).get("messages", [])
                user_msgs = [m for m in msgs if str(m.get("author_id")) not in ["0", "None"]]
                for m in user_msgs[-3:]: # last 3 messages
                    u_id = str(m.get("author_id"))
                    u_name = USER_NAMES.get(u_id, f"User {u_id}")
                    clean_txt = re.sub(r'\[USER=[^\]]+\](.*?)\[/USER\]', r'\1', m.get("text", "")).strip()
                    task_events.append(f"[{short_t_title}] {u_name}: {clean_txt[:100]}")

        # If no user messages, note automated tasks
        if not task_events:
            task_events.append(f"Задач: {len(tasks)} (автоматические статусы, переписка отсутствует)")

        event_str = " // ".join(task_events[:3])

        details_report.append({
            "deal_id": d_id,
            "title": raw_title,
            "stage_id": stage_id,
            "customer": customer,
            "product": product,
            "opportunity": opp,
            "currency": curr,
            "reason_title": reason_title,
            "reason_code": reason_code,
            "task_events": event_str,
            "protocol_attached": protocol_attached,
            "protocol_filename": protocol_filename,
            "protocol_summary": protocol_content_summary
        })

        print(f"\nСделка #{d_id}: {product} | Заказчик: {customer} | Сумма: {opp:,.2f} {curr}")
        print(f"  Стадия: {stage_id} | Причина: {reason_title}")
        print(f"  События в задачах: {event_str[:150]}")
        print(f"  Протокол прикреплен: {'ДА' if protocol_attached else 'НЕТ'}")
        if protocol_attached:
            print(f"  Имя файла протокола: {protocol_filename}")
            print(f"  Суть протокола: {protocol_content_summary[:200]}")

    # Save to JSON for report building
    out_json_path = os.path.join(os.path.dirname(__file__), "tenders_october_audit_results.json")
    with open(out_json_path, "w", encoding="utf-8") as f:
        json.dump({
            "total_created_oct": 104,
            "total_closed_oct": len(all_closed),
            "by_stage": by_stage,
            "target_deals": details_report
        }, f, ensure_ascii=False, indent=2)
    print(f"\n[OK] Результаты сохранены в {out_json_path}")

import pypdf

def extract_exact_protocol_details():
    deals_info = [
        (2259, "АО «Корпорация «МИТ»", "Поставка инструмента для сверления и фрезерования"),
        (2263, "ФКП «НПЦ «ДЕЛЬТА»", "Поставка оптических сетевых карт"),
        (2406, "ФГУП «СПО «Аналитприбор»", "Поставка токарного патрона с комплектом кулачков"),
        (2474, "АО «ОКБ «ФАКЕЛ»", "Поставка источников питания"),
        (2486, "АО «РРЗ - РУСАУДИО»", "Поставка этикетки Brady")
    ]

    for d_id, cust, prod in deals_info:
        item_res = b24_call("crm.item.get", {"entityTypeId": 2, "id": d_id})
        res_f = item_res.get("result", {}).get("item", {}).get("ufCrm_1787205274621", {})
        url_m = res_f.get("urlMachine")
        if not url_m:
            print(f"Deal {d_id}: No urlMachine")
            continue
        try:
            with urllib.request.urlopen(url_m) as resp:
                content = resp.read()
                cd = resp.headers.get("Content-Disposition", "")
                match_fn = re.search(r'filename="([^"]+)"', cd)
                fn = match_fn.group(1) if match_fn else "unknown"
                print(f"\n=======================================================")
                print(f"Сделка #{d_id} | {cust} | {prod}")
                print(f"Файл: {fn} ({len(content)} байт)")
                print(f"=======================================================")

                text = ""
                if fn.lower().endswith(".pdf"):
                    reader = pypdf.PdfReader(io.BytesIO(content))
                    text = "\n".join([page.extract_text() or "" for page in reader.pages])
                else:
                    doc = docx.Document(io.BytesIO(content))
                    p_text = [p.text for p in doc.paragraphs if p.text.strip()]
                    t_text = [" | ".join([c.text.strip().replace("\n", " ") for c in row.cells]) for t in doc.tables for row in t.rows]
                    text = "\n".join(p_text + t_text)

                lines = [l.strip() for l in text.split("\n") if l.strip()]
                print(f"Всего строк в документе: {len(lines)}")
                
                # Print lines containing critical keywords
                decision = []
                for l in lines:
                    if any(k in l.lower() for k in [
                        "отклон", "отказ", "не допущ", "несоответств", "победител",
                        "признан", "15.8.5", "решение комиссии", "первое место",
                        "единствен", "допуск", "ци линь", "китай", "руб"
                    ]):
                        decision.append(l)

                print("ВЫДЕРЖКИ ИЗ ПРОТОКОЛА:")
                for s in decision[:15]:
                    print("  *", s[:200])

        except Exception as e:
            print(f"Ошибка чтения протокола сделки {d_id}: {e}")

def inspect_pdf_scans():
    for d_id in [2263, 2474]:
        item_res = b24_call("crm.item.get", {"entityTypeId": 2, "id": d_id})
        res_f = item_res.get("result", {}).get("item", {}).get("ufCrm_1787205274621", {})
        url_m = res_f.get("urlMachine")
        with urllib.request.urlopen(url_m) as resp:
            data = resp.read()
            reader = pypdf.PdfReader(io.BytesIO(data))
            print(f"Deal {d_id}: pages={len(reader.pages)}")
            for i, page in enumerate(reader.pages):
                txt = page.extract_text() or ""
                imgs = len(page.images)
                print(f"  Page {i}: text_len={len(txt)}, images={imgs}")
                if txt.strip():
                    print(f"    Text: {txt.strip()[:200]}")
                # save image if scan
                if imgs > 0:
                    for img_name, img_obj in page.images.items():
                        out_img = f"projects/1c_odata/scripts/deal_{d_id}_p{i}_{img_name}"
                        with open(out_img, "wb") as f_img:
                            f_img.write(img_obj.data)
                        print(f"    Saved image: {out_img} ({len(img_obj.data)} bytes)")

if __name__ == "__main__":
    inspect_pdf_scans()
