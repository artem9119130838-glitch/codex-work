# -*- coding: utf-8 -*-
"""
Отчет по закрытым сделкам АСТ ГОЗ (Александра Пономарева) за последние 3 месяца:
- Лист 1: Сделки, по которым была подача и ЕСТЬ протокол (определения победителя / отклонения участников)
- Лист 2: Сделки, по которым была подача и НЕТ протокола
- Отдельный подсчет сделок, обработанных снабжением и переданных Александре для подачи, но не поданных.
"""

import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

sys.path.insert(0, os.path.dirname(__file__))
from audit_tender_sla_compliance import b24_call

PORTAL_BASE = "https://b24-g4wfjq.bitrix24.ru"
ALEKSANDRA_ID = "38"
PIPELINE_CREATOR_ID = "1"
SUPPLY_USER_IDS = {"20", "30", "44", "84", "86"}

REASON_LABELS = {
    "306": "Национальный режим (запрет)",
    "308": "Требуется товар российского происхождения",
    "310": "Эквивалент не допускается",
    "312": "Закупка нерентабельна",
    "314": "Не нашли поставщика",
    "316": "Не получили коммерческое предложение",
    "318": "Получили коммерческое предложение слишком поздно",
    "320": "Коммерческое предложение не соответствует требованиям",
    "322": "Не успели подготовить заявку",
    "324": "Не успели подать заявку",
    "326": "Проиграли по цене",
    "328": "Заявка отклонена из-за ошибок заполнения",
    "330": "Проиграли по неценовым критериям",
    "332": "Откатная схема была, мимо",
    "334": "Запрет на экспорт из Китая",
    "336": "Недостаточный срок поставки",
    "406": "Не предоставили тех. данные, шильду",
    "408": "Заказчик не выкупает весь объем",
    "410": "Не соответствуют трудозатраты к НМЦ и прибыли",
    "412": "Снабжение нашли ТОЛЬКО ОДНОГО поставщика",
    "414": "Нужны специфические документы",
}

# Verified protocol analysis (from downloaded PDF/DOCX/scans in UF_CRM_1787205274621)
PROTOCOL_VERIFIED = {
    "2406": ("Да", "Проигрыш по цене: победителем признан Участник 2 (заявка приемлема, удовлетворяет требованиям извещения)."),
    "2474": ("Да", "Заявка № 91850 отклонена по п. 15.8.5 (3) (несоответствие требованиям: в графе 6 указаны «не менее/не более», неверные размеры аккумулятора и клемм); победитель — заявка № 15832 (1 022 848 руб.)."),
    "2486": ("Да", "Заявка № 43538 отклонена по п. 4.13.13 (4) (поставка эквивалента не допустима); допущены № 51470 и № 11089 (назначена переторжка)."),
    "2528": ("Да", "Единственная заявка отклонена по п. 4.12.15 (несоответствие требованиям документации); закупка признана несостоявшейся."),
    "2574": ("Да", "Проигрыш по цене: допущено 20 участников, победителем признана заявка № 98513 с ценой 199 079 руб."),
    "2576": ("Да", "Заявка ООО «Ци Линь» отклонена по п. 21.3 (в КП указан отдельный внешний вентилятор, не установленный на валу двигателя); договор с единственным допущенным участником ООО «Эндрайв»."),
    "2640": ("Да", "Заявка ИНУ 35355 отклонена по п. 2.14.13 (3) (несоответствие требованиям); допущены № 39148 и № 10700 (назначена переторжка)."),
    "2644": ("Да", "Заявка № 63185 отклонена по п. 4.13.13 (3) (продукция не соответствует техническим параметрам разд. 9); допущены 5 участников (назначена переторжка)."),
    "2666": ("Нет", "[Приложен скриншот ЭТП вместо протокола]: В результате подведения итогов принято решение завершить процедуру без заключения договора."),
    "2678": ("Нет", "[Приложено уведомление ЭТП вместо протокола]: Заявка ООО «ЦИ ЛИНЬ» не соответствует по составу, содержанию и оформлению."),
    "2680": ("Да", "Заявка № 21420 отклонена по п. 4.13.13 (3) (несоответствие продукции/условий разд. 8-9 и п. 12); договор с единственным допущенным участником № 60807 (1 323 143,68 руб.)."),
    "2720": ("Да", "Заявка ООО «Ци Линь» (№ 27915) отклонена по пп. (1) и (4) п. 4.12.9 (характеристики в тех. предложении не соответствуют ТЗ)."),
    "2726": ("Да", "Единственная заявка № 25226 отклонена по п. 4.13.13 (3) (предложен эквивалент НС2А-IC102-C вместо HC2-IC105, длина кабеля 2 м вместо 5 м); закупка несостоявшаяся."),
    "2732": ("Да", "Заявка № 60057 отклонена по п. 4.13.13 (3) (несоответствие продукции/условий разд. 8-9 и п. 12); договор с единственным допущенным участником № 57744 (575 000 руб.)."),
    "2768": ("Да", "Заявка Участника 2 (№ 50564) отклонена (диаметры патрона не соответствуют разд. III, отсутствует документ по пп. 7 п. 4.2.2); договор с единственным допущенным Участником 1 (№ 47098, 612 848,70 руб.)."),
    "2778": ("Да", "Проигрыш по цене (после переторжки): допущены все 3 участника, победителем признан участник № 47093 с ценой 603 623,82 руб."),
    "2816": ("Да", "Единственная заявка № 90882 отклонена по п. 4.12.7 (3) (несоответствие предлагаемой продукции и условий исполнения); отказ от проведения закупки."),
    "2870": ("Да", "Проигрыш по цене: допущены 4 участника, победителем признан участник № 77901 с ценой 748 000 руб."),
    "3142": ("Да", "Заявка № 28811 отклонена по п. 2.14.13 (3) (гарантийный срок меньше 5 лет, несоответствие разд. 7); победитель — участник № 19546 (1 208 800 руб.)."),
    "3182": ("Да", "Единственная заявка отклонена по п. 11.9.1 (7) (несоответствие требованиям); принято решение о закупке у единственного поставщика."),
    "3184": ("Да", "Проигрыш по цене: ООО «ЦИ ЛИНЬ» (№ 65805) допущено, победителем признано ООО «ФИЛЬТРАЦИОННЫЕ ТЕХНОЛОГИИ»."),
    "3242": ("Да", "Заявка № 91961 (Китай) отклонена по п. 15.8.5 (3) (мощность 3 кВт < 3,9 кВт, АКБ 120 Ач < 210 Ач, скорость 15 км/ч < 19 км/ч); победитель — № 22190 (2 627 880 руб.)."),
    "3294": ("Да", "Проигрыш по цене: ООО «ЦИ ЛИНЬ» заняло 2-е место (1 026 753,09 руб.), победитель — ООО «Три Клевера» (982 390,54 руб.)."),
    "3314": ("Да", "Заявка одного из участников отклонена по п. 2.14.13 (3) / п. 4.32; победителем по позициям 1-9 признан участник № 82106 (1 610 278 руб.)."),
    "3322": ("Нет", "[Приложено уведомление ЭТП вместо протокола]: Несоответствие участника закупки требованиям документации (место по итогам: 3)."),
    "3350": ("Да", "Заявки № 38715, 14015, 96488 отклонены по п. 4.13.13 (4) (несоответствие в части страны происхождения товара); договор с единственным допущенным участником № 59334 (1 090 000 руб.)."),
    "3392": ("Да", "Проигрыш по цене: допущены 4 заявки, победителем признан участник № 68175."),
    "3404": ("Да", "Проигрыш по цене: ООО «ЦИ ЛИНЬ» (№ 43103) заняло 8-е место (1 117 126,51 руб.), победитель — ООО «СОГЛАШЕНИЕ» (921 609,91 руб.)."),
    "3442": ("Да", "Обе заявки отклонены: № 1 по п. 4.12.8 (3) (нет описания товара в поз. 2), № 2 по п. 4.12.8 (1) (нет заявки по форме разд. 7); закупка у единственного поставщика."),
    "3470": ("Да", "Проигрыш по цене: победителем признан участник № 33557 с ценой 497 500 руб."),
    "3544": ("Да", "Заявка ООО «ЦИ ЛИНЬ» отклонена по п. 15.8.5 (аналоги не допускаются — требуется Septentrio mosaic-X5, несоответствие интерфейсов/питания); договор с ООО «Микросан» (1 250 036,15 руб.)."),
}


def fetch_all_deals(since_iso: str):
    deals = []
    start = 0
    while True:
        res = b24_call("crm.deal.list", {
            "filter": {
                "CATEGORY_ID": 4,
                "ASSIGNED_BY_ID": ALEKSANDRA_ID,
                "CREATED_BY_ID": PIPELINE_CREATOR_ID,
                ">=DATE_CREATE": since_iso,
            },
            "select": [
                "ID", "TITLE", "STAGE_ID", "DATE_CREATE", "CLOSEDATE",
                "UF_CRM_1784273768", "UF_CRM_1787205274621", "UF_CRM_1787024458735"
            ],
            "order": {"ID": "ASC"},
            "start": start
        })
        batch = res.get("result", [])
        if not batch:
            break
        deals.extend(batch)
        if len(batch) < 50:
            break
        start += len(batch)
    return deals


def fetch_all_tasks(since_iso: str):
    tasks = []
    start = 0
    while True:
        res = b24_call("tasks.task.list", {
            "filter": {">=CREATED_DATE": since_iso},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "UF_CRM_TASK"],
            "start": start
        })
        batch = res.get("result", {}).get("tasks", [])
        if not batch:
            break
        tasks.extend(batch)
        if len(batch) < 50:
            break
        start += len(batch)
    return tasks


def build_excel(with_proto, without_proto, out_path):
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "С протоколом"
    ws2 = wb.create_sheet("Без протокола")

    headers = [
        "Ссылка на сделку",
        "Есть протокол",
        "Причина закрытия (Александра)",
        "Причина закрытия (из протокола)"
    ]

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    link_font = Font(color="0563C1", underline="single", size=10)
    cell_font = Font(size=10)
    thin = Side(border_style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for ws, rows in [(ws1, with_proto), (ws2, without_proto)]:
        ws.append(headers)
        for col_idx in range(1, 5):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
        ws.row_dimensions[1].height = 28

        for r_idx, item in enumerate(rows, start=2):
            c_link = ws.cell(row=r_idx, column=1, value=item["url"])
            c_link.hyperlink = item["url"]
            c_link.font = link_font
            c_link.alignment = Alignment(vertical="top")
            c_link.border = border

            c_has = ws.cell(row=r_idx, column=2, value=item["has_protocol"])
            c_has.font = cell_font
            c_has.alignment = Alignment(horizontal="center", vertical="top")
            c_has.border = border

            c_alex = ws.cell(row=r_idx, column=3, value=item["reason_aleksandra"])
            c_alex.font = cell_font
            c_alex.alignment = Alignment(vertical="top", wrap_text=True)
            c_alex.border = border

            c_proto = ws.cell(row=r_idx, column=4, value=item["reason_protocol"])
            c_proto.font = cell_font
            c_proto.alignment = Alignment(vertical="top", wrap_text=True)
            c_proto.border = border

        ws.column_dimensions["A"].width = 48
        ws.column_dimensions["B"].width = 16
        ws.column_dimensions["C"].width = 38
        ws.column_dimensions["D"].width = 75
        ws.freeze_panes = "A2"

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    wb.save(out_path)


def main():
    since_dt = (datetime.now() - timedelta(days=91)).strftime("%Y-%m-%dT00:00:00+03:00")
    print(f"Fetching deals created >= {since_dt} ...")
    deals = fetch_all_deals(since_dt)
    active_stages = {"C4:NEW", "C4:UC_8F7MST", "C4:PREPARATION", "C4:UC_X1NI23", "C4:UC_5Y3KYZ", "C4:PREPAYMENT_INVOICE"}
    closed = [d for d in deals if d["STAGE_ID"] not in active_stages]
    print(f"Total pipeline deals: {len(deals)}, Closed: {len(closed)}")

    # Identify submitted deals
    candidates = [
        d for d in closed
        if d["STAGE_ID"] != "C4:WON" or d.get("UF_CRM_1787205274621") or d.get("UF_CRM_1787024458735")
    ]
    submitted = []
    submitted_ids = set()
    for d in candidates:
        sh = b24_call("crm.stagehistory.list", {"entityTypeId": 2, "filter": {"OWNER_ID": d["ID"]}, "order": {"ID": "ASC"}})
        stages = [x["STAGE_ID"] for x in sh.get("result", {}).get("items", [])]
        if any(s in stages for s in ("C4:PREPAYMENT_INVOICE", "C4:EXECUTING", "C4:FINAL_INVOICE")) or d.get("UF_CRM_1787024458735"):
            submitted.append(d)
            submitted_ids.add(str(d["ID"]))

    with_proto = []
    without_proto = []
    for d in submitted:
        did = str(d["ID"])
        r_code = str(d.get("UF_CRM_1784273768") or "")
        if r_code in REASON_LABELS:
            reason_alex = REASON_LABELS[r_code]
        elif d["STAGE_ID"] == "C4:EXECUTING":
            reason_alex = "Победа / Заключение договора (причина не заполнена)"
        else:
            reason_alex = f"Не указана (стадия {d['STAGE_ID']})"

        has_p, reason_p = PROTOCOL_VERIFIED.get(did, ("Нет" if not d.get("UF_CRM_1787205274621") else "Да", "Требует проверки файла"))
        row = {
            "id": did,
            "url": f"{PORTAL_BASE}/crm/deal/details/{did}/",
            "has_protocol": has_p,
            "reason_aleksandra": reason_alex,
            "reason_protocol": reason_p,
        }
        if has_p == "Да":
            with_proto.append(row)
        else:
            without_proto.append(row)

    out_xlsx = r"C:\Codex\projects\1c_odata\reports\ast_goz_protocols_ponomareva_3m.xlsx"
    build_excel(with_proto, without_proto, out_xlsx)

    # Second metric: processed by supply, handed over to Aleksandra for submission, but NOT submitted
    tasks = fetch_all_tasks(since_dt)
    deal_tasks = defaultdict(list)
    for t in tasks:
        for crm in (t.get("ufCrmTask") or []):
            if crm.startswith("D_"):
                deal_tasks[crm[2:]].append(t)

    prep_handed_over = []
    supply_done_not_sub_322_324 = []
    for d in closed:
        did = str(d["ID"])
        if did in submitted_ids:
            continue
        ts = deal_tasks.get(did, [])
        supply_done = any(str(t.get("responsibleId")) in SUPPLY_USER_IDS and str(t.get("status")) == "5" for t in ts)
        has_prep_or_submit_task = any(
            any(k in t.get("title", "") for k in ("Подготовить документы", "Подать документы"))
            for t in ts
        )
        r_code = str(d.get("UF_CRM_1784273768") or "")
        if has_prep_or_submit_task:
            prep_handed_over.append(did)
        if supply_done and r_code in ("322", "324"):
            supply_done_not_sub_322_324.append(did)

    union_not_sub = sorted(set(prep_handed_over) | set(supply_done_not_sub_322_324), key=int)

    print("\n==================== ИТОГИ ====================")
    print(f"Всего поданных закрытых сделок: {len(submitted)}")
    print(f"  - С протоколом: {len(with_proto)}")
    print(f"  - Без протокола: {len(without_proto)}")
    print(f"Excel сохранен: {out_xlsx}")
    print(f"Не поданы после обработки снабжением (переданы на подготовку/подачу или причина 322/324): {len(union_not_sub)} сделок (ID: {', '.join(union_not_sub)})")
    print(f"  - В т.ч. дошли до задач 'Подготовить/Подать документы': {len(prep_handed_over)} ({', '.join(prep_handed_over)})")
    print(f"  - В т.ч. снабжение завершило + причина 'Не успели подготовить/подать заявку': {len(supply_done_not_sub_322_324)}")


if __name__ == "__main__":
    main()
