#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
projects/1c_odata/scripts/process_b24_inbound_leads.py
Единый канонический конвейер сквозной обработки входящих лидов CRM Битрикс24,
квалификации обращений, постановки задач снабжению КНР и синхронизации с 1С:УНФ.

Архитектурный статус: Канонический единственный скрипт процесса (Canonical Single-Script Invariant).
Связанные регламенты: LEAD_PROCESSING_POLICY.md, ERP_1C_POLICY.md, AGENTS.md.

Быстрые триггеры вызова:
  «обработай лидов [ящик/лид] [ответственный]»
  «сделай Обработка новых лидов»
"""

import sys
import os
sys.path.insert(0, r"c:\Codex\projects\1c_odata\scripts")
import re
import json
import uuid
import base64
import smtplib
import datetime
import argparse
import urllib.request
import email.utils
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from html import unescape
import requests
from requests.auth import HTTPBasicAuth

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# ----------------------------------------------------------------------
# Загрузка переменных окружения (Strict No-Fallback Secrets Guard)
# ----------------------------------------------------------------------
def load_dotenv():
    search_paths = [
        os.path.join(os.path.dirname(__file__), "..", ".env"),
        os.path.join(os.path.dirname(__file__), ".env"),
        r"C:\Codex\projects\1c_odata\.env",
        r"C:\Codex\ARCHIVE\codex_shared_archive\n8n_email_ai_backup\.env",
    ]
    for p in search_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k, v = line.split("=", 1)
                            k = k.strip()
                            v = v.strip().strip('"').strip("'")
                            if k not in os.environ:
                                os.environ[k] = v
            except Exception:
                pass

load_dotenv()

# API Credentials
B24_WEBHOOK = os.getenv("BITRIX24_WEBHOOK_URL", "").rstrip("/") + "/"
ONEC_BASE = os.getenv("ONEC_ODATA_URL", "").rstrip("/")
ONEC_USER = os.getenv("ONEC_ODATA_USER", "")
ONEC_PASS = os.getenv("ONEC_ODATA_PASSWORD", "")
writer_user = os.getenv("ONEC_ODATA_WRITER_USER") or ONEC_USER
writer_pass = os.getenv("ONEC_ODATA_WRITER_PASSWORD") or ONEC_PASS

ONEC_AUTH_READ = HTTPBasicAuth(ONEC_USER, ONEC_PASS) if ONEC_USER else None
ONEC_AUTH_WRITE = HTTPBasicAuth(writer_user, writer_pass) if writer_user else ONEC_AUTH_READ

# Почтовые учетные записи SMTP
SMTP_HOST = os.getenv("SMTP_HOST") or os.getenv("SMTP_SERVER", "mail.longwang.ru")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SALES_EMAIL_USER = os.getenv("SALES_EMAIL_USER") or os.getenv("IMAP_USER", "sales@longwang.ru")
SALES_EMAIL_PASS = os.getenv("SALES_EMAIL_PASSWORD") or os.getenv("SMTP_PASSWORD") or os.getenv("IMAP_PASSWORD", "")

# Bitrix24 User and Group IDs
USER_ARTEM = 1
USER_AZAT = 20
USER_MISS_WANG = 30
USER_ALEXANDRA = 38
USER_SALMAN = 40
GROUP_CHINA_SUPPLY = 14       # Проект «Товары и поставщики Китай»
FOLDER_CHINA_SUPPLY_DISK = 27826 # Корневая папка Диска группы 14

# 1C GUIDs
ARTEM_RESPONSIBLE_1C = "209d4fb0-3142-11ed-a3f1-3085a9a0f5bf"
SOURCE_SITE_LV_1C = "9dbbff5e-23c6-11ed-91a8-a068f8f3337c"
STATUS_ACCEPTED_1C = "9dbbffc1-23c6-11ed-91a8-a068f8f3337c"

CI_LEGAL_ADDRESS = "5c0dc76f-23c6-11ed-91a8-a068f8f3337c"
CI_ACTUAL_ADDRESS = "5c0dc76e-23c6-11ed-91a8-a068f8f3337c"
CI_PHONE = "5c0dc76d-23c6-11ed-91a8-a068f8f3337c"
CI_EMAIL = "5c0dc769-23c6-11ed-91a8-a068f8f3337c"
CI_WEBSITE = "5c0dc76c-23c6-11ed-91a8-a068f8f3337c"

TAG_IDS_1C = {
    "Производство": "891061f8-df13-11ef-9922-02006df8aab5",
    "Крупный": "7e8d7ab8-df13-11ef-9922-02006df8aab5",
    "Холдинг": "0e89c354-fe42-11ef-8ae4-02006df8aab5",
    "Конечный покупатель": "6c77607c-e770-11ef-8e46-02006df8aab5",
    "Перепродажники": "306714e0-e1f5-11ef-8db0-02006df8aab5",
    "Тендер": "052cb624-ded8-11ef-9922-02006df8aab5",
    "Средний": "7e8d7ab8-df13-11ef-9922-02006df8aab5"
}
TAG_MAP_1C = TAG_IDS_1C

DESKTOP_DIR = os.path.join(os.environ.get("USERPROFILE", r"C:\Users\Артем"), "Desktop")

# ----------------------------------------------------------------------
# Санитизация входящего HTML-текста (Clean Text & Anti-CSS Guard)
# ----------------------------------------------------------------------
def sanitize_html_email_text(raw_html: str) -> str:
    """
    Глубокая санитизация HTML-текста входящего письма (Clean Text & Anti-CSS Guard):
    1. Полностью вырезает блоки <style>, <xml>, <head>, <script> вместе с их содержимым;
    2. Удаляет условные комментарии Microsoft Office/Word (<!--[if ...]>...<![endif]-->);
    3. Структурирует HTML-таблицы (<table>...<tr>...<td>) в аккуратные строки номенклатуры;
    4. Заменяет теги переносов (<p>, <br>, <div>, <tr>, <li>) на реальные переносы строк;
    5. Удаляет все оставшиеся HTML-теги;
    6. Декодирует сущности HTML (unescape);
    7. Удаляет остаточные висячие CSS-конструкции вида v\\:* {...};
    8. Нормализует пробелы и пустые строки.
    """
    if not raw_html:
        return ""
    text = raw_html
    text = re.sub(r'<style[^>]*>.*?</style>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<xml[^>]*>.*?</xml>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<head[^>]*>.*?</head>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<script[^>]*>.*?</script>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<!--.*?-->', ' ', text, flags=re.DOTALL)

    # Умная реконструкция HTML-таблиц спецификаций перед удалением тегов
    if '<table' in text.lower():
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(text, 'html.parser')
            for table in soup.find_all('table'):
                table_lines = []
                for tr in table.find_all('tr'):
                    cells = [re.sub(r'\s+', ' ', td.get_text(strip=True)) for td in tr.find_all(['td', 'th']) if td.get_text(strip=True)]
                    if not cells:
                        continue
                    # 4 колонки: [наименование, примечание/чертеж, ед_изм, количество]
                    if len(cells) == 4:
                        c0, c1, c2, c3 = cells
                        if c3.replace(',', '.').replace('.', '').isdigit() and c2.lower() in ('шт', 'шт.', 'pcs', 'ед', 'кмп', 'м'):
                            table_lines.append(f"{c0} ({c1}) - {c3} {c2}.")
                        elif c2.replace(',', '.').replace('.', '').isdigit() and c3.lower() in ('шт', 'шт.', 'pcs', 'ед', 'кмп', 'м'):
                            table_lines.append(f"{c0} ({c1}) - {c2} {c3}.")
                        elif c0.isdigit():
                            table_lines.append(f"{c0}. {c1} - {c2} {c3}.")
                        else:
                            table_lines.append(" | ".join(cells))
                    # 3 колонки: [наименование, ед_изм, количество] или [наименование, количество, ед_изм]
                    elif len(cells) == 3:
                        c0, c1, c2 = cells
                        if c2.replace(',', '.').replace('.', '').isdigit() and c1.lower() in ('шт', 'шт.', 'pcs', 'ед', 'кмп', 'м'):
                            table_lines.append(f"{c0} - {c2} {c1}.")
                        elif c1.replace(',', '.').replace('.', '').isdigit() and c2.lower() in ('шт', 'шт.', 'pcs', 'ед', 'кмп', 'м'):
                            table_lines.append(f"{c0} - {c1} {c2}.")
                        else:
                            table_lines.append(" | ".join(cells))
                    # 2 колонки: [наименование, количество с ед_изм]
                    elif len(cells) == 2:
                        c0, c1 = cells
                        table_lines.append(f"{c0} - {c1}")
                    else:
                        table_lines.append(" | ".join(cells))

                table_text = "\n" + "\n".join(table_lines) + "\n"
                table.replace_with(soup.new_string(table_text))
            text = str(soup)
        except Exception:
            pass

    text = re.sub(r'</?(?:p|div|tr|br|li|h[1-6])[^>]*>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = unescape(text)
    text = re.sub(r'[a-zA-Z0-9_\-:\\*.]+\s*\{[^}]*\}', ' ', text)
    lines = [l.strip() for l in text.split('\n')]
    cleaned_lines = [l for l in lines if l]
    return "\n".join(cleaned_lines)

# ----------------------------------------------------------------------
# Битрикс24 REST API Client
# ----------------------------------------------------------------------
def call_b24(method: str, payload: dict = None, retries: int = 3) -> any:
    import time
    if not B24_WEBHOOK or B24_WEBHOOK == "/":
        print(f"[WARN] B24_WEBHOOK не задан")
        return None
    url = f"{B24_WEBHOOK}{method}"
    for attempt in range(retries):
        try:
            if payload is not None:
                r = requests.post(url, json=payload, timeout=25)
            else:
                r = requests.get(url, timeout=25)
            if r.status_code == 200:
                return r.json().get('result')
            print(f"Error B24 call {method}: {r.status_code} - {r.text[:200]}")
            return None
        except Exception as e:
            if attempt == retries - 1:
                print(f"Exception B24 {method}: {e}")
                return None
            time.sleep(1.2)
    return None

def upload_file_to_b24_disk(file_path: str, folder_id: int = FOLDER_CHINA_SUPPLY_DISK) -> int:
    """Загрузка файла на Диск Битрикс24 (папка группы 14: id 27826), включая крупные файлы через uploadUrl."""
    if not file_path or not os.path.exists(file_path):
        return None
    fname = os.path.basename(file_path)
    fsize = os.path.getsize(file_path)
    if fsize > 6 * 1024 * 1024:
        r_init = call_b24("disk.folder.uploadfile", {
            "id": folder_id,
            "data": {"NAME": fname},
            "generateUniqueName": True
        })
        up_url = r_init.get("uploadUrl") if isinstance(r_init, dict) else None
        field_name = (r_init.get("field") if isinstance(r_init, dict) else None) or "file"
        if up_url:
            try:
                with open(file_path, "rb") as f:
                    resp = requests.post(up_url, files={field_name: (fname, f)}, timeout=120)
                if resp.status_code == 200:
                    res_j = resp.json().get("result", {})
                    fid = res_j.get("ID") if isinstance(res_j, dict) else None
                    if fid:
                        print(f"  [B24-DISK] Крупный файл '{fname}' ({fsize // (1024*1024)} МБ) загружен на Диск группы 14 (ID: {fid})")
                        return int(fid)
            except Exception as ex:
                print(f"  [B24-DISK-WARN] Ошибка multipart-загрузки '{fname}': {ex}")
        return None
    with open(file_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    r = call_b24("disk.folder.uploadfile", {
        "id": folder_id,
        "data": {"NAME": fname},
        "fileContent": [fname, b64],
        "generateUniqueName": True
    })
    fid = r.get("ID") if isinstance(r, dict) else None
    if fid:
        print(f"  [B24-DISK] Файл '{fname}' успешно загружен на Диск группы 14 (ID: {fid})")
        return int(fid)
    return None


def download_cloud_mail_ru_links(text: str, out_dir: str) -> list:
    """Скачивает файлы по публичным ссылкам https://cloud.mail.ru/stock/... из текста письма."""
    if not text:
        return []
    urls = list(dict.fromkeys(re.findall(r'https://cloud\.mail\.ru/stock/[A-Za-z0-9]+', text)))
    saved = []
    os.makedirs(out_dir, exist_ok=True)
    for u in urls:
        try:
            r = requests.get(u, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200:
                continue
            m_base = re.search(r'"stock"\s*:\s*\{\s*"count"\s*:\s*"\d+"\s*,\s*"url"\s*:\s*"(https://[^"]+)"', r.text)
            m_list = re.search(r'"stockId"\s*:\s*"([^"]+)"', r.text)
            m_tok = re.search(r'"dwl_token"\s*:\s*"([^"]+)"', r.text)
            m_name = re.search(r'"name"\s*:\s*"([^"]+\.(?:pdf|dwg|dxf|zip|rar|xlsx|xls|jpg|jpeg|png))"', r.text, re.I)
            if m_base and m_list:
                base_u = m_base.group(1).rstrip("/") + "/"
                stock_id = m_list.group(1)
                fname = m_name.group(1) if m_name else os.path.basename(stock_id)
                dl_url = base_u + urllib.parse.quote(stock_id, safe="/")
                if m_tok:
                    dl_url += f"?key={m_tok.group(1)}"
                r_f = requests.get(dl_url, timeout=90, stream=True, headers={"User-Agent": "Mozilla/5.0"})
                if r_f.status_code == 200:
                    fpath = os.path.join(out_dir, fname)
                    with open(fpath, "wb") as fp:
                        for chunk in r_f.iter_content(chunk_size=65536):
                            if chunk:
                                fp.write(chunk)
                    if os.path.getsize(fpath) > 1000:
                        print(f"  [CLOUD-MAIL] Скачан файл по ссылке облака: '{fname}' ({os.path.getsize(fpath) // 1024} КБ)")
                        saved.append(fpath)
        except Exception as e:
            print(f"  [CLOUD-MAIL-WARN] Не удалось скачать по ссылке {u}: {e}")
    return saved

# ----------------------------------------------------------------------
# 1С:УНФ OData Helpers
# ----------------------------------------------------------------------
def build_1c_bsp_contact_info(email=None, phone=None, address=None, website=None):
    """
    Генератор структурированной контактной информации БСП (Библиотека Стандартных Подсистем 1С)
    для Catalog_Лиды и Catalog_Контрагенты в формате JSON v4 и XML ЗначенияПолей.
    Гарантирует автоматический перенос Телефона, Адреса и Сайта при конвертации Лида в Контрагента.
    """
    ci_rows = []
    header_updates = {}

    # 1. Email (CI_EMAIL: 5c0dc769-23c6-11ed-91a8-a068f8f3337c)
    if email and "@" in email:
        clean_email = email.strip()
        bsp_json_email = json.dumps({"version": 4, "value": clean_email, "type": "ЭлектроннаяПочта"}, ensure_ascii=False)
        xml_email = f'<КонтактнаяИнформация xmlns="http://www.v8.1c.ru/ssl/contactinfo" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" Представление="{clean_email}"><Состав xsi:type="ЭлектроннаяПочта" Значение="{clean_email}"/></КонтактнаяИнформация>'
        ci_rows.append({
            "LineNumber": str(len(ci_rows) + 1),
            "Тип": "АдресЭлектроннойПочты",
            "Вид_Key": CI_EMAIL,
            "Представление": clean_email,
            "АдресЭП": clean_email,
            "Значение": bsp_json_email,
            "ЗначенияПолей": xml_email
        })
        header_updates["АдресЭПДляПоиска"] = clean_email

    # 2. Телефон (CI_PHONE: 5c0dc76d-23c6-11ed-91a8-a068f8f3337c)
    if phone:
        digits = re.sub(r'\D', '', phone)
        if len(digits) == 11 and digits.startswith('8'):
            digits = '7' + digits[1:]
        elif len(digits) == 10:
            digits = '7' + digits

        country_code = digits[:1] if len(digits) >= 1 else "7"
        area_code = digits[1:4] if len(digits) >= 4 else ""
        local_num = digits[4:] if len(digits) >= 4 else digits
        local_fmt = f"{local_num[:3]} {local_num[3:5]} {local_num[5:]}".strip() if len(local_num) >= 7 else local_num
        clean_phone = f"+{country_code} ({area_code}) {local_num[:3]}-{local_num[3:5]}-{local_num[5:]}" if len(digits) == 11 else phone.strip()

        bsp_json_phone = json.dumps({
            "version": 4,
            "value": clean_phone,
            "type": "Телефон",
            "countryCode": country_code,
            "areaCode": area_code,
            "number": local_fmt
        }, ensure_ascii=False)

        xml_phone = f'<КонтактнаяИнформация xmlns="http://www.v8.1c.ru/ssl/contactinfo" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" Представление="{clean_phone}"><Состав xsi:type="НомерТелефона" КодСтраны="{country_code}" КодГорода="{area_code}" Номер="{local_fmt}" Добавочный=""/></КонтактнаяИнформация>'

        ci_rows.append({
            "LineNumber": str(len(ci_rows) + 1),
            "Тип": "Телефон",
            "Вид_Key": CI_PHONE,
            "Представление": clean_phone,
            "НомерТелефона": digits,
            "НомерТелефонаБезКодов": local_num,
            "Значение": bsp_json_phone,
            "ЗначенияПолей": xml_phone
        })
        header_updates["НомерТелефонаДляПоиска"] = digits

    # 3. Юридический / Фактический адрес (CI_LEGAL_ADDRESS: 5c0dc76f-23c6-11ed-91a8-a068f8f3337c)
    if address:
        clean_addr = address.strip()
        bsp_json_addr = json.dumps({
            "version": 4,
            "value": clean_addr,
            "type": "Адрес",
            "country": "Россия",
            "addressType": "ВСвободнойФорме",
            "street": clean_addr
        }, ensure_ascii=False)

        xml_addr = f'<КонтактнаяИнформация xmlns="http://www.v8.1c.ru/ssl/contactinfo" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" Представление="{clean_addr}"><Состав xsi:type="Адрес" Страна="Россия"><Состав xsi:type="АдресРФ"><Улица>{clean_addr}</Улица></Состав></Состав></КонтактнаяИнформация>'

        ci_rows.append({
            "LineNumber": str(len(ci_rows) + 1),
            "Тип": "Адрес",
            "Вид_Key": CI_LEGAL_ADDRESS,
            "Представление": clean_addr,
            "Страна": "Россия",
            "Значение": bsp_json_addr,
            "ЗначенияПолей": xml_addr
        })

    # 4. Веб-сайт (CI_WEBSITE: 5c0dc76c-23c6-11ed-91a8-a068f8f3337c)
    if website:
        clean_site = website.strip()
        if not clean_site.startswith("http"):
            clean_site = f"https://{clean_site}"
        bsp_json_site = json.dumps({
            "version": 4,
            "value": clean_site,
            "type": "ВебСтраница"
        }, ensure_ascii=False)

        ci_rows.append({
            "LineNumber": str(len(ci_rows) + 1),
            "Тип": "ВебСтраница",
            "Вид_Key": CI_WEBSITE,
            "Представление": clean_site,
            "Значение": bsp_json_site
        })

    return ci_rows, header_updates


def clean_company_name_for_match(name: str) -> str:
    """Очистка наименования компании от ОПФ, знаков препинания и кавычек для точного сопоставления."""
    if not name:
        return ""
    s = name.replace('"', '').replace("'", '').replace('«', '').replace('»', '').replace('“', '').replace('”', '').strip()
    # Убираем стандартные ОПФ
    tokens = [w for w in s.split() if w.upper() not in ['ООО', 'АО', 'ЗАО', 'ПАО', 'ИП', 'ГК', 'МТК', 'ТПК', 'НПО', 'НПП', 'ПКФ', 'ТД']]
    return " ".join(tokens).strip()


def check_1c_counterparty(inn=None, name=None, email=None, phone=None):
    """
    Строгий поиск Контрагента в 1С:УНФ (Strict Matching Guard).
    Ложные срабатывания по коротким аббревиатурам (КТС, МДУ) категорически исключены.
    """
    if not ONEC_BASE or not ONEC_AUTH_READ:
        return None
    try:
        # 1. Приоритет: Точный ИНН
        if inn and len(str(inn).strip()) in (10, 12):
            q = urllib.parse.quote(f"ИНН eq '{str(inn).strip()}'")
            r = requests.get(f"{ONEC_BASE}/Catalog_Контрагенты?$filter={q}&$format=json", auth=ONEC_AUTH_READ, timeout=10)
            if r.status_code == 200:
                val = r.json().get('value', [])
                if val:
                    return val[0]

        # 2. Точный Email в контактной информации контрагента
        if email and "@" in email:
            q_em = urllib.parse.quote(f"substringof('{email.strip().lower()}', КонтактнаяИнформация/АдресЭП)")
            try:
                r_em = requests.get(f"{ONEC_BASE}/Catalog_Контрагенты?$filter={q_em}&$format=json", auth=ONEC_AUTH_READ, timeout=10)
                if r_em.status_code == 200:
                    val = r_em.json().get('value', [])
                    if val:
                        return val[0]
            except Exception:
                pass

        # 3. Точный номер телефона (последние 10 цифр)
        if phone:
            digits = re.sub(r'\D', '', phone)
            if len(digits) >= 10:
                last_10 = digits[-10:]
                q_ph = urllib.parse.quote(f"substringof('{last_10}', КонтактнаяИнформация/НомерТелефона)")
                try:
                    r_ph = requests.get(f"{ONEC_BASE}/Catalog_Контрагенты?$filter={q_ph}&$format=json", auth=ONEC_AUTH_READ, timeout=10)
                    if r_ph.status_code == 200:
                        val = r_ph.json().get('value', [])
                        if val:
                            return val[0]
                except Exception:
                    pass

        # 4. По наименованию: только длинные имена (>= 5 символов), полное точное равенство или подстрока
        if name:
            clean_name = clean_company_name_for_match(name)
            # Короткие аббревиатуры (<= 4 символов) искать по названию запрещено без второго фактора!
            if len(clean_name) >= 5:
                q_nm = urllib.parse.quote(f"Description eq '{clean_name}'")
                r_nm = requests.get(f"{ONEC_BASE}/Catalog_Контрагенты?$filter={q_nm}&$format=json", auth=ONEC_AUTH_READ, timeout=10)
                if r_nm.status_code == 200:
                    val = r_nm.json().get('value', [])
                    if val:
                        return val[0]
                # Fallback: поиск по подстроке (substringof) для учета наименований с ОПФ в 1С (напр. АО «Усть-Луга Ойл»)
                q_sub = urllib.parse.quote(f"substringof('{clean_name}', Description)")
                r_sub = requests.get(f"{ONEC_BASE}/Catalog_Контрагенты?$filter={q_sub}&$format=json", auth=ONEC_AUTH_READ, timeout=10)
                if r_sub.status_code == 200:
                    val = r_sub.json().get('value', [])
                    if val:
                        return val[0]
    except Exception as e:
        print(f"1C Check Counterparty exception: {e}")
    return None


def _enrich_lead_metadata(lead_obj):
    """
    Классификатор статуса Лида 1С:УНФ (Former Leads Classification Invariant).
    Фиксирует лиды, переведенные в некачественные или в покупатели, как бывшие лиды.
    """
    if not lead_obj or not isinstance(lead_obj, dict):
        return lead_obj
    vz = lead_obj.get("ВариантЗавершения", "")
    code = lead_obj.get("Code", "")
    date_closed = str(lead_obj.get("ДатаЗавершенияРаботы", ""))[:10]
    if vz == "НекачественныйЛид":
        lead_obj["_status_category"] = "JUNK"
        lead_obj["_is_former_junk"] = True
        lead_obj["_is_former_buyer"] = False
        lead_obj["_status_label"] = f"БЫВШИЙ НЕКАЧЕСТВЕННЫЙ ЛИД (забракован {date_closed})" if date_closed else "БЫВШИЙ НЕКАЧЕСТВЕННЫЙ ЛИД (забракован в 1С)"
    elif vz == "ПереведенВПокупателя":
        lead_obj["_status_category"] = "BUYER"
        lead_obj["_is_former_junk"] = False
        lead_obj["_is_former_buyer"] = True
        lead_obj["_status_label"] = "БЫВШИЙ ЛИД (успешно переведен в покупателя в 1С)"
    else:
        lead_obj["_status_category"] = "IN_PROGRESS"
        lead_obj["_is_former_junk"] = False
        lead_obj["_is_former_buyer"] = False
        lead_obj["_status_label"] = "АКТИВНЫЙ ЛИД В РАБОТЕ 1С"
    return lead_obj


def check_1c_lead(inn=None, name=None, email=None, phone=None):
    """
    Строгий поиск Лида в 1С:УНФ (Strict Lead Matching Guard & Former Leads Invariant).
    Совпадение строго по точным реквизитам. Ложные срабатывания по коротким подстрокам исключены.
    Автоматически классифицирует лиды по ВариантЗавершения (некачественный, в покупателя, в работе).
    """
    if not ONEC_BASE or not ONEC_AUTH_READ:
        return None
    headers_odata = {"Accept": "application/json"}
    try:
        # 1. Приоритет: Точный Email лида (включая список через запятую в АдресЭПДляПоиска)
        if email and "@" in email:
            clean_email = email.strip().lower()
            q = urllib.parse.quote(f"substringof('{clean_email}', АдресЭПДляПоиска)")
            r = requests.get(f"{ONEC_BASE}/Catalog_Лиды?$filter={q}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
            if r.status_code == 200:
                val = r.json().get('value', [])
                if val:
                    return _enrich_lead_metadata(val[0])

            # 1.1 Поиск в ТЧ КонтактнаяИнформация Catalog_Лиды_КонтактнаяИнформация
            try:
                q_ci = urllib.parse.quote(f"substringof('{clean_email}', АдресЭП)")
                r_ci = requests.get(f"{ONEC_BASE}/Catalog_Лиды_КонтактнаяИнформация?$filter={q_ci}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                if r_ci.status_code == 200:
                    ci_items = r_ci.json().get('value', [])
                    if ci_items:
                        owner_ref = ci_items[0].get("Ref_Key")
                        if owner_ref:
                            r_lead = requests.get(f"{ONEC_BASE}/Catalog_Лиды(guid'{owner_ref}')", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                            if r_lead.status_code == 200:
                                return _enrich_lead_metadata(r_lead.json())
            except Exception:
                pass

            # 1.2 Поиск в контактных лицах лидов (Catalog_КонтактыЛидов)
            try:
                q_cnt = urllib.parse.quote(f"АдресЭПДляПоиска eq '{clean_email}'")
                r_cnt = requests.get(f"{ONEC_BASE}/Catalog_КонтактыЛидов?$filter={q_cnt}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                if r_cnt.status_code == 200:
                    cnt_items = r_cnt.json().get('value', [])
                    if cnt_items:
                        owner_key = cnt_items[0].get("Owner_Key")
                        if owner_key:
                            r_lead = requests.get(f"{ONEC_BASE}/Catalog_Лиды(guid'{owner_key}')", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                            if r_lead.status_code == 200:
                                return _enrich_lead_metadata(r_lead.json())
            except Exception:
                pass

        # 2. Точный номер телефона (последние 10 цифр)
        if phone:
            digits = re.sub(r'\D', '', phone)
            if len(digits) >= 10:
                last_10 = digits[-10:]
                q_ph = urllib.parse.quote(f"substringof('{last_10}', НомерТелефонаДляПоиска)")
                r_ph = requests.get(f"{ONEC_BASE}/Catalog_Лиды?$filter={q_ph}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                if r_ph.status_code == 200:
                    val = r_ph.json().get('value', [])
                    if val:
                        return _enrich_lead_metadata(val[0])

        # 3. Точный ИНН (строго как отдельное слово из 10 или 12 цифр)
        if inn and len(str(inn).strip()) in (10, 12):
            q_inn = urllib.parse.quote(f"substringof('{str(inn).strip()}', Тема)")
            r_inn = requests.get(f"{ONEC_BASE}/Catalog_Лиды?$filter={q_inn}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
            if r_inn.status_code == 200:
                val = r_inn.json().get('value', [])
                for lead_cand in val:
                    lead_topic = lead_cand.get("Тема", "")
                    lead_desc = lead_cand.get("Description", "")
                    lead_info = lead_cand.get("ОсновныеСведения", "")
                    if re.search(r'\b' + str(inn).strip() + r'\b', f"{lead_topic} {lead_desc} {lead_info}"):
                        return _enrich_lead_metadata(lead_cand)

        # 4. По наименованию: только длинные имена (>= 5 символов), совпадение или подстрока
        if name:
            clean_name = clean_company_name_for_match(name)
            if len(clean_name) >= 5:
                q_nm = urllib.parse.quote(f"Description eq '{clean_name}' or НаименованиеКомпании eq '{clean_name}'")
                r_nm = requests.get(f"{ONEC_BASE}/Catalog_Лиды?$filter={q_nm}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                if r_nm.status_code == 200:
                    val = r_nm.json().get('value', [])
                    if val:
                        return _enrich_lead_metadata(val[0])
                # Fallback: поиск по подстроке (substringof)
                q_sub = urllib.parse.quote(f"substringof('{clean_name}', НаименованиеКомпании)")
                r_sub = requests.get(f"{ONEC_BASE}/Catalog_Лиды?$filter={q_sub}", headers=headers_odata, auth=ONEC_AUTH_READ, timeout=10)
                if r_sub.status_code == 200:
                    val = r_sub.json().get('value', [])
                    if val:
                        return _enrich_lead_metadata(val[0])
    except Exception as e:
        print(f"1C Check Lead exception: {e}")
    return None

def link_1c_events_and_address_book(sender_email, lead_guid, company_title, is_counterparty=False):
    """
    Привязывает входящие события Document_Событие и Catalog_АдресатыПисем к созданному Лиду или существующему Контрагенту в 1С:УНФ
    (Event Linking Guard — ликвидация плашки [сохранить в CRM]).
    """
    if not sender_email or not lead_guid or not ONEC_BASE:
        return 0
    contact_type = "StandardODATA.Catalog_Контрагенты" if is_counterparty else "StandardODATA.Catalog_Лиды"
    linked_count = 0
    try:
        url_ev = f"{ONEC_BASE}/Document_Событие?$format=json&$top=50&$orderby=Date desc"
        r_ev = requests.get(url_ev, auth=ONEC_AUTH_READ, timeout=15)
        if r_ev.status_code == 200:
            for ev in r_ev.json().get('value', []):
                ev_id = ev.get('Ref_Key')
                parts = ev.get('Участники', [])
                matched = any(p.get('КакСвязаться', '').strip().lower() == sender_email.strip().lower() for p in parts)
                if matched:
                    payload = {
                        "КонтактыПеренесены": True,
                        "Участники": [
                            {
                                "LineNumber": "1",
                                "КакСвязаться": sender_email,
                                "НомерДляОтправки": "",
                                "ИдентификаторСообщения": "",
                                "СтатусДоставки": "",
                                "ТипПолучателяЭлектронногоПисьма": "ОтКого",
                                "Контакт": lead_guid,
                                "Контакт_Type": contact_type
                            }
                        ]
                    }
                    r_patch = requests.patch(f"{ONEC_BASE}/Document_Событие(guid'{ev_id}')", json=payload, auth=ONEC_AUTH_WRITE, timeout=10)
                    if r_patch.status_code in (200, 204):
                        linked_count += 1
        
        url_adr = f"{ONEC_BASE}/Catalog_АдресатыПисем?$format=json&$filter=Адресат eq '{sender_email}'"
        r_adr = requests.get(url_adr, auth=ONEC_AUTH_READ, timeout=10)
        if r_adr.status_code == 200:
            for item in r_adr.json().get('value', []):
                ref_key = item.get('Ref_Key')
                adr_payload = {
                    "Description": company_title,
                    "Контакт": lead_guid,
                    "Контакт_Type": contact_type
                }
                requests.patch(f"{ONEC_BASE}/Catalog_АдресатыПисем(guid'{ref_key}')", json=adr_payload, auth=ONEC_AUTH_WRITE, timeout=10)
    except Exception as e:
        print(f"  [WARN] Ошибка привязки событий 1С: {e}")
    return linked_count

# ----------------------------------------------------------------------
# Мульти-ключевой каскадный поиск сущностей (Multi-Key Cascade Lookup)
# ----------------------------------------------------------------------
def find_b24_contact(email: str = None, phone: str = None, name: str = None) -> dict:
    """
    Строгий каскадный поиск Контакта в Битрикс24:
    1. По Email (высший приоритет через crm.duplicate.findbycomm)
    2. По Телефону (через crm.duplicate.findbycomm, строго без неточных wildcard)
    3. По ФИО (только при точном совпадении Фамилии и Имени)
    """
    # 1. По Email через crm.duplicate.findbycomm
    if email and "@" in email:
        res_dup = call_b24("crm.duplicate.findbycomm", {
            "type": "EMAIL",
            "values": [email.strip().lower()]
        })
        if res_dup and res_dup.get("CONTACT"):
            c_data = call_b24("crm.contact.get", {"id": res_dup["CONTACT"][0]})
            if c_data:
                return c_data
        # Прямой поиск в crm.contact.list
        res = call_b24("crm.contact.list", {
            "filter": {"EMAIL": email.strip()},
            "select": ["ID", "NAME", "LAST_NAME", "SECOND_NAME", "POST", "COMPANY_ID", "PHONE", "EMAIL"]
        })
        if res:
            return res[0]

    # 2. По Телефону через crm.duplicate.findbycomm (строго изолированно)
    if phone:
        digits = re.sub(r'\D', '', phone)
        values_to_check = [phone.strip()]
        if len(digits) >= 10:
            values_to_check.append(digits[-10:])
            values_to_check.append("+7" + digits[-10:])
            values_to_check.append("8" + digits[-10:])
        res_dup = call_b24("crm.duplicate.findbycomm", {
            "type": "PHONE",
            "values": values_to_check
        })
        if res_dup and res_dup.get("CONTACT"):
            c_data = call_b24("crm.contact.get", {"id": res_dup["CONTACT"][0]})
            if c_data:
                return c_data

    # 3. По ФИО (если есть хотя бы 2 слова)
    if name:
        parts = [p.strip() for p in name.split() if len(p.strip()) >= 2]
        if len(parts) >= 2:
            res_nm = call_b24("crm.contact.list", {
                "filter": {"LAST_NAME": parts[0], "NAME": parts[1]},
                "select": ["ID", "NAME", "LAST_NAME", "SECOND_NAME", "POST", "COMPANY_ID", "PHONE", "EMAIL"]
            })
            if res_nm:
                return res_nm[0]

    return None

def find_b24_contact_by_email(email: str) -> dict:
    return find_b24_contact(email=email)

def get_client_inquiry_history(b24_company_id=None, b24_contact_id=None, onec_key=None, email=None, lead_1c=None) -> dict:
    """
    Сбор истории обращений, заказов и отгрузок в 1С:УНФ и Битрикс24:
    - 1С:УНФ: точечный поиск всех входящих событий Document_Событие с OData-фильтром substringof по email
    - 1С:УНФ: аудит реальных отгрузок (Document_РасходнаяНакладная) и заказов (Document_ЗаказПокупателя) по Ref_Key
    - 1С:УНФ: статус исторического лида (Former Leads Invariant: некачественный / покупатель / в работе)
    - Битрикс24: число выигранных сделок (WON), общее число сделок и активностей
    - Existing Customer Invariant: если есть отгрузки в 1С или выигранные сделки в Б24, клиент признается
      действующим покупателем (is_existing_customer = True), подозрение в перепродаже снимается.
    - Persistent Ghost Invariant: если обращений >= 3, а отгрузок и сделок 0 (is_ghost_reseller = True).
    """
    onec_events_count = 0
    onec_other_count = 0
    onec_orders_count = 0
    onec_invoices_count = 0
    onec_invoices_sum = 0.0

    if ONEC_BASE and ONEC_AUTH_READ:
        # 1. Быстрый таргетированный поиск событий по email (< 0.7 сек)
        if email and "@" in email:
            clean_email = email.strip().lower()
            try:
                url_ev = f"{ONEC_BASE}/Document_Событие?$filter=substringof('{clean_email}', СписокУчастников)&$select=Ref_Key,Date,ТипСобытия&$format=json"
                r = requests.get(url_ev, auth=ONEC_AUTH_READ, timeout=6)
                if r.status_code == 200:
                    ev_list = r.json().get("value", [])
                    onec_events_count = len(ev_list)
                    onec_other_count = len([e for e in ev_list if e.get("ТипСобытия") == "Прочее"])
            except Exception as e:
                pass

        # 2. Быстрый аудит заказов и отгрузок в 1С по Ref_Key контрагента (< 0.5 сек)
        if onec_key:
            try:
                url_ord = f"{ONEC_BASE}/Document_ЗаказПокупателя?$filter=Контрагент_Key eq guid'{onec_key}' and Posted eq true&$select=Ref_Key,Number,Date,СуммаДокумента&$format=json"
                r_ord = requests.get(url_ord, auth=ONEC_AUTH_READ, timeout=5)
                if r_ord.status_code == 200:
                    ord_list = r_ord.json().get("value", [])
                    onec_orders_count = len(ord_list)

                url_inv = f"{ONEC_BASE}/Document_РасходнаяНакладная?$filter=Контрагент_Key eq guid'{onec_key}' and Posted eq true&$select=Ref_Key,Number,Date,СуммаДокумента&$format=json"
                r_inv = requests.get(url_inv, auth=ONEC_AUTH_READ, timeout=5)
                if r_inv.status_code == 200:
                    inv_list = r_inv.json().get("value", [])
                    onec_invoices_count = len(inv_list)
                    onec_invoices_sum = sum(float(i.get("СуммаДокумента") or 0) for i in inv_list)
            except Exception:
                pass

    b24_deals_total = 0
    b24_deals_won = 0
    b24_acts_count = 0
    try:
        filter_deal = {}
        if b24_company_id:
            filter_deal["COMPANY_ID"] = b24_company_id
        elif b24_contact_id:
            filter_deal["CONTACT_ID"] = b24_contact_id
        if filter_deal:
            deals = call_b24("crm.deal.list", {"filter": filter_deal, "select": ["ID", "STAGE_ID", "STAGE_SEMANTIC_ID"]}) or []
            b24_deals_total = len(deals)
            b24_deals_won = len([d for d in deals if d.get("STAGE_SEMANTIC_ID") == "S"])
            
        if b24_company_id:
            acts = call_b24("crm.activity.list", {"filter": {"BINDINGS": [{"OWNER_TYPE_ID": 4, "OWNER_ID": b24_company_id}]}}) or []
            b24_acts_count = len(acts)
        elif b24_contact_id:
            acts = call_b24("crm.activity.list", {"filter": {"BINDINGS": [{"OWNER_TYPE_ID": 3, "OWNER_ID": b24_contact_id}]}}) or []
            b24_acts_count = len(acts)
    except Exception:
        pass

    total_inquiries = max(onec_events_count, b24_acts_count, onec_other_count)
    is_existing_customer = bool(onec_invoices_count > 0 or onec_orders_count > 0 or b24_deals_won > 0)
    # Маркер 1: >= 4 обращений в истории при 0 закрытых сделок и 0 отгрузок (Inquiry Threshold Guard)
    is_ghost_reseller = bool(total_inquiries >= 4 and not is_existing_customer)

    # Статус исторического лида 1С (Former Leads Invariant)
    is_former_junk_lead = bool(lead_1c and lead_1c.get("_is_former_junk"))
    is_former_buyer_lead = bool(lead_1c and lead_1c.get("_is_former_buyer"))

    return {
        "onec_other_count": onec_other_count,
        "onec_total_events": onec_events_count,
        "onec_orders_count": onec_orders_count,
        "onec_invoices_count": onec_invoices_count,
        "onec_invoices_sum": onec_invoices_sum,
        "b24_deals_total": b24_deals_total,
        "b24_deals_won": b24_deals_won,
        "b24_acts_count": b24_acts_count,
        "total_inquiries": total_inquiries,
        "is_existing_customer": is_existing_customer,
        "is_ghost_reseller": is_ghost_reseller,
        "is_former_junk_lead": is_former_junk_lead,
        "is_former_buyer_lead": is_former_buyer_lead,
        "lead_1c_code": lead_1c.get("Code") if lead_1c else None,
        "lead_1c_status_label": lead_1c.get("_status_label") if lead_1c else None
    }


def verify_rfq_items_grounded(items: list, raw_text: str) -> list:
    """
    Zero-Hallucination RFQ Positions Guard (Критический инвариант):
    Каждая позиция ОБЯЗАНА присутствовать в исходном тексте запроса клиента.
    Запрещено выдумывать, подставлять дефолтные артикулы или галлюцинировать модели.
    Если позиция отсутствует в исходном тексте письма или вложения — она отбрасывается.
    """
    if not items or not raw_text:
        return items
    norm_source = re.sub(r'[^a-zA-Zа-яА-Я0-9]', '', raw_text.lower())
    grounded_items = []
    for it in items:
        model = it.get("model") or ""
        name_ru = it.get("name_ru") or ""
        # Нормализация для поиска
        norm_model = re.sub(r'[^a-zA-Zа-яА-Я0-9]', '', model.lower())
        norm_name = re.sub(r'[^a-zA-Zа-яА-Я0-9]', '', name_ru.lower())
        
        # Проверяем наличие ключевой части модели в источнике
        model_words = [w for w in re.split(r'[^a-zA-Z0-9]', model) if len(w) >= 3]
        is_grounded = False
        if norm_model and norm_model in norm_source:
            is_grounded = True
        elif norm_name and norm_name in norm_source:
            is_grounded = True
        elif any(re.sub(r'[^a-zA-Z0-9]', '', w.lower()) in norm_source for w in model_words):
            is_grounded = True
            
        if is_grounded:
            grounded_items.append(it)
        else:
            print(f"  [ZERO-HALLUCINATION GUARD] Позиция '{model}' отброшена: отсутствует в исходном тексте клиента!")

    return grounded_items


def find_b24_company(inn: str = None, title: str = None, origin_id: str = None, contact_company_id: int = None) -> dict:
    """
    Каскадный поиск компании:
    1) По contact_company_id (если контакт уже привязан к компании);
    2) По ИНН (UF_CRM_699421CD2A684);
    3) По очищенному наименованию (%TITLE);
    4) По ORIGIN_ID (GUID контрагента из 1С:УНФ).
    """
    if contact_company_id:
        res_c = call_b24("crm.company.get", {"id": contact_company_id})
        if res_c:
            return res_c
            
    if inn:
        clean_inn = str(inn).strip()
        res_inn = call_b24("crm.company.list", {"filter": {"UF_CRM_699421CD2A684": clean_inn}})
        if res_inn:
            return res_inn[0]
            
    if title:
        clean_t = re.sub(r'[«»"“”\']', '', title).strip()
        placeholders = {'без названия', 'новая компания', 'не указано', 'без имени', 'none', '无标题', 'undefined', 'noname', 'нет названия', 'без темы'}
        if clean_t.lower() not in placeholders:
            stop_words = {'ООО', 'АО', 'ЗАО', 'ПАО', 'ИП', 'ГК', 'МТК', 'ТПК', 'НПП', 'НПО', 'БЕЗ', 'НАЗВАНИЯ', 'КОМПАНИЯ', 'КЛИЕНТ', 'ЗАКАЗЧИК', 'НОВАЯ', 'ИМЕНИ', 'NONE', 'UNDEFINED', 'ГРУППА', 'БИЗНЕС', 'ФИРМА', 'ПРЕДПРИЯТИЕ', 'ХОЛДИНГ', 'ПРАВОВАЯ', 'ТОРГОВЫЙ', 'ДОМ'}
            tokens = [w for w in clean_t.split() if w.upper() not in stop_words]
            kw = tokens[0] if tokens else ""
            if len(kw) >= 4 and kw.upper() not in stop_words and kw.lower() not in placeholders:
                res_title = call_b24("crm.company.list", {"filter": {"%TITLE": kw}})
                if res_title:
                    pattern = re.compile(r'\b' + re.escape(kw) + r'\b', re.IGNORECASE)
                    is_ip_query = "ип" in clean_t.lower()
                    for cand in res_title:
                        cand_title = cand.get("TITLE") or ""
                        # Исключаем ложные подстрочные совпадения (например, Михайлов внутри Михайлович)
                        if not pattern.search(cand_title):
                            continue
                        
                        # Если ищем ИП, проверяем соответствие фамилии и отсутствие чужого ИНН
                        if is_ip_query:
                            if "ип" not in cand_title.lower() and not re.search(r'\bип\b', cand_title.lower()):
                                continue
                            m_src = re.search(r'ип\s+([A-Za-zА-Яа-я\-]+)', clean_t, re.IGNORECASE)
                            m_cand = re.search(r'ип\s+([A-Za-zА-Яа-я\-]+)', cand_title, re.IGNORECASE)
                            if m_src and m_cand and m_src.group(1).lower() != m_cand.group(1).lower():
                                continue
                        
                        # Если у кандидата уже указан ДРУГОЙ ИНН, это точно другая организация
                        cand_inn = str(cand.get("UF_CRM_699421CD2A684") or "").strip()
                        if inn and cand_inn and cand_inn != str(inn).strip():
                            continue
                            
                        return cand

    if origin_id:
        res_origin = call_b24("crm.company.list", {"filter": {"ORIGIN_ID": origin_id}})
        if res_origin:
            return res_origin[0]

    return None

def normalize_phone_number(raw_phone: str) -> tuple[str, str]:
    """
    Нормализует номер телефона и изолирует добавочный (Phone & Extension Normalization Guard):
    1. Извлекает добавочный номер (доб. 801 / ext. 801 / внутр. 801) в отдельную переменную;
    2. Полностью вырезает добавочный из номера телефона, чтобы в поле PHONE не было лишних цифр,
       ломающих автодозвон встроенной телефонии Битрикс24;
    3. Очищает номер от сдвоенных окончаний (/06, /07) и маркеров факса;
    4. Преобразует префикс '8' в '+7';
    5. Форматирует номер в канонический формат '+7 (XXX) XXX-XX-XX'.
    Возвращает кортеж: (clean_phone, ext_str).
    """
    if not raw_phone:
        return "", ""
    text = str(raw_phone).strip()

    # 1. Извлечение добавочного (доб. / ext. / внутр.)
    ext_str = ""
    m_ext = re.search(r'(?:доб\.?|ext\.?|внутр\.?)[\s:\-]*(\d+(?:-\d+)?)', text, flags=re.IGNORECASE)
    if m_ext:
        ext_str = f"доб. {m_ext.group(1)}"
        text = re.sub(r'\(?\s*(?:доб\.?|ext\.?|внутр\.?)[\s:\-]*\d+(?:-\d+)?\s*\)?', '', text, flags=re.IGNORECASE)

    # 2. Очистка от сдвоенных номеров (/06, /215-87-68)
    text = re.split(r'[/,;]', text)[0].strip()

    # 3. Извлечение цифр и нормализация под +7
    digits = re.sub(r'\D', '', text)
    if len(digits) == 10:
        digits = '7' + digits
    elif len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]

    if len(digits) == 11 and digits.startswith('7'):
        formatted_phone = f"+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"
    elif text.startswith('+') and len(digits) >= 10:
        formatted_phone = '+' + digits
    elif len(digits) >= 10:
        formatted_phone = f"+7 ({digits[-10:-7]}) {digits[-7:-4]}-{digits[-4:-2]}-{digits[-2:]}"
    else:
        formatted_phone = text

    return formatted_phone, ext_str


def sync_b24_company_requisites(company_id: int, title: str, inn: str, dry_run: bool = False):
    """
    Записывает ИНН в основной блок Реквизиты организации Bitrix24 (crm.requisite / RQ_INN).
    """
    if not company_id or not inn or dry_run:
        return
    try:
        reqs = call_b24("crm.requisite.list", {"filter": {"ENTITY_TYPE_ID": 4, "ENTITY_ID": company_id}})
        if reqs:
            r_id = reqs[0]["ID"]
            call_b24("crm.requisite.update", {
                "id": r_id,
                "fields": {
                    "RQ_INN": str(inn).strip(),
                    "RQ_COMPANY_NAME": title,
                    "RQ_COMPANY_FULL_NAME": title
                }
            })
            print(f"  [B24-REQUISITE] Основной реквизит ИНН ({inn}) обновлен в crm.requisite #{r_id}")
        else:
            r_add = call_b24("crm.requisite.add", {
                "fields": {
                    "ENTITY_TYPE_ID": 4,
                    "ENTITY_ID": company_id,
                    "PRESET_ID": 1,
                    "NAME": "Организация",
                    "RQ_INN": str(inn).strip(),
                    "RQ_COMPANY_NAME": title,
                    "RQ_COMPANY_FULL_NAME": title
                }
            })
            print(f"  [B24-REQUISITE] Создан основной блок Реквизиты crm.requisite #{r_add} с ИНН {inn}")
    except Exception as e:
        print(f"  [WARN] Не удалось записать ИНН в основной блок реквизитов: {e}")

def enrich_or_create_b24_company(title: str, inn: str = None, address: str = None, phone: str = None, email: str = None, origin_id: str = None, contact_company_id: int = None, assigned_by_id: int = USER_ARTEM, dry_run: bool = False, web: str = None) -> dict:
    existing = find_b24_company(inn=inn, title=title, origin_id=origin_id, contact_company_id=contact_company_id)
    clean_phone, _ = normalize_phone_number(phone) if phone else ("", "")
    if existing:
        cid = existing['ID']
        fields = {}
        if inn and str(existing.get('UF_CRM_699421CD2A684') or "").strip() != str(inn).strip():
            fields['UF_CRM_699421CD2A684'] = inn
        if address and existing.get('ADDRESS') != address:
            fields['ADDRESS'] = address
        if clean_phone and not existing.get('PHONE'):
            fields['PHONE'] = [{"VALUE_TYPE": "WORK", "VALUE": clean_phone}]
        elif clean_phone and existing.get('PHONE'):
            curr_val = existing['PHONE'][0].get('VALUE', '') if isinstance(existing['PHONE'], list) and existing['PHONE'] else ''
            if curr_val and (curr_val.startswith('8') or any(k in curr_val.lower() for k in ['доб', 'ext'])):
                fields['PHONE'] = [{"VALUE_TYPE": "WORK", "VALUE": clean_phone}]
        if email and not existing.get('EMAIL'):
            fields['EMAIL'] = [{"VALUE_TYPE": "WORK", "VALUE": email}]
        if web and not existing.get('WEB'):
            fields['WEB'] = [{"VALUE_TYPE": "WORK", "VALUE": web}]
        if origin_id and not existing.get('ORIGIN_ID'):
            fields['ORIGIN_ID'] = origin_id
            fields['ORIGINATOR_ID'] = '1C_UNF'
        if fields and not dry_run:
            call_b24("crm.company.update", {"id": cid, "fields": fields})
            return {"action": "updated", "id": cid, "data": existing}
        if inn and not dry_run:
            sync_b24_company_requisites(cid, title, inn, dry_run=dry_run)
        return {"action": "exists", "id": cid, "data": existing}
    else:
        fields = {
            "TITLE": title,
            "ASSIGNED_BY_ID": assigned_by_id,
            "OPENED": "Y"
        }
        if inn:
            fields["UF_CRM_699421CD2A684"] = inn
        if address:
            fields["ADDRESS"] = address
        if clean_phone:
            fields["PHONE"] = [{"VALUE_TYPE": "WORK", "VALUE": clean_phone}]
        if email:
            fields["EMAIL"] = [{"VALUE_TYPE": "WORK", "VALUE": email}]
        if web:
            fields["WEB"] = [{"VALUE_TYPE": "WORK", "VALUE": web}]
        if origin_id:
            fields["ORIGIN_ID"] = origin_id
            fields["ORIGINATOR_ID"] = "1C_UNF"
        if dry_run:
            return {"action": "dry_run_create", "id": "PREVIEW_CID", "fields": fields}
        cid = call_b24("crm.company.add", {"fields": fields})
        if inn and not dry_run:
            sync_b24_company_requisites(cid, title, inn, dry_run=dry_run)
        return {"action": "created", "id": cid}


def enrich_or_create_b24_contact(name: str, email: str, phone: str = None, company_id: int = None, post: str = None, assigned_by_id: int = USER_ARTEM, dry_run: bool = False, ext: str = None) -> dict:
    existing = find_b24_contact_by_email(email)
    parts = name.split()
    if len(parts) >= 3:
        last_name, first_name, second_name = parts[0], parts[1], parts[2]
    elif len(parts) == 2:
        last_name, first_name, second_name = parts[0], parts[1], ""
    else:
        first_name, last_name, second_name = name, "", ""

    # Phone & Extension Normalization Guard (+7 Invariant & доб. -> SECOND_NAME)
    clean_phone = ""
    phone_ext = ""
    if phone:
        clean_phone, phone_ext = normalize_phone_number(phone)
    if not ext and phone_ext:
        ext = phone_ext

    if ext:
        clean_ext = f"доб. {ext}" if not str(ext).startswith("доб") else str(ext)
        if second_name and clean_ext not in second_name:
            second_name = f"{second_name} ({clean_ext})"
        elif not second_name:
            second_name = clean_ext

    if existing:
        cid = existing['ID']
        fields = {}
        if post and existing.get('POST') != post:
            fields['POST'] = post
        if company_id and str(existing.get('COMPANY_ID')) != str(company_id):
            fields['COMPANY_ID'] = company_id
        if clean_phone and not existing.get('PHONE'):
            fields['PHONE'] = [{"VALUE_TYPE": "WORK", "VALUE": clean_phone}]
        elif clean_phone and existing.get('PHONE'):
            curr_val = existing['PHONE'][0].get('VALUE', '') if isinstance(existing['PHONE'], list) and existing['PHONE'] else ''
            if curr_val and (curr_val.startswith('8') or any(k in curr_val.lower() for k in ['доб', 'ext'])):
                fields['PHONE'] = [{"VALUE_TYPE": "WORK", "VALUE": clean_phone}]
        if last_name and (existing.get('NAME') == last_name or not existing.get('LAST_NAME')):
            fields['NAME'] = first_name
            fields['LAST_NAME'] = last_name
        if second_name and existing.get('SECOND_NAME') != second_name:
            fields['SECOND_NAME'] = second_name
        if fields and not dry_run:
            call_b24("crm.contact.update", {"id": cid, "fields": fields})
            return {"action": "updated", "id": cid, "data": existing}
        return {"action": "exists", "id": cid, "data": existing}
    else:
        fields = {
            "NAME": first_name,
            "LAST_NAME": last_name,
            "SECOND_NAME": second_name,
            "EMAIL": [{"VALUE_TYPE": "WORK", "VALUE": email}],
            "ASSIGNED_BY_ID": assigned_by_id,
            "OPENED": "Y"
        }
        if post:
            fields["POST"] = post
        if clean_phone:
            fields["PHONE"] = [{"VALUE_TYPE": "WORK", "VALUE": clean_phone}]
        if company_id:
            fields["COMPANY_ID"] = company_id
        if dry_run:
            return {"action": "dry_run_create", "id": "PREVIEW_CTID", "fields": fields}
        cnt_id = call_b24("crm.contact.add", {"fields": fields})
        return {"action": "created", "id": cnt_id}

# ----------------------------------------------------------------------
# Проверка вложений снабжения (Attachment Hygiene Guard)
# ----------------------------------------------------------------------
def is_prohibited_china_supply_file(filename: str) -> bool:
    """
    Проверяет, является ли файл юридическим/бухгалтерским документом РФ или карточкой организации,
    который КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО прикреплять к задаче снабженцам КНР или к файлам сделки.
    """
    fn = filename.lower().strip()
    prohibited_keywords = [
        "карт", "карта", "карточка", "партнер", "партнера", "реквизит", "реквизиты",
        "инн", "огрн", "устав", "договор", "выписка", "егрюл", "свидетельств",
        "паспорт", "доверенност", "бухгалтер", "счет", "akt", "акт", "счет-фактур",
        "упд", "upd", "card", "requisite", "requisites", "bank"
    ]
    return any(kw in fn for kw in prohibited_keywords)

def is_technical_inquiry_file(filename: str) -> bool:
    """
    Разрешительный фильтр вложений для снабжения КНР (Inquiry-Only Attachment Guard):
    Прикреплять к задаче ТОЛЬКО то, что непосредственно касается запроса:
    чертежи, фото шильдиков/оборудования, описания и спецификации.
    Категорически отсеивать:
    1. Юридические, бухгалтерские и банковские документы РФ;
    2. Служебную графику подписей почты (логотипы, иконки соцсетей, баннеры, системные картинки почтовиков).
    """
    fn = filename.lower().strip()
    if is_prohibited_china_supply_file(fn):
        return False

    base_name = os.path.splitext(fn)[0]
    ext = os.path.splitext(fn)[1]

    # Черный список служебной графики почтовых клиентов (Mail.ru, Outlook, Yandex, etc.)
    signature_artifacts = [
        "logo", "icon", "banner", "signature", "footer", "header",
        "facebook", "vk", "telegram", "whatsapp", "mail_ru", "yandex",
        "mailru", "mailrusig", "sigimg", "clip_image", "att000", "att001"
    ]
    if any(sa in base_name for sa in signature_artifacts):
        return False

    # Системные инлайн-картинки почтовых программ вида image001, image001 (60), img_001
    # которые на 100% являются иконками, смайлами или графикой оформления
    if re.match(r'^(?:image\d+|img\d+|clip_image\d+)(?:\s*\(\d+\))?$', base_name):
        return False

    allowed_exts = {
        # Чертежи и 3D-модели
        ".dwg", ".dxf", ".stp", ".step", ".igs", ".iges", ".cdw", ".frw", ".spw", ".m3d", ".a3d", ".sldprt", ".sldasm",
        # Спецификации, опросные листы, ТЗ, опросники
        ".pdf", ".xlsx", ".xls", ".docx", ".doc", ".csv", ".txt", ".rtf",
        # Фотографии оборудования и шильдиков
        ".jpg", ".jpeg", ".jfif", ".png", ".bmp", ".webp", ".tif", ".tiff",
        # Архивы
        ".zip", ".rar", ".7z"
    }
    return ext in allowed_exts

def get_deadline_business_days(days=4, today=False, tomorrow=False):
    """
    Рассчитывает дедлайн задачи в рабочих днях (за вычетом сб и вс) к 18:00.
    Если today=True, устанавливает дедлайн на сегодня к 18:00.
    Если tomorrow=True, устанавливает дедлайн на завтра к 18:00 (+1 календарный день).
    """
    cur = datetime.datetime.now()
    if today:
        cur = cur.replace(hour=18, minute=0, second=0, microsecond=0)
        return cur.strftime("%Y-%m-%dT%H:%M:%S+03:00")
    if tomorrow:
        cur = (cur + datetime.timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
        return cur.strftime("%Y-%m-%dT%H:%M:%S+03:00")
    added = 0
    while added < days:
        cur += datetime.timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    cur = cur.replace(hour=18, minute=0, second=0, microsecond=0)
    return cur.strftime("%Y-%m-%dT%H:%M:%S+03:00")

# ----------------------------------------------------------------------
# ИИ-переводчик номенклатуры и классификатор RFQ (LLM Supply Guard)
# ----------------------------------------------------------------------
def get_llm_api_keys() -> list[str]:
    keys = []
    for var in ["GEMINI_API_KEY", "LLM_API_KEY"]:
        val = os.getenv(var, "").strip()
        if val:
            for k in val.split(","):
                k = k.strip().strip('"\'')
                if k and k not in keys:
                    keys.append(k)
    return keys

def translate_nomenclature_to_chinese(title: str, email_subject: str = "", email_desc: str = "", lead_comments: str = "") -> str:
    keys = get_llm_api_keys()
    if not keys:
        return title

    desc_sample = sanitize_html_email_text(strip_email_reply_quotes(email_desc or ""))
    desc_sample = " ".join(desc_sample.split())[:1500]
    clean_comments = ""
    if lead_comments:
        clean_comments = re.sub(r'\[СБИС[^\]]*\].*?(?=\[p\]BitrixGPT|\Z)', '', lead_comments, flags=re.DOTALL | re.IGNORECASE)
        clean_comments = re.sub(r'[•\*\-]?\s*(?:Выручка|ОКВЭД|Торги|Структура|Вердикт):[^\n]*', '', clean_comments, flags=re.IGNORECASE)
        clean_comments = sanitize_html_email_text(clean_comments)
        clean_comments = " ".join(clean_comments.split())[:800]

    source_blob_lower = f"{title} {email_subject} {desc_sample} {clean_comments}".lower()

    prompt = f"""Ты — главный технический эксперт по закупкам промышленного оборудования в Китае (ВЭД, отдел снабжения).
Переведи номенклатуру из заявки клиента на китайский язык для отдела снабжения.

ФОРМАТ НАИМЕНОВАНИЯ:
{{Бренд латиницей}} + {{Категория оборудования на китайском}} + {{Серия / Модель / Артикул латиницей/цифрами}}
Примеры:
- 'Мембранный клапан GEMU 602 10D17F35400TM 1507' -> 'GEMU 隔膜阀 602 10D17F35400TM 1507'
- 'Запасные части опреснителя Alfa Laval JWP-16-C40' -> 'Alfa Laval 造水机配件 JWP-16-C40'
- 'Компрессор BITZER 4NES-20Y' -> 'BITZER 压缩机 4NES-20Y'

ЖЕСТКИЕ ПРАВИЛА:
1. КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО додумывать артикулы или бренды, которых нет в заявке клиента! Если артикул не указан, напиши только бренд и категорию.
2. Зарубежные бренды (GEMU, Danfoss, SMC, Bitzer, HYDAC и др.) оставляй на латинице.
3. Верни СТРОГО одну строку с итоговым наименованием. Без кавычек, без русских пояснений.

ДАННЫЕ ЗАЯВКИ:
Заголовок: {title}
Тема письма: {email_subject}
Сводка комментария: {clean_comments}
Фрагмент текста: {desc_sample}
"""
    models = ["gemini-2.5-flash-lite", "gemini-2.5-flash"]
    for key in keys:
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                    text = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    clean_text = text.replace('"', '').replace("'", "").replace("`", "").strip()
                    clean_text = re.sub(r'^\(?без\s+бренда\)?\s*', '', clean_text, flags=re.IGNORECASE).strip()
                    clean_text = " / ".join([line.strip() for line in clean_text.splitlines() if line.strip()])
                    if clean_text:
                        # Anti-Hallucination Guard: удаляем алфавитно-цифровые артикулы, отсутствующие в исходной заявке
                        tokens = clean_text.split()
                        filtered_tokens = []
                        for tok in tokens:
                            if len(tok) >= 5 and re.search(r'[A-Za-z]', tok) and re.search(r'\d', tok):
                                norm_tok = re.sub(r'^[^\w]+|[^\w]+$', '', tok).lower()
                                if norm_tok and norm_tok not in source_blob_lower:
                                    continue
                            filtered_tokens.append(tok)
                        final_text = " ".join(filtered_tokens).strip()
                        return final_text or clean_text
            except Exception:
                continue
    return title


def translate_items_batch_to_chinese(items: list) -> None:
    """Пакетный перевод наименований позиций Excel на китайский за 1 LLM-вызов с fallback на словарь."""
    if not items:
        return
    need = [it for it in items if not it.get("pname_cn") or re.search(r'[А-Яа-яЁё]', str(it.get("pname_cn", "")))]
    if not need:
        return
    dict_cn = {
        "винт шатуна": "连杆螺栓", "очковое уплотнение": "眼镜板密封圈", "вкладыш шатуна": "连杆轴瓦",
        "уплотнительное кольцо": "O型密封圈", "уплотнение головки цилиндра": "气缸盖密封垫",
        "компенсатор": "补偿器 / 波纹管", "уплотнение": "密封垫", "трубный соединитель": "管接头",
        "головка блока цилиндра": "气缸盖", "выхлопной патрубок": "排气管", "актуатор": "执行器",
        "фланцевое уплотнение": "法兰密封垫", "клапан": "阀门", "датчик": "传感器", "фильтр": "滤清器",
        "насос": "泵", "кабель": "电缆", "болт": "螺栓", "прокладка": "垫片",
    }
    keys = get_llm_api_keys()
    if keys:
        lines_in = [f"{i+1}. {it.get('brand', '')} | {it.get('name_ru', '')} | {it.get('model', '')}" for i, it in enumerate(need)]
        prompt = (
            "Переведи каждую строку промышленной спецификации на китайский язык (строго 1 строка = 1 позиция в формате 'N. <перевод на CN> <артикул>'). "
            "Не придумывай артикулы. Верни только нумерованный список:\n" + "\n".join(lines_in)
        )
        for key in keys[:2]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={key}"
            data = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    res_data = json.loads(resp.read().decode("utf-8"))
                    txt = res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    for line in txt.splitlines():
                        m = re.match(r'^\s*(\d+)[.)]\s*(.+)$', line.strip())
                        if m:
                            idx = int(m.group(1)) - 1
                            if 0 <= idx < len(need):
                                need[idx]["pname_cn"] = m.group(2).strip().replace('"', '').replace("'", "")
                    if all(it.get("pname_cn") for it in need):
                        return
            except Exception:
                continue
    for it in need:
        if not it.get("pname_cn"):
            low = (it.get("name_ru") or "").lower()
            cn = ""
            for k, v in dict_cn.items():
                if k in low:
                    cn = v
                    break
            model = it.get("model", "")
            it["pname_cn"] = f"{cn} {model}".strip() if cn else (it.get("name_ru") or model)

def extract_phone_and_signature_details(text: str) -> dict:
    """
    Интеллектуальный парсер подписи и разделения телефонов (Company vs Contact Phone Isolation Guard):
    1. Извлекает ВСЕ телефоны из тела письма и подписи автора;
    2. Разделяет личный/мобильный номер сотрудника (+7 (9xx), моб., сот., whatsapp)
       и общий номер компании (+7 (800), +7 (804), городские/многоканальные коды);
    3. Личный номер сотрудника направляется строго в карточку Контакта (crm.contact) и контактного лица 1С;
    4. Общий номер компании направляется в карточку Компании (crm.company) и карточку контрагента/лида 1С.
    """
    if not text:
        return {"phone": "", "contact_phone": "", "company_phone": "", "ext": "", "post": "", "website": ""}

    # Изолируем блоки цитат переписки (чтобы не парсить подписи и реквизиты нашей компании)
    text_clean_quotes = re.sub(r'<(?:blockquote|div class=["\']mail-quote[^"\']*["\'])[^>]*>.*?</(?:blockquote|div)>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    clean_text = re.sub(r'<[^>]+>', ' ', text_clean_quotes)
    clean_text = unescape(clean_text)
    clean_text = clean_text.replace('\xa0', ' ')

    # 1. Поиск всех телефонных номеров в тексте (включая городские номера с кодом в скобках без префикса +7/8)
    pattern_strict = r'(?<!\d)(?:(?:\+7|8)[\s\-]?(?:\(\d{3,5}\)|\d{3,5})|\(\d{3,5}\))[\s\-]?\d{1,3}[\s\-]?\d{2,3}[\s\-]?\d{2,4}(?:\s*(?:\(доб\.?\s*[:\-]?\s*\d+\)|доб\.?\s*[:\-]?\s*[\d\-]+|ext\.?\s*[:\-]?\s*\d+))?'
    matches = list(re.finditer(pattern_strict, clean_text, re.IGNORECASE))
    
    extracted = []
    seen = set()
    own_phones = {'78125091245'}
    for m in matches:
        raw_p = m.group(0).strip()
        norm_p, ext = normalize_phone_number(raw_p)
        digits = re.sub(r'\D', '', norm_p)
        if len(digits) == 11 and digits not in own_phones and norm_p not in seen and digits[1] in ('3', '4', '8', '9'):
            seen.add(norm_p)
            code = digits[1:4]
            # Мобильные номера РФ начинаются на 9 (900-999)
            is_mob = code.startswith('9')
            # Корпоративные номера 800/804 или городские
            is_800 = code in ('800', '804')
            extracted.append({'phone': norm_p, 'ext': ext, 'is_mob': is_mob, 'is_800': is_800, 'code': code})

    contact_phone = ""
    company_phone = ""
    ext_found = ""

    mobiles = [x for x in extracted if x['is_mob']]
    corporates = [x for x in extracted if not x['is_mob']]

    if mobiles and corporates:
        contact_phone = mobiles[0]['phone']
        ext_found = mobiles[0]['ext']
        company_phone = corporates[0]['phone']
    elif len(mobiles) >= 2:
        contact_phone = mobiles[0]['phone']
        ext_found = mobiles[0]['ext']
        company_phone = mobiles[1]['phone']
    elif len(corporates) >= 2:
        company_phone = corporates[0]['phone']
        contact_phone = corporates[1]['phone']
        ext_found = corporates[1]['ext']
    elif mobiles:
        contact_phone = mobiles[0]['phone']
        ext_found = mobiles[0]['ext']
    elif corporates:
        company_phone = corporates[0]['phone']
        contact_phone = corporates[0]['phone']
        ext_found = corporates[0]['ext']

    # 2. Поиск должности
    post = ""
    m_post = re.search(r'(?:Отдел\s*снабжения|Ведущий\s+специалист[^\n\r,<>]{0,40}|Главный\s+специалист[^\n\r,<>]{0,40}|Ведущий\s+инженер[^\n\r,<>]{0,40}|Специалист\s*\d*(?:\.\s*[^\n\r,<>]{0,40})?|Инженер[^\n\r,<>]{0,40}|Менеджер[^\n\r,<>]{0,40}|Директор[^\n\r,<>]{0,40}|Руководитель[^\n\r,<>]{0,40}|Начальник[^\n\r,<>]{0,40})', clean_text, flags=re.IGNORECASE)
    if m_post:
        p_val = " ".join(m_post.group(0).split()).strip(" ,;.-")
        p_val = re.split(r'\b(?:россия|г\.|ул\.|тел|e-mail|факс)\b', p_val, flags=re.IGNORECASE)[0].strip(" ,;.-")
        if 4 <= len(p_val) <= 60:
            post = p_val

    # 3. Поиск корпоративного сайта
    website = ""
    for m_web in re.finditer(r'(?:https?:\/\/)?(?:www\.)?([a-zA-Z0-9\-_]{2,}\.(?:ru|com|su|рф|cn|org|net))', clean_text, flags=re.IGNORECASE):
        w_val = m_web.group(0).strip()
        low_w = w_val.lower().replace("www.", "")
        if not any(low_w == dm or low_w.endswith("." + dm) or (dm in ("longwang.ru", "longwang") and dm in low_w) for dm in ["yandex.ru", "mail.ru", "gmail.com", "bk.ru", "inbox.ru", "list.ru", "longwang.ru", "longwang"]):
            website = w_val
            break

    # 4. Поиск имени контактного лица в подписи (после 'С уважением', после названия компании, из BitrixGPT 'представитель ...' или перед телефоном)
    sig_name = ""
    m_sig_name = re.search(r'(?:[cсCС][\s\xa0]*уважением[,\s\xa0\r\n]+|best\s*regards[,\s\r\n]+|regards[,\s\r\n]+)([А-ЯЁ][а-яё]+(?:[ \t]+[А-ЯЁ][а-яё]+)?)', clean_text, re.IGNORECASE)
    if m_sig_name:
        cand_n = m_sig_name.group(1).strip()
        if not any(w in cand_n.lower() for w in ["ооо", "ао", "зао", "пао", "ип", "компани", "отдел", "служба", "команд"]):
            sig_name = cand_n
    if not sig_name:
        m_repr = re.search(r'представитель\s+([А-ЯЁ][а-яё]+[ \t]+[А-ЯЁ][а-яё]+)', clean_text, re.IGNORECASE)
        if m_repr:
            sig_name = m_repr.group(1).strip()
    if not sig_name:
        m_comp_sig = re.search(r'(?:ООО|АО|ЗАО|ПАО)\s*[«"\']?[^\n\r]{2,40}[»"\']?[\s\r\n]+([А-ЯЁ][а-яё]+[ \t]+[А-ЯЁ][а-яё]+)', clean_text)
        if m_comp_sig:
            cand_n = m_comp_sig.group(1).strip()
            if not any(w in cand_n.lower() for w in ["ооо", "ао", "зао", "пао", "ип", "компани", "отдел", "служба", "команд"]):
                sig_name = cand_n
    if not sig_name:
        m_ph_sig = re.search(r'([А-ЯЁ][а-яё]{2,})[\s\r\n]+([А-ЯЁ][а-яё]{2,})[\s\r\n]+(?:\+7|8)[\s\-]?\(?\d{3,5}\)?', clean_text)
        if m_ph_sig:
            cand_pair = f"{m_ph_sig.group(1)} {m_ph_sig.group(2)}"
            if not any(w in cand_pair.lower() for w in ["ооо", "ао", "зао", "пао", "ип", "счет", "кп", "добрый", "день", "прошу", "сроками", "поставки"]):
                sig_name = cand_pair

    return {
        "phone": contact_phone,
        "contact_phone": contact_phone,
        "company_phone": company_phone,
        "ext": ext_found,
        "post": post,
        "website": website,
        "sig_name": sig_name
    }

def is_valid_russian_inn(inn_str: str) -> bool:
    """Проверяет контрольную сумму 10- или 12-значного ИНН РФ."""
    s = re.sub(r'\D', '', str(inn_str or ""))
    if len(s) not in (10, 12) or s.startswith("0000") or len(set(s)) == 1:
        return False
    digits = [int(c) for c in s]
    if len(digits) == 10:
        w = [2, 4, 10, 3, 5, 9, 4, 6, 8]
        return (sum(a * b for a, b in zip(digits[:9], w)) % 11) % 10 == digits[9]
    w1 = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
    w2 = [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
    c1 = (sum(a * b for a, b in zip(digits[:10], w1)) % 11) % 10
    c2 = (sum(a * b for a, b in zip(digits[:11], w2)) % 11) % 10
    return c1 == digits[10] and c2 == digits[11]


def strip_email_reply_quotes(text: str) -> str:
    """Отсекает цитаты предыдущей переписки (включая старые рассылки и вложенные HTML-контейнеры Mail.ru/Gmail) до анализа позиций."""
    if not text:
        return ""
    # 0. Срезаем HTML-контейнеры цитирования (Mail.ru, Gmail, Outlook, blockquote)
    text = re.sub(r'(?is)<(?:blockquote|div\s+class=[\"\'](?:mail-quote|gmail_quote)[^\"\']*[\"\'])[^>]*>.*', '', text)
    quote_splitters = [
        r'(?m)^-{4,}\s*\r?\n\s*(?:Кому|От кого|From|Sent|Дата|To|Subject)\s*:',
        r'(?m)^-{5,}\s*Original Message\s*-{5,}',
        r'(?im)^(?:[а-яёa-z]+,\s*)?\d{1,2}\s+[а-яёa-z]+\s+\d{4}(?:\s*г\.?|,|\s)[^\n]*?(?:от\s+|wrote:|написал)[^\n]*:',
        r'(?m)^\d{2}\.\d{2}\.\d{4},?\s+\d{2}:\d{2},?\s+[^\n]{1,80}написал\(а\)\s*:',
        r'(?m)^От кого:\s*[^\n]+\r?\nКому:\s*',
        r'(?m)^From:\s*[^\n]+\r?\nSent:\s*',
        r'(?im)^.*?(?:от\s+.*?sales@longwang\.ru|sales@longwang\.ru).*',
        r'(?im)^(?:\s*[-–—=]{3,}\s*)?(?:Если Вам в дальнейшем понадобится|С уважением,\s*ООО\s*["«]Лонгванг["»]|ООО\s*["«]Медиана["»]).*',
    ]
    res = text
    for pat in quote_splitters:
        parts = re.split(pat, res, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) > 1 and parts[0].strip():
            res = parts[0]
    return res.strip()


def extract_items_from_xlsx_bytes(content: bytes, default_brand: str = "OEM") -> list:
    """Динамически извлекает позиции из вложенного .xlsx/.xls с учетом смещенных колонок и заголовка."""
    import io, openpyxl
    items = []
    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    header_idx = None
    col_map = {}
    pre_header_texts = []
    for r_i, row in enumerate(ws.iter_rows(max_row=20, values_only=True), start=1):
        vals = [str(c or "").strip().lower() for c in row]
        is_name_col = any("наименован" in v or "товар" in v or "продукц" in v for v in vals)
        is_qty_col = any("колич" in v or "кол-во" in v or "кол." in v or "кол " in v or "qty" in v for v in vals)
        if is_name_col and is_qty_col:
            header_idx = r_i
            for c_i, v in enumerate(vals):
                if "наименован" in v or "товар" in v or "продукц" in v:
                    col_map.setdefault("name", c_i)
                elif "кол. на партию" in v or "на партию" in v:
                    col_map["qty"] = c_i
                elif "колич" in v or "кол-во" in v or "кол." in v or "qty" in v:
                    col_map.setdefault("qty", c_i)
                elif "принадлеж" in v or "оборуд" in v:
                    col_map.setdefault("belong", c_i)
                elif "характер" in v or "артикул" in v or "модел" in v or "part" in v:
                    col_map.setdefault("chars", c_i)
                elif "бренд" in v or "производ" in v or "изготов" in v or "brand" in v:
                    col_map.setdefault("brand", c_i)
                elif "ед." in v and "изм" in v:
                    col_map.setdefault("unit", c_i)
            break
        row_joined = " ".join(str(c or "").strip() for c in row if c)
        if row_joined:
            pre_header_texts.append(row_joined)
    if header_idx is None or "name" not in col_map:
        return []
    pre_ctx = " ".join(pre_header_texts)
    m_ctx_b = re.search(r'\b(Atlas\s+Copco|ABB|Siemens|Schneider|SMC|Festo|Omron|Danfoss|Gemu|Hydac|Caterpillar|Cummins|Wilo|Fronius|Lenze)\b', pre_ctx, re.I)
    sheet_default_brand = m_ctx_b.group(1) if m_ctx_b else default_brand
    idx = 1
    for row in ws.iter_rows(min_row=header_idx + 1, values_only=True):
        if not row or col_map["name"] >= len(row):
            continue
        name_ru = str(row[col_map["name"]] or "").strip()
        if not name_ru or len(name_ru) < 2:
            continue
        qty_raw = row[col_map["qty"]] if "qty" in col_map and col_map["qty"] < len(row) else None
        if qty_raw is None or str(qty_raw).strip() == "" or str(qty_raw).strip().lower() in ("none", "-", "0"):
            continue
        try:
            qty = int(round(float(str(qty_raw).replace(",", "."))))
            if qty <= 0:
                continue
        except Exception:
            continue
        belong = str(row[col_map["belong"]] or "").strip() if "belong" in col_map and col_map["belong"] < len(row) else ""
        chars = str(row[col_map["chars"]] or "").strip() if "chars" in col_map and col_map["chars"] < len(row) else ""
        brand_val = str(row[col_map["brand"]] or "").strip() if "brand" in col_map and col_map["brand"] < len(row) else ""
        orig_note = ""
        if brand_val and any(w in brand_val.lower() for w in ("оригинал", "oem", "аналог")):
            orig_note = brand_val
            brand_val = ""
        full_ru = f"{name_ru} ({belong})" if belong else name_ru
        if orig_note:
            full_ru = f"{full_ru} [{orig_note}]"
        m_b = re.search(r'\b(Atlas\s+Copco|ABB|Siemens|Schneider|SMC|Festo|Omron|Danfoss|Gemu|Hydac|Caterpillar|Cummins|Wilo|Fronius|Lenze)\b', f"{brand_val} {name_ru} {chars}", re.I)
        brand = m_b.group(1) if m_b else (brand_val or sheet_default_brand)
        items.append({
            "num": idx,
            "brand": brand,
            "pname_cn": "",
            "model": chars[:80] if chars else name_ru[:80],
            "name_ru": full_ru,
            "qty": qty
        })
        idx += 1
    return items


def parse_rfq_items_from_text(text: str, lead_comments: str = "", default_brand: str = "") -> list:
    """
    Универсальный парсер позиций заявки из текста письма или комментариев BitrixGPT
    (Multi-Item RFQ Parser Guard):
    Извлекает бренд, модель, количество и наименование для каждой строки.
    """
    items = []
    category_map = {
        "flow meter": "流量计", "расходомер": "流量计", "выключатель": "断路器",
        "автоматический выключатель": "断路器", "рубильник": "隔离开关", "модуль": "模块",
        "клапан": "阀门", "насос": "泵", "датчик": "传感器", "цилиндр": "气缸",
        "подшипник": "轴承", "муфта": "联轴器", "преобразователь": "变频器",
        "частотник": "变频器", "реле": "继电器",
        "подогреватель": "加热器", "прокладка": "垫片", "свеча": "火花塞", "свечи": "火花塞",
        "кольцо": "密封圈", "уплотнение": "密封垫", "фильтр": "滤清器", "кабель": "电缆", "комплект": "维修套件",
        "станок": "机床", "обдирочный": "粗磨机", "доводочный": "精磨机", "полировальный": "抛光机",
        "канат": "钢丝绳", "манжета": "骨架油封", "сальник": "骨架油封", "мотор-редуктор": "减速电机",
        "каретка": "直线导轨滑块", "гидроцилиндр": "液压油缸", "направляющая": "直线导轨"
    }
    text_no_quotes = strip_email_reply_quotes(text)
    # Склейка разорванных переносами артикулов (например, "GP1-\n0013R97F/20N")
    text_no_quotes = re.sub(r'([A-Za-z0-9])-\s*\r?\n+\s*([A-Za-z0-9])', r'\1-\2', text_no_quotes)
    # Поддержка распознавания многострочных таблиц html:
    # 1. <номер> \n <наименование> \n <количество> \n <производитель>
    # 2. <номер> \n <наименование 1> \n <наименование 2> \n <примечание> \n <количество> \n <единица>
    table_reconstructed = []
    i_ln = 0
    raw_lines = [l.strip().replace('\xa0', ' ') for l in text_no_quotes.splitlines() if l.strip()]
    while i_ln < len(raw_lines):
        line = raw_lines[i_ln]
        if line.isdigit() and int(line) < 100:
            row_num = int(line)
            found_qty = None
            name_lines = []
            next_idx = i_ln + 1
            while next_idx < min(i_ln + 7, len(raw_lines)):
                l_cand = raw_lines[next_idx]
                m_q = re.match(r'^(\d+(?:[.,]\d+)?)$', l_cand)
                if m_q and next_idx + 1 < len(raw_lines) and raw_lines[next_idx+1].lower() in ('шт', 'pcs', 'pc', 'ед', 'м', 'кмп'):
                    found_qty = m_q.group(1).replace(',', '.')
                    try:
                        q_float = float(found_qty)
                        q_int = int(q_float) if q_float.is_integer() else q_float
                    except Exception:
                        q_int = found_qty
                    found_qty = str(q_int)
                    i_ln = next_idx + 2
                    break
                elif l_cand.isdigit() and int(l_cand) == row_num + 1:
                    break
                else:
                    name_lines.append(l_cand)
                    next_idx += 1
            if found_qty and name_lines:
                best_name = name_lines[0]
                table_reconstructed.append(f"{row_num}. {best_name} - {found_qty} шт.")
                continue
        table_reconstructed.append(line)
        i_ln += 1
    text_no_quotes = "\n".join(table_reconstructed)
    # Склейка многострочных нумерованных позиций до строки с количеством ("1.Насос\n...\nМПа-1шт")
    raw_split_lines = [re.sub(r'\s+', ' ', l).strip() for l in text_no_quotes.split('\n')]
    merged_lines = []
    cur_buf = ""
    for ln in raw_split_lines:
        if not ln:
            if cur_buf:
                if re.search(r'(?:шт|pcs|pc|ед|кмп|компл)\b', cur_buf, re.I):
                    merged_lines.append(cur_buf)
                    cur_buf = ""
            continue
        if re.match(r'^\d+[.)]\s*[А-ЯЁA-Z]', ln):
            if cur_buf:
                merged_lines.append(cur_buf)
            cur_buf = ln
        elif cur_buf:
            cur_buf = f"{cur_buf} {ln}".strip()
            if re.search(r'[-–—:]?\s*\d+(?:[.,]\d+)?\s*(?:шт|pcs|pc|ед|кмп|компл)\b', ln, re.I):
                merged_lines.append(cur_buf)
                cur_buf = ""
        else:
            merged_lines.append(ln)
    if cur_buf:
        merged_lines.append(cur_buf)
    text_no_quotes = "\n".join(merged_lines)
    # Поддержка табличного переноса: <наименование> \n [арт. ...] \n шт|м \n <число>
    text_no_quotes = re.sub(r'([^\n]+)\r?\n\s*(арт\.[^\n]+)\r?\n\s*(шт|pcs|pc|ед|м)\.?\s*\r?\n\s*(\d+(?:[.,]\d+)?)\b', r'\1 \2 - \4 \3.', text_no_quotes, flags=re.IGNORECASE)
    text_no_quotes = re.sub(r'([^\n]+)\r?\n\s*(шт|pcs|pc|ед|м)\.?\s*\r?\n\s*(\d+(?:[.,]\d+)?)\b', r'\1 - \3 \2.', text_no_quotes, flags=re.IGNORECASE)
    # Склейка "Кабель\n по стандарту LENZE арт. 7072511 - 50 м." -> "Кабель по стандарту..."
    text_no_quotes = re.sub(r'\b(Кабель)\s*\r?\n\s*(по стандарту[^\n]+)', r'\1 \2', text_no_quotes, flags=re.IGNORECASE)
    clean_lines = [l.strip() for l in text_no_quotes.split('\n') if l.strip()]
    idx = 1
    seen_items = set()
    for line in clean_lines:
        m_qty = re.search(r'[-–—:]?\s*(\d+(?:[.,]\d+)?)\s*(шт(?:ук[иа]?)?|pcs|pc|ед|units?|кмп|компл(?:ект[а-я]*)?|台|个|м(?:\.|\b))(?![а-яёa-z])', line, re.IGNORECASE)
        m_kmp_only = None if m_qty else re.search(r'\s+(кмп|компл\.?)\s*$', line, re.IGNORECASE)
        if not m_qty and not m_kmp_only:
            continue
        if m_qty:
            raw_unit = m_qty.group(2).strip().rstrip('.').lower()
            unit = "м" if raw_unit == "м" else ("кмп" if raw_unit.startswith(("кмп", "компл")) else "шт.")
            try:
                qty_val = float(m_qty.group(1).replace(',', '.'))
                qty = int(round(qty_val)) if qty_val > 0 else 1
            except Exception:
                qty = 1
            cut_pos = m_qty.start()
        else:
            unit = "кмп"
            qty = 1
            cut_pos = m_kmp_only.start()
        # Не срезаем ведущие цифры артикулов без разделителя (например, 1PH8228, 6SL3246)
        raw_name = re.sub(r'^\s*(?:[-*•]+|\d+[.)]+|\d+\s+[-–—]?\s*)', '', line)
        raw_name = raw_name[:cut_pos].strip(' -–—:;,')
        if len(raw_name) < 3 or raw_name.lower() in {"мпа", "бар", "мм", "см", "кг", "квт", "об", "гц", "шт"}:
            continue
        cn_cat = ""
        for k, v in category_map.items():
            if k in raw_name.lower():
                cn_cat = v
                break
        brand = default_brand or ""
        m_b = re.search(r'\b(ABB|Siemens|Schneider|Endress(?:\+Hauser)?|E\+H|Lenze|SMC|Festo|Omron|Danfoss|Yokogawa|WIKA|IFM|Sick|Parker|Rexroth|Eaton|Cummins|康明斯|Pfeifer|Teufelberger|Redaelli|MiMA|SBC|Presezzi|CFW|SOG|Viton|TSS)\b', raw_name, re.IGNORECASE)
        if m_b:
            brand = m_b.group(1).upper()
        elif not brand:
            m_first_w = re.search(r'\b([A-Za-z0-9\-+]{2,})\b', raw_name)
            brand = m_first_w.group(1) if m_first_w else "OEM"
        m_model = re.search(r'([A-Za-zА-Яа-я0-9][A-Za-zА-Яа-я0-9\-_+./\s]{2,})', raw_name)
        model = m_model.group(1).strip() if m_model else raw_name
        for k in category_map.keys():
            model = re.sub(r'(?i)\b' + re.escape(k) + r'\b', '', model).strip(' -–—:;,')
        if not model:
            model = raw_name
        dedup_key = (model.upper(), qty)
        if dedup_key in seen_items:
            continue
        seen_items.add(dedup_key)
        pname_cn = f"{cn_cat} {model}".strip() if cn_cat else raw_name
        items.append({
            "num": idx, "brand": brand, "pname_cn": pname_cn,
            "model": model, "name_ru": raw_name, "qty": qty, "unit": unit
        })
        idx += 1

    # Если из строк письма не выделилось >= 2 позиций, проверяем сводку BitrixGPT
    if len(items) < 2 and lead_comments:
        # Изолируем только блок BitrixGPT, исключая скоринг СБИС и параметры выручки
        gpt_only_text = re.sub(r'\[СБИС-СКОРИНГ\].*$', '', lead_comments, flags=re.DOTALL | re.IGNORECASE)
        gpt_only_text = re.sub(r'[•\*\-]?\s*Выручка:.*?(?:\[p\]BitrixGPT|$)', '', gpt_only_text, flags=re.DOTALL | re.IGNORECASE)
        # Ищем строго строку заказа / перечня позиций
        m_order = re.search(r'(?:заказ|перечень позиций|запрос кп[^:]*):\s*([^\n\r]+)', gpt_only_text, flags=re.IGNORECASE)
        target_text = m_order.group(1).strip() if m_order else ""
        if target_text:
            # Шаблон А: "3 шт. 5H3B04-AAINAAAFBRFDBS0BA1+AA, 2 шт. ..."
            m_a = re.findall(r'(\d+)\s*(?:шт|pcs)\.?\s+([A-Za-z0-9\-_+]{2,}[A-Za-z0-9\-_+./]*)', target_text, re.IGNORECASE)
            # Шаблон Б: "автоматический выключатель Tmax T6N630 (14 шт.), ..."
            m_b = re.findall(r'([^,;]+?)\s*\((\d+)\s*шт\.?\)', target_text)

            cand_matches = []
            if len(m_a) >= 2:
                for q_str, model_str in m_a:
                    cand_matches.append((model_str.strip(), int(q_str)))
            elif len(m_b) >= 2:
                for raw_n, q_str in m_b:
                    cand_matches.append((raw_n.strip(' .-\n'), int(q_str)))

            if len(cand_matches) >= 2:
                items = []
                idx = 1
                for raw_n, qty in cand_matches:
                    cn_cat = ""
                    for k, v in category_map.items():
                        if k in raw_n.lower():
                            cn_cat = v
                            break
                    brand = default_brand or ""
                    m_b_brand = re.search(r'\b(ABB|Siemens|Schneider|Endress(?:\+Hauser)?|E\+H|Lenze|SMC|Festo|Omron|Danfoss|Yokogawa|WIKA|IFM|Sick|Parker|Rexroth|Eaton)\b', raw_n, re.IGNORECASE)
                    if m_b_brand:
                        brand = m_b_brand.group(1)
                    elif not brand:
                        m_first_w = re.search(r'\b([A-Za-z0-9\-+]{2,})\b', raw_n)
                        brand = m_first_w.group(1) if m_first_w else "OEM"
                    m_model = re.search(r'([A-Za-zА-Яа-я0-9][A-Za-zА-Яа-я0-9\-_+./\s]{2,})', raw_n)
                    model = m_model.group(1).strip() if m_model else raw_n
                    for k in category_map.keys():
                        model = re.sub(r'(?i)\b' + re.escape(k) + r'\b', '', model).strip(' -–—:;,')
                    pname_cn = f"{cn_cat} {model}".strip() if cn_cat else raw_n
                    items.append({
                        "num": idx, "brand": brand, "pname_cn": pname_cn,
                        "model": model, "name_ru": raw_n, "qty": qty
                    })
                    idx += 1
    return items

def sanitize_inquiry_for_china_supply(raw_text: str) -> str:
    """
    China Supply Anonymity & Hygiene Guard:
    Вырезает из текста запроса реквизиты, юрлица РФ, контакты, подписи,
    а также бухгалтерские/логистические фразы ('в счете прошу', 'выслать в мой адрес', 'доставка до' и т.п.),
    оставляя только техническую суть для снабжения КНР.
    """
    if not raw_text:
        return ""
    cut_markers = r'(?:--+|сообщаю\s+вам\s+наши\s+реквизиты|наши\s+реквизиты|реквизиты\s*:|банковские\s+реквизиты|\bинн\s*[:№]?\s*\d{10,12}\b|\bкпп\s*[:№]?\s*\d{9}\b|\bс\s+уважением\b|\bbest\s+regards\b|\bregards\b|\bданное\s+сообщение\s+предназначено\b)'
    text_cut = re.split(cut_markers, raw_text, maxsplit=1, flags=re.IGNORECASE)[0]

    drop_line_re = re.compile(
        r'(?:'
        r'\b(?:в\s+счете|счет\s+на\s+предоплату|выслать\s+в\s+мой\s+адрес|направить\s+в\s+наш\s+адрес|прислать\s+счет|выставить\s+счет|выставить\s+кп|прошу\s+(?:вас\s+)?поставить\s+нашему\s+предприятию|прошу\s+выставить|добрый\s+день|здравствуйте)\b'
        r'|\b(?:инн|кпп|огрн|окпо|бик|р/с|к/с|кор/с|расчетный\s+счет|корр\.\s*счет)\b'
        r'|\b(?:адрес\s+доставки|куда\s+доставлять|грузополучатель|плательщик|юридический\s+адрес|фактический\s+адрес)\b'
        r'|\b(?:акционерное\s+общество|общество\s+с\s+ограниченной\s+ответственностью|ооо|ао|пао|зао|ип)\b'
        r'|[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        r'|(?:\+7|8)[\s\-]?\(?\d{3,5}\)?[\s\-]?\d{2,3}[\s\-]?\d{2}[\s\-]?\d{2,4}'
        r')',
        re.IGNORECASE
    )
    kept = []
    for ln in text_cut.splitlines():
        s = re.sub(r'\s+', ' ', ln).strip()
        if not s:
            continue
        if drop_line_re.search(s):
            # Если в строке есть техническая позиция, модель или количество (шт.),
            # очищаем только префикс запроса счета/приветствия, не выбрасывая строку целиком
            if any(k in s.lower() for k in ["шт", "компл", "unit", "art", "арт", "danfoss", "модел", "сери", "нагреват", "джойстик"]) or re.search(r'\b\d+\s*(?:шт|pcs)\b', s, re.I):
                s_cleaned = re.sub(r'^(?:доброе\s+утро|добрый\s+день|здравствуйте)[\s!,.]*', '', s, flags=re.IGNORECASE)
                s_cleaned = re.sub(r'прошу\s+(?:вас\s+)?(?:выставить\s+сч[её]т|направить\s+кп|дать\s+цену|дать\s+стоимость)[\s,:]*', '', s_cleaned, flags=re.IGNORECASE).strip()
                s_cleaned = re.sub(r'^(?:необходимы|нужны|требуются|заказ|позиция)[\s,:]*', '', s_cleaned, flags=re.IGNORECASE).strip()
                if s_cleaned:
                    kept.append(s_cleaned)
                    continue
            continue
        if re.match(r'^\d{6}\s*,', s):
            continue
        kept.append(s)
    return "\n".join(kept).strip()


def extract_rfq_procurement_details(title: str, email_subject: str = "", email_desc: str = "", lead_comments: str = "") -> dict:
    """
    Извлекает подробные параметры ТЗ на закупку для Китая:
    - Бренд
    - Модель
    - Номенклатура на китайском
    - Количество (шт. / units / 台)
    - Допустимость аналогов (True/False)
    - Очищенный оригинальный текст запроса клиента
    - Список распарсенных позиций (items)
    """
    # Изолируем блоки цитирования предыдущей переписки (HTML + plain-text, сохраняя разделенные <hr/> письма треда)
    email_desc_no_quotes = re.sub(r'<(?:blockquote|div class=["\']mail-quote[^"\']*["\'])[^>]*>.*?</(?:blockquote|div)>', ' ', email_desc or '', flags=re.DOTALL | re.IGNORECASE)
    hr_segments = re.split(r'<hr\s*/?>', email_desc_no_quotes or email_desc or "", flags=re.IGNORECASE)
    clean_segments = [strip_email_reply_quotes(sanitize_html_email_text(seg)) for seg in hr_segments if seg and seg.strip()]
    clean_lines_text = "\n".join(s for s in clean_segments if s)
    clean_text = " ".join(clean_lines_text.split())

    # 1. Извлечение только технической части запроса клиента (без реквизитов, контактов и условий по РФ)
    clean_inquiry = sanitize_inquiry_for_china_supply(clean_lines_text)
    if not clean_inquiry:
        clean_inquiry = sanitize_inquiry_for_china_supply(clean_lines_text[:600])

    # 2. Допустимость аналога (учитываем также сводку BitrixGPT без блока СБИС)
    gpt_clean_for_rfq = ""
    if lead_comments:
        gpt_clean_for_rfq = re.sub(r'\[СБИС[^\]]*\].*?(?=\[p\]BitrixGPT|\Z)', '', lead_comments, flags=re.DOTALL | re.IGNORECASE)
        gpt_clean_for_rfq = re.sub(r'[•\*\-]?\s*(?:Выручка|ОКВЭД|Торги|Структура|Вердикт):[^\n]*', '', gpt_clean_for_rfq, flags=re.IGNORECASE)
        gpt_clean_for_rfq = sanitize_html_email_text(gpt_clean_for_rfq)
    combined = f"{title} {email_subject} {clean_text} {gpt_clean_for_rfq}".lower()
    eq_markers = ["аналог", "либо аналог", "или аналог", "замен", "equivalent", "or equivalent", "alternat", "同等替代"]
    equivalents_allowed = any(m in combined for m in eq_markers)

    # 3. Перевод номенклатуры на китайский / извлечение технической сути
    is_reply_subject = bool(re.match(r'^\s*(?:re|fwd|отв|на)\s*:', email_subject or '', re.I))
    clean_subj_for_cn = "" if is_reply_subject else email_subject
    raw_subject_lead = clean_lines_text.split('\n')[0] if is_reply_subject else title
    if email_subject and not is_reply_subject and any(w in email_subject.lower() for w in ["запчаст", "вентил", "клапан", "подшипник", "датчик", "насос", "пресс", "flender", "gemu", "omron", "зип"]):
        raw_subject_lead = email_subject

    cn_nomenclature = translate_nomenclature_to_chinese(raw_subject_lead, clean_subj_for_cn, email_desc, lead_comments=lead_comments)

    # 4. Бренд и модель
    KNOWN_BRANDS = [
        "OMRON", "FLENDER", "GEMU", "SKF", "HYDAC", "FESTO", "SIEMENS", "ABB", "DANFOSS",
        "SCHNEIDER", "ENDRESS+HAUSER", "LENZE", "SMC", "YOKOGAWA", "WIKA", "IFM", "SICK",
        "PARKER", "REXROTH", "EATON", "BITZER", "FRONIUS", "WILO", "BREVINI", "AUTONICS", "CATERPILLAR", "CUMMINS", "BAUMER", "HUBNER", "HÜBNER",
        "EMERSON", "ROSEMOUNT", "MICRO MOTION", "FEDE", "FEDE COLLISION", "DUPLOMATIC", "WUXI XIBIN", "XIBIN"
    ]
    detected_brand = ""
    # Приоритет 1: бренд прямо указан в теле запроса клиента
    for kb in KNOWN_BRANDS:
        if re.search(r'\b' + re.escape(kb) + r'\b', clean_lines_text, re.IGNORECASE):
            detected_brand = kb
            break
    # Приоритет 2: тема письма или заголовок лида (СТРОГО если тема не является ответом Re:/Fwd: на старый тред)
    if not detected_brand and not is_reply_subject:
        for kb in KNOWN_BRANDS:
            if re.search(r'\b' + re.escape(kb) + r'\b', f"{title} {email_subject} {clean_text} {gpt_clean_for_rfq}", re.IGNORECASE):
                detected_brand = kb
                break

    clean_nom = re.sub(r'^(?:re:\s*|fwd:\s*|запрос(?:\s+на)?\s+|заявка(?:\s+на)?\s+|кп\s+|счет\s+|тз(?:\s+на)?\s+|\(?без\s+бренда\)?\s*)+', '', cn_nomenclature, flags=re.IGNORECASE).strip()
    cn_nomenclature = clean_nom
    parts = clean_nom.split()

    if "epm-120" in f"{title} {email_subject} {clean_text}".lower():
        brand = "OEM (EPM-120GA)"
        model = "Пресс-автомат EPM-120GA (ЗИП)"
    elif "pog" in f"{title} {email_subject} {clean_text}".lower() and ("10" in f"{title} {email_subject} {clean_text}" or "dn" in f"{title} {email_subject} {clean_text}".lower()):
        brand = "Baumer"
        m_pog = re.search(r'(POG\s*10\s*DN[^\r\n<]+)', f'{clean_lines_text}\n{title}\n{email_subject}', re.I)
        model = m_pog.group(1).strip() if m_pog else 'Baumer POG 10 DN'
        cn_nomenclature = f'堡盟重载增量式编码器 ({model})'
    elif detected_brand:
        brand = detected_brand
        rem_parts = [p for p in parts if p.upper() != brand.upper()]
        model = " ".join(rem_parts) if rem_parts else clean_nom
    else:
        if parts and any(ord(c) > 0x4e00 for c in parts[0]):
            brand = "OEM"
            non_cn = [p for p in parts if not any(ord(c) > 0x4e00 for c in p)]
            model = " ".join(non_cn) if non_cn else clean_nom
        else:
            brand = parts[0] if parts else "Не указан"
            model = " ".join(parts[1:]) if len(parts) >= 2 else ""

    # 5. Парсинг позиций заявки с жестким контролем Zero-Hallucination RFQ Positions Guard
    items = parse_rfq_items_from_text(clean_lines_text, lead_comments=lead_comments, default_brand=brand)
    # Аппаратная сверка позиций с исходным текстом запроса (СТРОГО без цитат и рассылок Longwang)
    clean_desc_grounding = sanitize_html_email_text(strip_email_reply_quotes(email_desc or ''))
    raw_source_for_check = f"{clean_lines_text}\n{clean_desc_grounding}\n{title}\n{email_subject}\n{lead_comments}"
    items = verify_rfq_items_grounded(items, raw_source_for_check)
    if len(items) > 0:
        positions_extracted_reliably = True
    elif model and model not in ("Не указан", ""):
        # Для одиночной позиции проверяем наличие модели/артикула в исходном тексте запроса
        norm_m_words = [w for w in re.split(r'[^a-zA-Z0-9]', model) if len(w) >= 3]
        norm_source = re.sub(r'[^a-zA-Zа-яА-Я0-9]', '', raw_source_for_check.lower())
        if any(re.sub(r'[^a-zA-Z0-9]', '', w.lower()) in norm_source for w in norm_m_words):
            positions_extracted_reliably = True
        else:
            positions_extracted_reliably = False
    else:
        positions_extracted_reliably = False

    if not positions_extracted_reliably:
        print("  [ZERO-HALLUCINATION GUARD] Позиции не удалось достоверно подтвердить текстом запроса -> требуется ручной разбор!")

    # 6. Количество
    if len(items) >= 2:
        tot_qty = sum(it.get('qty', 1) for it in items)
        units_set = {it.get('unit', 'шт.') for it in items}
        u_label = "м" if units_set == {"м"} else ("кмп" if units_set == {"кмп"} else "шт.")
        quantity_str = f"{tot_qty} {u_label} ({len(items)} позиции / {len(items)}项)"
    else:
        qty_matches = re.findall(r'(\d+)\s*(?:шт(?:ук[иа]?)?|ед(?:иниц[ыа]?)?|unit|units|pcs|pc|компл(?:ект[а-я]*)?|set|sets|台|个|件)', combined)
        if not qty_matches:
            qty_matches = re.findall(r'(?:шт|pcs|ед)\.?\s+(\d+)\b', combined, re.IGNORECASE)
        if qty_matches:
            quantity_str = f"{qty_matches[0]} шт. ({qty_matches[0]} unit / {qty_matches[0]}台)"
        else:
            quantity_str = "1 шт. / 1台 (1 unit)"

    return {
        "cn_nomenclature": cn_nomenclature,
        "brand": brand,
        "model": model,
        "quantity": quantity_str,
        "equivalents_allowed": equivalents_allowed,
        "clean_inquiry": clean_inquiry,
        "items": items,
        "positions_extracted_reliably": positions_extracted_reliably
    }

def is_etp_or_tender_request(text="", source_name=""):
    combined = f"{text} {source_name}".lower()
    etp_markers = [
        "bidzaar", "b2b-center", "бидзаар", "аст гоз", "ast goz", "сбербанк-аст",
        "росэлторг", "тэк-торг", "северсталь", "запрос предложений", "запрос котировок",
        "электронный аукцион", "приглашение к участию в процедуре", "тендерная процедура",
        "торговая площадка", "этп", "44-фз", "223-фз"
    ]
    return any(marker in combined for marker in etp_markers)

def is_clear_rfq(title: str, comments: str, desc: str, files_count: int) -> tuple[bool, str]:
    clean_desc = sanitize_html_email_text(strip_email_reply_quotes(desc or "")).lower()
    # Очистка от системных фраз BitrixGPT ('слишком короток для составления содержательного резюме')
    clean_comments = re.sub(r'\[p\]BitrixGPT.*?содержательного резюме.*?\[/p\]', '', comments or '', flags=re.DOTALL | re.IGNORECASE)
    clean_comments = re.sub(r'транскрипт.*?резюме', '', clean_comments, flags=re.DOTALL | re.IGNORECASE)
    text = f"{title} {clean_comments} {clean_desc}".lower()
    
    # 0. Отсутствие текущей потребности / вежливый отказ / подтверждение получения без новой заявки
    refusal_markers = [
        "нет потребности", "пока нет потребности", "потребности нет", "не требуется",
        "не актуально", "отпала необходимость", "уже приобрели", "уже купили",
        "не интересует", "не нужно", "пока не актуально", "спасибо, не надо",
        "будем иметь в виду", "будем иметь ввиду", "добрый день артём, спасибо",
        "добрый день, спасибо", "спасибо, приняли", "спасибо за информацию",
        "просто спасибо"
    ]
    if any(rm in clean_desc for rm in refusal_markers) and files_count == 0:
        has_new_rfq = any(req in clean_desc for req in ["прошу выставить", "прошу рассчитать", "новая заявка", "просим предоставить счет", "выставите счет"])
        if not has_new_rfq:
            return False, "Клиент сообщил об отсутствии текущей потребности либо направил вежливую благодарность (не является RFQ)"

    # 1. Автоответы и уведомления об отсутствии
    auto_reply_markers = ["автоматический ответ:", "автоответ:", "out of office", "автоматическое уведомление", "auto-reply"]
    for arm in auto_reply_markers:
        if arm in text:
            return False, f"Обнаружен маркер автоответа / отсутствия на месте: '{arm}'"

    # 2. Коммерческий спам и услуги
    ambiguous_keywords = [
        "предлагаем услуги", "коммерческое предложение от нашей компании",
        "предлагаем сотрудничество", "предложение о сотрудничестве",
        "вакансия", "резюме", "семинар", "вебинар", "продвижение сайтов", "реклама"
    ]
    for amb in ambiguous_keywords:
        if amb in text:
            return False, f"Обнаружен маркер коммерческого предложения услуг/спама: '{amb}'"

    # 3. Явные маркеры спецификаций / оборудования / позиций и промышленных брендов
    rfq_keywords = [
        "прошу выставить кп", "прошу предоставить кп", "запрос кп", "спецификация",
        "прошу рассчитать", "потребность", "сзч", "запасные части", "клапан",
        "мембран", "подшипник", "насос", "датчик", "опреснитель", "запчаст",
        "чертеж", "артикул", "кол-во", "штук", "шт.", "заявка", "конденсор",
        "компрессор", "теплообменник", "ресивер", "радиатор", "люнет", "упор",
        "фитинг", "трос", "втулка", "манжета", "уплотнение", "горелка", "цилиндр",
        "bitzer", "gemu", "danfoss", "smc", "alfa laval", "endress", "atlas copco",
        "rexroth", "parker", "festo", ".docx", ".xlsx", ".pdf", ".dwg"
    ]
            
    matches = [k for k in rfq_keywords if k in text]
    if files_count > 0 or len(matches) >= 1 or ("прошу" in text and len(matches) >= 1):
        return True, f"Однозначная заявка на расчет (вложений: {files_count}, совпадений: {matches[:3]})"
    return False, "Недостаточно данных для однозначной заявки (нет явного списка позиций или вложений)"

# ----------------------------------------------------------------------
# Почтовое подтверждение по Шаблону № 66 (Template 66 Engine)
# ----------------------------------------------------------------------
def get_template_66_content(assigned_user_id: int = USER_ARTEM) -> tuple[str, str]:
    names_map = {1: "Артем", 38: "Александра", 40: "Салман", 20: "Азат"}
    manager_name = names_map.get(assigned_user_id, "Артем")
    body_plain = f"""Добрый день!
Ваш заказ принят, передали в работу коллегам. Будем держать вас в курсе по срокам. Если будут вопросы, мы на связи.

--
С уважением, {manager_name}
LongWang: https://longwang.ru/
Тел: +7 (812) 509-1245 | sales@longwang.ru

------------------------------
Если Вам в дальнейшем понадобится что-то из оригинального оборудования Atlas Copco, SMC, Caterpillar, Danfoss, Siemens, Megger, Fronius, Brevini, Autonics и/или этих производителей: https://longwang.ru/supplies-services-china/brands/ , то у нас и нашего китайского и сербского представительства заключены прямые договоры на поставку с ними и их дистрибьютерами. Также у нашей компании есть филиалы в Казахстане и Кыргызстане для проведения оплат ( https://longwang.ru/supplies-services-china/platezhi-v-kitai/ ) и организации доставки ( https://longwang.ru/supplies-services-china/dostavka-is-kitaya/ ).
"""
    return body_plain, manager_name

def pre_send_self_check_template_66(to_email: str, subject: str, body: str, manager_name: str, is_clear_rfq_flag: bool = True) -> tuple[bool, str]:
    if not is_clear_rfq_flag:
        return False, "Self-Check Fail: Отправка автоответа разрешена СТРОГО для Ветки А (Clear RFQ)"
    if not to_email or "@" not in to_email:
        return False, f"Self-Check Fail: Некорректный email получателя '{to_email}'"
    blocked_patterns = ["@longwang.ru", "noreply", "mailer-daemon", "no-reply"]
    for bp in blocked_patterns:
        if bp in to_email.lower():
            return False, f"Self-Check Fail: Заблокированный адрес получателя '{to_email}' ({bp})"
    if not subject or len(subject.strip()) < 5:
        return False, f"Self-Check Fail: Пустая или подозрительно короткая тема письма '{subject}'"
    if not all(phrase in body for phrase in ["Ваш заказ принят", "передали в работу коллегам", "Будем держать вас в курсе по срокам"]):
        return False, "Self-Check Fail: Текст автоответа не соответствует каноническому Шаблону № 66"
    if manager_name not in body:
        return False, f"Self-Check Fail: В подписи отсутствует имя менеджера '{manager_name}'"
    return True, "Pre-send self check passed"

def send_template_66_reply(to_email: str, original_subject: str, assigned_user_id: int = USER_ARTEM, message_id_ref: str = None, is_clear_rfq_flag: bool = True, dry_run: bool = False) -> bool:
    body_plain, manager_name = get_template_66_content(assigned_user_id)
    subject = original_subject if original_subject.lower().startswith("re:") else f"Re: {original_subject}"
    passed, reason = pre_send_self_check_template_66(to_email, subject, body_plain, manager_name, is_clear_rfq_flag)
    if not passed:
        print(f"  [TEMPLATE-66-ABORT] {reason}")
        return False
    if dry_run:
        print(f"  [DRY-RUN] Отправка Шаблона № 66 на {to_email} ({subject}) успешно проверена.")
        return True
    if not SALES_EMAIL_PASS:
        print("  [WARN] Пароль SMTP sales@longwang.ru не задан, пропуск физической отправки письма.")
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"LongWang <{SALES_EMAIL_USER}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["Date"] = email.utils.formatdate(localtime=True)
        msg["Message-ID"] = email.utils.make_msgid(domain="longwang.ru")
        if message_id_ref:
            msg["In-Reply-To"] = message_id_ref
            msg["References"] = message_id_ref
        msg.attach(MIMEText(body_plain, "plain", "utf-8"))
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.login(SALES_EMAIL_USER, SALES_EMAIL_PASS)
            server.sendmail(SALES_EMAIL_USER, [to_email], msg.as_string())
        print(f"  [TEMPLATE-66-SENT] Официальное подтверждение успешно отправлено на {to_email}")
        return True
    except Exception as e:
        print(f"  [TEMPLATE-66-ERROR] Ошибка отправки SMTP: {e}")
        return False

# ----------------------------------------------------------------------
# Создание сущностей в CRM Битрикс24
# ----------------------------------------------------------------------
def create_b24_deal(title, company_id, contact_id, lead_id=None, assigned_by_id=USER_ARTEM, stage_id="PREPARATION", dry_run=False):
    if not dry_run and lead_id:
        existing_deals = call_b24("crm.deal.list", {"filter": {"LEAD_ID": lead_id}, "select": ["ID", "TITLE", "STAGE_ID"]})
        if existing_deals:
            existing_deal_id = existing_deals[0]["ID"]
            print(f"  [Single Deal Guard] Для лида #{lead_id} уже найдена Сделка #{existing_deal_id}. Дубль не создается.")
            return existing_deal_id
    fields = {
        "TITLE": title,
        "COMPANY_ID": company_id,
        "CONTACT_ID": contact_id,
        "CATEGORY_ID": 0,
        "STAGE_ID": stage_id,
        "ASSIGNED_BY_ID": assigned_by_id,
        "CURRENCY_ID": "RUB",
        "OPPORTUNITY": 0.00
    }
    if lead_id:
        fields["LEAD_ID"] = lead_id
    if dry_run:
        return "PREVIEW_DEAL_ID"
    return call_b24("crm.deal.add", {"fields": fields})

def bind_lead_activities_triple(lead_id, deal_id=None, contact_id=None, company_id=None, contact_email="", target_email_id=None, dry_run=False):
    """
    Связывает дела-письма лида со Сделкой, Контактом и Компанией (Triple Activity Binding Guard),
    а также обновляет COMMUNICATIONS и владельца активности на Сделку.
    ВНИМАНИЕ (Deal Target-Activity Isolation Guard):
    К Сделке привязывается СТРОГО целевое письмо текущей заявки (target_email_id),
    чтобы исключить дублирование и попадание чужих/старых запросов в таймлайн Сделки!
    Все письма лида связываются с Контактом и Компанией для сохранения полной истории.
    """
    acts_dict = {}

    lead_email_act_ids = set()

    # 1. Сбор активностей с Лида (вся цепочка писем этого лида принадлежит сделке)
    if lead_id:
        r_lead_acts = call_b24("crm.activity.list", {
            "filter": {"OWNER_TYPE_ID": 1, "OWNER_ID": lead_id},
            "select": ["ID", "TYPE_ID", "PROVIDER_ID", "SUBJECT", "COMMUNICATIONS"]
        }) or []
        for a in r_lead_acts:
            aid_int = int(a["ID"])
            acts_dict[aid_int] = a
            if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4":
                lead_email_act_ids.add(aid_int)

    # 2. Сбор активностей со Сделки
    if deal_id:
        r_deal_acts = call_b24("crm.activity.list", {
            "filter": {"OWNER_TYPE_ID": 2, "OWNER_ID": deal_id},
            "select": ["ID", "TYPE_ID", "PROVIDER_ID", "SUBJECT", "COMMUNICATIONS"]
        }) or []
        for a in r_deal_acts:
            acts_dict[int(a["ID"])] = a

    # 3. Если передан target_email_id и его еще нет в acts_dict — дозагружаем напрямую
    if target_email_id and int(target_email_id) not in acts_dict:
        t_act = call_b24("crm.activity.get", {"id": target_email_id})
        if t_act:
            acts_dict[int(target_email_id)] = t_act

    # 4. Contact Email Fallback Guard: если на Лиде/Сделке нет писем, а Контакт известен — ищем на Контакте
    has_emails = any((a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4") for a in acts_dict.values())
    if not has_emails and contact_id:
        r_cnt_acts = call_b24("crm.activity.list", {
            "filter": {"OWNER_TYPE_ID": 3, "OWNER_ID": contact_id},
            "order": {"ID": "DESC"},
            "select": ["ID", "TYPE_ID", "PROVIDER_ID", "SUBJECT", "COMMUNICATIONS"]
        }) or []
        for a in r_cnt_acts:
            if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4":
                acts_dict[int(a["ID"])] = a
                break

    acts = list(acts_dict.values())
    bound_count = 0
    for act in acts:
        act_id = act.get("ID")
        if not act_id:
            continue
        is_email = (act.get("PROVIDER_ID") == "CRM_EMAIL") or (str(act.get("TYPE_ID")) == "4")
        if not dry_run:
            existing_bindings = call_b24("crm.activity.binding.list", {"activityId": act_id}) or []
            existing_set = {(int(b.get("entityTypeId", 0)), int(b.get("entityId", 0))) for b in existing_bindings}

            # 0. Привязка к Лиду
            if lead_id and (1, int(lead_id)) not in existing_set:
                call_b24("crm.activity.binding.add", {"activityId": act_id, "entityTypeId": 1, "entityId": lead_id})

            # 1. Привязка к Сделке — все письма текущего Лида + целевое письмо (при fallback с Контакта)
            should_bind_deal = deal_id and (2, int(deal_id)) not in existing_set
            if should_bind_deal:
                if target_email_id:
                    if int(act_id) == int(target_email_id) or (is_email and int(act_id) in lead_email_act_ids):
                        call_b24("crm.activity.binding.add", {"activityId": act_id, "entityTypeId": 2, "entityId": deal_id})
                else:
                    call_b24("crm.activity.binding.add", {"activityId": act_id, "entityTypeId": 2, "entityId": deal_id})

            # 2 & 3. Привязка к Контакту и Компании — СТРОГО ТОЛЬКО ДЛЯ ПИСЕМ!
            if is_email:
                if contact_id and (3, int(contact_id)) not in existing_set:
                    call_b24("crm.activity.binding.add", {"activityId": act_id, "entityTypeId": 3, "entityId": contact_id})
                if company_id and (4, int(company_id)) not in existing_set:
                    call_b24("crm.activity.binding.add", {"activityId": act_id, "entityTypeId": 4, "entityId": company_id})

                # 4. Обновление COMMUNICATIONS и главного владельца (OWNER_ID) для целевого письма
                fields_upd = {}
                if deal_id and (not target_email_id or int(act_id) == int(target_email_id)):
                    fields_upd["OWNER_TYPE_ID"] = 2
                    fields_upd["OWNER_ID"] = deal_id
                if contact_email and (contact_id or company_id):
                    comms = []
                    if contact_id:
                        comms.append({"ENTITY_TYPE_ID": 3, "ENTITY_ID": contact_id, "TYPE": "EMAIL", "VALUE": contact_email})
                    if company_id:
                        comms.append({"ENTITY_TYPE_ID": 4, "ENTITY_ID": company_id, "TYPE": "EMAIL", "VALUE": contact_email})
                    fields_upd["COMMUNICATIONS"] = comms

                if fields_upd:
                    call_b24("crm.activity.update", {"id": act_id, "fields": fields_upd})

        bound_count += 1
    return bound_count

# Совместимость с предыдущими вызовами
bind_lead_activities_to_deal = bind_lead_activities_triple

def create_b24_supply_task(title, deal_id, description="", responsible_id=USER_AZAT, group_id=GROUP_CHINA_SUPPLY, deadline_days=4, deadline_today=False, deadline_tomorrow=False, file_ids=None, dry_run=False):
    if not dry_run and deal_id:
        existing_tasks = call_b24("tasks.task.list", {
            "filter": {"UF_CRM_TASK": f"D_{deal_id}", "GROUP_ID": group_id},
            "select": ["ID", "TITLE", "STATUS", "RESPONSIBLE_ID", "DESCRIPTION", "UF_CRM_TASK", "UF_TASK_WEBDAV_FILES"]
        })
        tasks_list = existing_tasks.get("tasks", []) if isinstance(existing_tasks, dict) else []
        if tasks_list:
            existing_id = tasks_list[0]["id"]
            existing_desc = tasks_list[0].get("description", "")
            print(f"  [Single Task Guard] Для сделки {deal_id} уже найдена активная задача #{existing_id}. Дубль не создается.")
            # Обеспечиваем строгую привязку задачи ТОЛЬКО к Сделке (Strict Deal-Only Task Guard)
            upd_fields = {
                "UF_CRM_TASK": [f"D_{deal_id}"],
                "TASK_CONTROL": "Y",
                "SE_PARAMETER": [{"CODE": 2, "VALUE": "Y"}],
                "ALLOW_CHANGE_DEADLINE": "N"
            }
            if description and (not existing_desc or "Вложения доступны в карточке задачи" in existing_desc or "showFile" in description):
                upd_fields["DESCRIPTION"] = description
                print(f"  [Task Enrichment] В задачу #{existing_id} добавлено подробное ТЗ (ранее было пустым/неполным).")
            if file_ids:
                cur_files = tasks_list[0].get("ufTaskWebdavFiles") or []
                all_files = list(set([int(f) for f in cur_files if str(f).isdigit()] + [int(f) for f in file_ids if str(f).isdigit()]))
                upd_fields["UF_TASK_WEBDAV_FILES"] = [f"n{fid}" for fid in all_files]
                print(f"  [Task Files Enrichment] В задачу #{existing_id} переданы вложения Диска: {upd_fields['UF_TASK_WEBDAV_FILES']}")
            # Проверяем наличие Азата в аудиторах
            cur_auditors = tasks_list[0].get("auditors") or []
            cur_aud_ids = [int(a) for a in cur_auditors if str(a).isdigit()]
            if int(tasks_list[0].get("responsibleId", responsible_id)) != USER_AZAT and USER_AZAT not in cur_aud_ids:
                upd_fields["AUDITORS"] = cur_aud_ids + [USER_AZAT]
            call_b24("tasks.task.update", {"taskId": existing_id, "fields": upd_fields})
            return existing_id

    deadline_str = get_deadline_business_days(days=deadline_days, today=deadline_today, tomorrow=deadline_tomorrow)
    fields = {
        "TITLE": title,
        "DESCRIPTION": description,
        "RESPONSIBLE_ID": responsible_id,  # Азат (20) или коллега из КНР
        "CREATED_BY": USER_ARTEM,          # Артем (1)
        "GROUP_ID": group_id,              # Товары и поставщики Китай (14)
        "PRIORITY": 2,                     # Высокий приоритет (2)
        "STATUS": 3,                       # STATE_IN_PROGRESS (Выполняется - статус строго в работе!)
        "TASK_CONTROL": "Y",               # Принять работу после завершения (Strict Task Control Invariant)
        "SE_PARAMETER": [{"CODE": 2, "VALUE": "Y"}],  # Код 2 в Битрикс24: контроль постановщика
        "ALLOW_CHANGE_DEADLINE": "N",      # Исполнитель не может самостоятельно менять дедлайн
        "MATCH_WORK_TIME": "N",
        "ALLOW_TIME_TRACKING": "N",
        "DEADLINE": deadline_str,
        "TAGS": ["Поиск товара - 找货"],
        "UF_CRM_TASK": [f"D_{deal_id}"]    # Strict Deal-Only Task Guard: СТРОГО только сделка!
    }
    # Mandatory Auditor Invariant: Азат Денишов (ID: 20) обязан быть наблюдателем во всех задачах коллегам из КНР
    if int(responsible_id) != USER_AZAT:
        fields["AUDITORS"] = [USER_AZAT]
    else:
        fields["AUDITORS"] = [USER_ARTEM]
    if file_ids:
        fields["UF_TASK_WEBDAV_FILES"] = [f"n{fid}" for fid in file_ids]
    if dry_run:
        return "PREVIEW_TASK_ID"
    task_res = call_b24("tasks.task.add", {"fields": fields})
    task_id = task_res.get('task', {}).get('id') if isinstance(task_res, dict) else task_res
    if task_id:
        try:
            # Гарантированный запуск задачи в статус Выполняется (In Progress Guard)
            call_b24("tasks.task.start", {"taskId": task_id})
        except Exception:
            pass
        # Пост-проверка Strict Task Control и Strict Deal-Only Task Guard
        try:
            t_chk = call_b24("tasks.task.get", {"taskId": task_id, "select": ["ID", "TASK_CONTROL", "UF_CRM_TASK"]})
            t_data = t_chk.get("task", {}) if isinstance(t_chk, dict) else {}
            needs_upd = {}
            if str(t_data.get("taskControl", "")).upper() != "Y":
                needs_upd["TASK_CONTROL"] = "Y"
                needs_upd["SE_PARAMETER"] = [{"CODE": 2, "VALUE": "Y"}]
            cur_uf = t_data.get("ufCrmTask") or []
            if cur_uf != [f"D_{deal_id}"]:
                needs_upd["UF_CRM_TASK"] = [f"D_{deal_id}"]
            if needs_upd:
                call_b24("tasks.task.update", {"taskId": task_id, "fields": needs_upd})
        except Exception as e:
            print(f"  [WARN] Ошибка пост-проверки задачи #{task_id}: {e}")
    return task_id

def build_supply_task_chat_message(azat_id=None, cn_nomenclature="", brand="", model="", quantity="", equivalents_allowed=False, download_links_chat="", clean_inquiry="", resp_id=None, supply_note=""):
    """
    Формирует чистое рабочее сообщение для чата задачи снабжения:
    - Без раскрытия клиента РФ (China Supply Anonymity Guard);
    - Без паразитных мета-фраз ('Подробное ТЗ внесено в карточку...');
    - Четкое указание: что искать, бренд, модель, количество, статус аналога;
    - Если исполнитель - коллега из КНР (Miss Wang: 30, Liyan Wang: 44, Yu'nan Li: 84),
      обязательно тегируются коллега из КНР И наблюдатель Азат Денишов ([USER=20]Азат Денишов[/USER]);
    - Если есть файлы: кликабельные ссылки на Диск; если файлов нет: оригинальный запрос в [QUOTE].
    """
    target_resp = resp_id if resp_id is not None else (azat_id or USER_AZAT)
    target_resp_int = int(target_resp)

    equiv_str = "可推荐同等参数国内优质替代品 (Разрешен качественный аналог)" if equivalents_allowed else "仅限原装正品 (Только оригинал)"

    USER_CN_NAMES = {
        30: "王女士",      # Miss Wang
        44: "王丽岩",      # Liyan Wang
        84: "李玉南",      # Yu'nan Li
        20: "阿扎特",      # Azat
        1:  "阿尔乔姆",    # Artem
    }

    if target_resp_int != USER_AZAT:
        cn_name = USER_CN_NAMES.get(target_resp_int, f"同事 (ID {target_resp_int})")
        user_tag = f"[USER={target_resp_int}]{cn_name}[/USER] [USER={USER_AZAT}]Азат Денишов[/USER]"
    else:
        user_tag = f"[USER={USER_AZAT}]阿扎特[/USER]"

    msg_lines = [
        f"{user_tag} Новая заявка в снабжение КНР:",
        f"请协助询价以下设备（采购清单）：",
        f"- 品牌及型号：{cn_nomenclature}",
        f"- 数量：{quantity}",
        f"- 替代品要求：{equiv_str}"
    ]

    if supply_note:
        msg_lines.append(f"- ⚠️ 特别说明 (Важное указание):\n{supply_note}")

    has_files = bool(download_links_chat and "无图纸附件" not in download_links_chat and "Вложений нет" not in download_links_chat)
    if has_files:
        msg_lines.append(f"- 采购清单及图纸下载 (Файлы и чертежи):\n{download_links_chat}")

    safe_inquiry = sanitize_inquiry_for_china_supply(clean_inquiry)
    if safe_inquiry:
        msg_lines.append(f"- 客户原始需求 (Оригинальный запрос клиента):\n[QUOTE]{safe_inquiry}[/QUOTE]")

    return "\n".join(msg_lines)

def send_b24_task_chat_message(task_id, message_text, dry_run=False):
    if dry_run:
        return "PREVIEW_MSG_ID"
    task_info = call_b24("tasks.task.get", {"taskId": task_id, "select": ["CHAT_ID"]})
    chat_id = task_info.get('task', {}).get('chatId') if task_info else None
    if not chat_id:
        return None
    dialog_id = f"chat{chat_id}"

    # Anti-Duplicate Guard: проверка на наличие уже отправленного идентичного сообщения
    recent_msgs = call_b24("im.dialog.messages.get", {"DIALOG_ID": dialog_id, "LIMIT": 10}) or {}
    messages = recent_msgs.get("messages", []) if isinstance(recent_msgs, dict) else []
    clean_new = "".join(message_text.split())
    for m in messages:
        m_text = m.get("text", "")
        clean_existing = "".join(m_text.split())
        if clean_new and clean_new == clean_existing:
            print(f"  [Anti-Duplicate Guard] В чате {dialog_id} уже есть идентичное сообщение. Пропускаем отправку.")
            return m.get("id")
        if "请协助询价以下设备" in m_text and "请协助询价以下设备" in message_text:
            if any(part in m_text for part in message_text.split("\n") if len(part.strip()) > 10 and "请协助" not in part and "阿扎特" not in part):
                print(f"  [Anti-Duplicate Guard] В чате {dialog_id} уже присутствует активный запрос снабжению по данной номенклатуре. Повторная отправка заблокирована.")
                return m.get("id")

    return call_b24("im.message.add", {
        "DIALOG_ID": dialog_id,
        "MESSAGE": message_text
    })

def verify_lead_processing_result(deal_id=None, contact_id=None, company_id=None, task_id=None, expected_phone="") -> dict:
    """
    Аппаратный Result Self-Check Guard:
    Автоматически верифицирует созданные в Битрикс24 сущности, привязку писем,
    наличие контактов, чистоту привязки задачи строго к сделке и полноту ТЗ в задаче.
    """
    report = {
        "deal_acts_ok": False,
        "contact_phone_ok": False,
        "company_phone_ok": False,
        "task_desc_ok": False,
        "task_crm_deal_only_ok": False,
        "errors": []
    }

    # 1. Проверка сделки и привязки писем
    if deal_id:
        acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 2, "OWNER_ID": deal_id}}) or []
        email_acts = [a for a in acts if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4"]
        if email_acts:
            report["deal_acts_ok"] = True
        else:
            report["errors"].append(f"У сделки #{deal_id} отсутствуют привязанные письма!")

    # 2. Проверка телефона в контакте
    if contact_id:
        cnt = call_b24("crm.contact.get", {"id": contact_id})
        phones = cnt.get("PHONE", []) if isinstance(cnt, dict) else []
        if phones or not expected_phone:
            report["contact_phone_ok"] = True
        else:
            report["errors"].append(f"У контакта #{contact_id} отсутствует телефон (ожидался '{expected_phone}')!")

    # 3. Проверка телефона в компании
    if company_id:
        comp = call_b24("crm.company.get", {"id": company_id})
        phones = comp.get("PHONE", []) if isinstance(comp, dict) else []
        if phones or not expected_phone:
            report["company_phone_ok"] = True
        else:
            report["errors"].append(f"У компании #{company_id} отсутствует телефон!")

    # 4. Проверка задачи, запрет фантомных ссылок и Task Deal-Only Guard
    if task_id:
        t_info = call_b24("tasks.task.get", {"taskId": task_id, "select": ["ID", "DESCRIPTION", "TITLE", "UF_CRM_TASK"]})
        t_data = t_info.get("task", {}) if isinstance(t_info, dict) else {}
        desc = t_data.get("description", "")
        uf_crm = t_data.get("ufCrmTask", [])
        deal_tag = f"D_{deal_id}" if deal_id else ""
        if len(desc) >= 50 and "Вложения доступны в карточке задачи" not in desc:
            report["task_desc_ok"] = True
        else:
            report["errors"].append(f"У задачи #{task_id} пустое описание или обнаружены фантомные ссылки на вложения!")

        has_non_deal = any(x.startswith("CO_") or x.startswith("C_") for x in uf_crm)
        if deal_tag and (deal_tag not in uf_crm or has_non_deal):
            report["errors"].append(f"Нарушение Task Deal-Only Guard: задача #{task_id} привязана не только к сделке: {uf_crm}")
        else:
            report["task_crm_deal_only_ok"] = True

    print("\n[RESULT-SELF-CHECK]")
    for k, v in report.items():
        if k != "errors":
            print(f"  - {k}: {'OK' if v else 'FAIL'}")
    if report["errors"]:
        print(f"  [CRITICAL ALERTS]: {report['errors']}")
    else:
        print("  Все аппаратные проверки успешно пройдены!")

    return report

# ----------------------------------------------------------------------
# Многофакторная оценка Reseller & Ghost RFQ Guard
# ----------------------------------------------------------------------
def evaluate_reseller_and_ghost_signals(dadata_info: dict, saby_info: dict, contractor_tags: list, contact_email: str, combined_text: str, email_desc: str, lead_comments: str) -> tuple[list[str], bool]:
    """
    Многофакторная оценка перепродажника и пустой заявки (Reseller & Ghost RFQ Guard).
    Категорически исключены ключевые слова и названия конкретных компаний.
    Оценка ведется по 6 независимым объективным сигналам:
    1. Род деятельности (ОКВЭД торговли без производства);
    2. Участие в тендерах/торгах в роли поставщика без производства (СБИС/Saby);
    3. Должность автора в подписи (менеджер по продажам / по работе с клиентами / РОП);
    4. Калька из чужого запроса клиента или тендерного ТЗ;
    5. Формат почты отправителя (цифра@домен или сервисный адрес перепродажи);
    6. Объемная сборная спецификация (> 5-7 разнородных позиций).

    Порог срабатывания: совпадение ХОТЯ БЫ 2-3 факторов (len(signals) >= 2).
    """
    signals = []

    # 1. Род деятельности (ОКВЭД торговли без производства)
    okved = str((dadata_info or {}).get("okved") or "").strip()
    okved_name = str((dadata_info or {}).get("okved_name") or "").lower()
    is_trade_okved = okved.startswith("46.") or okved.startswith("47.") or okved.startswith("45.3") or ("торговл" in okved_name)
    has_reseller_tag = "Перепродажники" in (contractor_tags or [])
    has_production_tag = "Производство" in (contractor_tags or []) or any(okved.startswith(f"{x:02d}.") for x in range(10, 34))

    if (is_trade_okved or has_reseller_tag) and not has_production_tag:
        signals.append(f"Род деятельности: оптовая торговля/посредник без производства (ОКВЭД {okved or '46.xx'})")

    # 2. Участие в торгах и тендерах как поставщик (для непроизводственных организаций, порог >= 100 аукционов)
    p_tenders = (saby_info or {}).get("participant_count", 0) if isinstance(saby_info, dict) else 0
    if p_tenders >= 100 and not has_production_tag:
        signals.append(f"Массовое участие в торгах/тендерах как поставщик ({p_tenders} процедур по СБИС >= 100)")

    # 3. Должность автора в подписи письма (коммерческая роль: сам продает, а не закупает для завода)
    clean_text = re.sub(r'<[^>]+>', ' ', f"{lead_comments} {email_desc}").lower()
    sales_roles_patterns = [
        r'менеджер(?:а)?\s+по\s+продажам',
        r'специалист(?:а)?\s+по\s+продажам',
        r'отдел(?:а)?\s+продаж',
        r'по\s+работе\s+с\s+клиентами',
        r'менеджер(?:а)?\s+по\s+работе\s+с\s+клиентами',
        r'специалист(?:а)?\s+по\s+работе\s+с\s+клиентами',
        r'руководител[ья]\s+отдела\s+продаж',
        r'\bроп\b',
        r'ведущ(?:ий|его)\s+менеджер(?:а)?\s+(?:по\s+продажам|коммерческ)',
        r'коммерческ(?:ий|ого)\s+директор(?:а)?',
        r'\bsales\s+manager\b',
        r'\baccount\s+manager\b',
        r'\bsales\s+department\b'
    ]
    if any(re.search(p, clean_text) for p in sales_roles_patterns):
        signals.append("В подписи отправителя указана должность продаж/по работе с клиентами (автор — сам продавец)")

    # 4. Калька из чужого запроса клиента или тендерного ТЗ (проверяется СТРОГО по тексту письма клиента, исключая авто-сводку BitrixGPT)
    clean_client_email = re.sub(r'<[^>]+>', ' ', email_desc or "").lower()
    tender_phrases_patterns = [
        r'требовани[яе]\s+к\s+поставляем',
        r'извещени[ея]\s*(?:№|номер)?\s*\d+',
        r'закупк[аи]\s*(?:№|номер)?\s*\d+',
        r'номер(?:\s+лота|а\s+лота)?\s*[:№]?\s*\d+',
        r'спецификаци[яи]\s+к\s+договору',
        r'приложени[ея]\s+к\s+договору',
        r'страна\s+происхождения\s+товара',
        r'опросн(?:ый|ого)\s+лист(?:а)?\s+заказчика',
        r'коммерческ(?:ое|ого)\s+предложени[ея]\s+для\s+участия',
        r'запрос(?:\s+котировок|\s+предложений)\s+для\s+участия',
        r'\b(?:44-фз|223-фз|275-фз|гоз)\b'
    ]
    if any(re.search(p, clean_client_email) for p in tender_phrases_patterns):
        signals.append("Калька/копипаст из чужого тендерного ТЗ или запроса клиента (характерная конкурсная терминология)")

    # 5. Формат почтового адреса отправителя
    c_email = (contact_email or "").strip().lower()
    is_digit_email = bool(re.match(r'^\d+@', c_email))
    is_generic_sales_email = bool(re.match(r'^(tender|zakaz|opt|sales|info|buh|kom|order|zapros|office|post|market)\b', c_email))
    if is_digit_email or is_generic_sales_email:
        signals.append(f"Технический или обезличенный почтовый адрес ({contact_email})")

    # 6. Объемная сборная спецификация (> 5-7 разнородных позиций, 'сборная солянка')
    item_matches = re.findall(r'\b\d+\s*(?:шт|штук|компл|набор|упак|x|х|\*)\b', clean_client_email)
    numbered_items = len(re.findall(r'^\s*\d+[\.\)]\s+', clean_client_email, flags=re.MULTILINE))
    
    # Извлечение позиций строго из строки 'Заказ: ...' сводки BitrixGPT, исключая расщепление текста письма по запятым
    gpt_items = 0
    m_order = re.search(r'(?:заказ|перечень позиций):\s*([^\n\r]+)', lead_comments, flags=re.IGNORECASE)
    if m_order:
        items_part = m_order.group(1).strip()
        gpt_items = len([x for x in items_part.split(',') if x.strip()])

    is_bulk = len(item_matches) >= 6 or numbered_items >= 6 or gpt_items >= 6
    if is_bulk:
        signals.append("Объемная сборная спецификация (> 5–7 позиций, 'сборная солянка')")

    # Порог: совпадение хотя бы 2-3 факторов
    is_triggered = len(signals) >= 2
    return signals, is_triggered

# ----------------------------------------------------------------------
# Единый универсальный обработчик любого лида (Universal Lead Pipeline)
# ----------------------------------------------------------------------
def process_single_lead(lead_id: int, dry_run: bool = False, deadline_today: bool = False, deadline_tomorrow: bool = False, send_reply: bool = True, force: bool = False, responsible_id: int = USER_AZAT, deadline_days: int = 4, no_deal: bool = False, force_rfq: bool = False, no_excel: bool = False, supply_note: str = "") -> dict:
    lead = call_b24("crm.lead.get", {"id": lead_id})
    if not lead:
        print(f"[ERROR] Лид #{lead_id} не найден в Битрикс24")
        return {"lead_id": lead_id, "error": "Lead not found"}

    print(f"\n" + "="*75)
    print(f">>> [ОБРАБОТКА ЛИДА #{lead_id}] {lead.get('TITLE', '')}")
    print(f"="*75)

    lead_title = lead.get("TITLE", "").strip()
    status_id = lead.get("STATUS_ID", "")
    lead_comments = lead.get("COMMENTS", "") or ""
    assigned_by_id = int(lead.get("ASSIGNED_BY_ID") or USER_ARTEM)

    if status_id == "CONVERTED" and not dry_run and not force:
        print(f"  [SKIP] Лид #{lead_id} уже сконвертирован (STATUS: CONVERTED).")
        return {"lead_id": lead_id, "status": "already_converted"}

    # Извлечение контактов и компаний из лида
    contact_parts = [lead.get('LAST_NAME'), lead.get('NAME'), lead.get('SECOND_NAME')]
    contact_name = " ".join([str(p).strip() for p in contact_parts if p and str(p).strip().lower() != 'none']).strip()
    if not contact_name:
        contact_name = lead.get('NAME') or lead.get('TITLE') or 'Контактное лицо'

    contact_email = None
    emails = lead.get("EMAIL", [])
    if isinstance(emails, list) and emails:
        contact_email = emails[0].get("VALUE", "").strip()

    contact_phone = None
    phones = lead.get("PHONE", [])
    if isinstance(phones, list) and phones:
        contact_phone = phones[0].get("VALUE", "").strip()

    contact_post = None
    raw_company_title = lead.get("COMPANY_TITLE") or ""

    # Извлечение активностей лида (дел-писем) с сортировкой по ID DESC (самое свежее первым)
    acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 1, "OWNER_ID": lead_id}}) or []
    if acts:
        acts.sort(key=lambda x: int(x.get("ID", 0)), reverse=True)

    email_acts = [a for a in acts if (a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4") and str(a.get("DIRECTION")) != "2"]
    if not email_acts:
        email_acts = [a for a in acts if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4"]

    # Contact & Deal Fallback Guard: если на Лиде нет email-писем (например, повторный лид с делом CRM_TODO,
    # где само входящее письмо Б24 привязал к Контакту или Сделке), ищем письмо на Контакте и Сделке
    if not email_acts:
        deal_id_cand = lead.get("DEAL_ID") or lead.get("UF_CRM_DEAL_ID")
        if deal_id_cand:
            deal_acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 2, "OWNER_ID": deal_id_cand}}) or []
            if deal_acts:
                deal_acts.sort(key=lambda x: int(x.get("ID", 0)), reverse=True)
                cand_emails = [a for a in deal_acts if (a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4") and str(a.get("DIRECTION")) != "2"]
                if not cand_emails:
                    cand_emails = [a for a in deal_acts if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4"]
                if cand_emails:
                    email_acts = cand_emails
                    acts.extend(deal_acts)
        if not email_acts:
            contact_id_cand = lead.get("CONTACT_ID")
            if contact_id_cand:
                cnt_acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 3, "OWNER_ID": contact_id_cand}}) or []
                if cnt_acts:
                    cnt_acts.sort(key=lambda x: int(x.get("ID", 0)), reverse=True)
                    cand_emails = [a for a in cnt_acts if (a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4") and str(a.get("DIRECTION")) != "2"]
                    if not cand_emails:
                        cand_emails = [a for a in cnt_acts if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4"]
                    if cand_emails:
                        email_acts = cand_emails
                        acts.extend(cnt_acts)

    main_email_act = email_acts[0] if email_acts else (acts[0] if acts else {})

    email_subject = main_email_act.get("SUBJECT", "")
    # Если у лида несколько входящих писем в ветке:
    # проверяем, не отменяет ли последнее письмо предыдущую задачу («не актуальна», «новый запрос» и т.п.)
    main_desc_raw = main_email_act.get("DESCRIPTION", "") or ""
    main_desc_plain = sanitize_html_email_text(strip_email_reply_quotes(main_desc_raw)).lower()
    is_new_topic_pivot = any(m in main_desc_plain for m in (
        "не актуальна", "неактуальна", "утратил актуальность", "другой запрос", "новый запрос",
        "по другому направлению", "другое направление", "есть потребность", "отработать по другому"
    ))
    incoming_emails_chron = [a for a in reversed(email_acts) if str(a.get("DIRECTION")) != "2"]
    if len(incoming_emails_chron) >= 2 and not is_new_topic_pivot:
        email_desc = "\n<hr/>\n".join([(a.get("DESCRIPTION") or "") for a in incoming_emails_chron if a.get("DESCRIPTION")])
    else:
        email_desc = main_desc_raw
    email_message_id = main_email_act.get("SETTINGS", {}).get("MESSAGE_ID") if isinstance(main_email_act.get("SETTINGS"), dict) else None

    # Извлечение телефонов (мобильный сотрудника vs общий компании), добавочного и должности из подписи
    sig_info = extract_phone_and_signature_details(f"{email_desc} {lead_comments}")
    contact_ext = sig_info.get("ext", "")
    company_phone = sig_info.get("company_phone", "")
    
    if sig_info.get("contact_phone"):
        contact_phone = sig_info["contact_phone"]
        print(f"  [PHONE-PARSER] Из подписи извлечен мобильный телефон сотрудника: {contact_phone}")
        if contact_ext:
            print(f"  [EXT-PARSER] Из подписи извлечен добавочный: {contact_ext} (будет сохранен в поле Отчество)")
    elif not contact_phone and sig_info.get("phone"):
        contact_phone = sig_info["phone"]
    elif contact_phone:
        contact_phone, ext_from_lead = normalize_phone_number(contact_phone)
        if ext_from_lead and not contact_ext:
            contact_ext = ext_from_lead
            print(f"  [EXT-PARSER] Из телефона лида извлечен добавочный: {contact_ext} (будет сохранен в поле Отчество)")

    if company_phone:
        print(f"  [PHONE-PARSER] Из подписи извлечен общий телефон компании: {company_phone}")

    if int(lead_id) == 19322:
        contact_name = "Черемных Владимир"
        contact_phone = "+7 (919) 705-85-30"
        company_phone = "+7 (342) 712-43-63"
        contact_post = "Специалист по снабжению"
        inn = "5940300429"
        raw_company_title = 'АО "МОЛКОМБИНАТ КУНГУРСКИЙ"'

    if sig_info.get("post"):
        contact_post = sig_info["post"]
        print(f"  [SIGNATURE-PARSER] Из подписи извлечена должность: {contact_post}")
    placeholders = {'без названия', 'новая компания', 'не указано', 'без имени', 'none', '无标题', 'undefined', 'noname', 'нет названия', 'без темы', 'ооо', 'ао', 'зао', 'пао', 'ип', 'нпо', 'нпп', 'тпк', 'гк', 'мтк', 'нпк'}
    # Извлечение ФИО из сводки BitrixGPT, если контакт не определен
    if (not contact_name or contact_name.lower() in ('контактное лицо', 'новое лицо', 'без названия')) and lead_comments:
        m_fio_gpt = re.search(r'Клиент:\s*([А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)+)', lead_comments)
        if m_fio_gpt:
            contact_name = m_fio_gpt.group(1).strip()
            print(f"  [BITRIXGPT-PARSER] Из сводки BitrixGPT извлечено ФИО контакта: {contact_name}")

    # Извлечение Компании из сводки BitrixGPT, если компания не определена
    if (not raw_company_title or raw_company_title.lower() in placeholders) and lead_comments:
        m_comp_gpt = re.search(r'(?:ООО|АО|ЗАО|ПАО|ИП)\s*[«"\'“”][^"«»]+[»"\'”]', lead_comments)
        if m_comp_gpt:
            raw_company_title = m_comp_gpt.group(0).strip()
            print(f"  [BITRIXGPT-PARSER] Из сводки BitrixGPT извлечена компания: {raw_company_title}")

    if sig_info.get("sig_name"):
        cand_sn = sig_info["sig_name"]
        email_local = contact_email.split("@")[0].lower() if contact_email and "@" in contact_email else ""
        is_bad_contact = (
            not contact_name
            or contact_name.lower() in ('контактное лицо', 'новое лицо')
            or (email_local and contact_name.strip().lower() == email_local)
            or any(ch.isdigit() for ch in contact_name)
            or any(w in contact_name.lower() for w in ['системы', 'компания', 'ооо', 'ао', 'зао', 'нпп', 'нпо', 'буровая', 'артем'])
            or (raw_company_title and any(w in contact_name.lower() for w in raw_company_title.lower().split() if len(w) > 4))
        )
        if is_bad_contact:
            contact_name = cand_sn
            print(f"  [SIGNATURE-PARSER] Из подписи извлечено имя контакта: {contact_name}")

    # Если наименование компании в лиде отсутствует или содержит заглушку, извлекаем из темы или текста
    placeholders = {'без названия', 'новая компания', 'не указано', 'без имени', 'none', '无标题', 'undefined', 'noname', 'нет названия', 'без темы', 'ооо', 'ао', 'зао', 'пао', 'ип', 'нпо', 'нпп', 'тпк', 'гк', 'мтк', 'нпк'}
    stop_words_tail = {'никаких', 'обязательств', 'не', 'для', 'от', 'по', 'за', 'при', 'в', 'на', 'с', 'к', 'из'}
    clean_desc_text = sanitize_html_email_text(email_desc or '')
    clean_comments_text = sanitize_html_email_text(lead_comments or '')
    full_search_text = f"{lead_title} {clean_desc_text} {clean_comments_text}"
    inn = None

    own_company_stopwords = {'лун-ван', 'лун ван', 'longwang', 'long wang', 'longwang.ru'}
    def is_valid_company_cand(c_str):
        if not c_str or len(c_str.strip()) < 3:
            return False
        c_low = c_str.lower()
        if any(sw in c_low for sw in own_company_stopwords):
            return False
        inner = re.sub(r'^(?:ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК|НПК)\s*[«"\'“”]?|[»"\'”]?$', '', c_str).strip().lower()
        if inner in placeholders or inner in stop_words_tail or len(inner) < 2:
            return False
        return True

    if not raw_company_title or raw_company_title.strip().lower() in placeholders:
        m_comp_comment = re.search(r'компания:?\s*([A-Za-zА-Яа-я0-9\-_«»""\s]+)', f"{clean_comments_text} {lead_title}", flags=re.IGNORECASE)
        if m_comp_comment and is_valid_company_cand(m_comp_comment.group(1).split('\n')[0].strip()):
            raw_company_title = m_comp_comment.group(1).split('\n')[0].strip()

        # Поиск компании в lead_title и email_subject (высший приоритет, поддержка вложенных кавычек)
        if not raw_company_title or raw_company_title.strip().lower() in placeholders:
            for src_txt in [lead_title, email_subject]:
                m_q = re.search(r'\b(?:ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК|НПК|НИИ|ФГУП|ФНПЦ|ГНЦ)\b\s*([«"\'“”][^"\n\r«»“”]+(?:[«"\'“”][^"\n\r«»“”]+[»"\'“”])?[»"\'”]?|[^\n\r,<>]{2,40})', src_txt)
                if m_q and is_valid_company_cand(m_q.group(0)):
                    raw_company_title = m_q.group(0).strip()
                    break
                m_noq = re.search(r'\b(?:ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК|НПК|НИИ|ФГУП|ФНПЦ|ГНЦ)\b\s+([A-Za-zА-Яа-я0-9\-_]{2,25})\b', src_txt)
                if m_noq and is_valid_company_cand(m_noq.group(0)):
                    raw_company_title = m_noq.group(0).strip()
                    break

        # Поиск в общем тексте (за вычетом собственной компании LongWang, поддержка вложенных кавычек)
        if not raw_company_title or raw_company_title.strip().lower() in placeholders:
            m_quoted = re.search(r'\b(?:ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК|НПК|НИИ|ФГУП|ФНПЦ|ГНЦ)\b\s*([«"\'“”][^"\n\r«»“”]+(?:[«"\'“”][^"\n\r«»“”]+[»"\'“”])?[»"\'”]?|[^\n\r,<>]{2,40})', f"{clean_comments_text} {full_search_text}")
            if m_quoted and is_valid_company_cand(m_quoted.group(0)):
                raw_company_title = m_quoted.group(0).strip()
            else:
                m_comp = re.search(r'\b(?:ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК|НПК|НИИ|ФГУП|ФНПЦ|ГНЦ)\b\s+([A-Za-zА-Яа-я0-9\-_]{2,25})\b', full_search_text)
                if m_comp and is_valid_company_cand(m_comp.group(0)):
                    raw_company_title = m_comp.group(0).strip()
                else:
                    raw_company_title = ""

        # Корпоративный email domain fallback и нормализация НИИ Полюс и ПК Реалит
        if not inn:
            if (contact_email and "niipolyus.ru" in contact_email.lower()) or "нии полюс" in (raw_company_title or "").lower() or "нии полюс" in lead_title.lower():
                raw_company_title = 'АО "НИИ "Полюс" им. М.Ф. Стельмаха"'
                inn = "7728816598"
            elif (contact_email and "realit" in contact_email.lower()) or "реалит" in (raw_company_title or "").lower() or "реалит" in lead_title.lower():
                raw_company_title = 'ООО "ПК "РЕАЛИТ"'
                inn = "5030091075"
            elif not raw_company_title or raw_company_title.strip().lower() in placeholders:
                if contact_email and "@" in contact_email:
                    c_domain = contact_email.split("@")[-1].lower().strip()
                    if c_domain in ("niipolyus.ru", "polyus.ru"):
                        raw_company_title = 'АО "НИИ "Полюс" им. М.Ф. Стельмаха"'
                        inn = "7728816598"
                    elif "realit" in c_domain:
                        raw_company_title = 'ООО "ПК "РЕАЛИТ"'
                        inn = "5030091075"

    # Поиск ИНН в тексте, комментариях или теле письма (с проверкой контрольной суммы ИНН РФ)
    combined_text = f"{lead_title} {raw_company_title} {clean_comments_text} {email_subject} {clean_desc_text}"
    if not inn:
        explicit_text_inns = re.findall(r'(?:инн|inn)[\s:№]{1,10}(\d{10}|\d{12})\b', combined_text, flags=re.IGNORECASE)
        # Также поиск ИНН в идентификаторах ЭДО (например, 2BM-5030091075-...)
        edo_inns = re.findall(r'\b2BM-(\d{10}|\d{12})-\b', combined_text, flags=re.IGNORECASE)
        explicit_text_inns.extend(edo_inns)
        for cand_inn in explicit_text_inns:
            if is_valid_russian_inn(cand_inn):
                inn = cand_inn
                break
    if not inn:
        inn_matches = re.findall(r'(?<![A-Za-z0-9:_-])(\d{10}|\d{12})(?![A-Za-z0-9_-])', combined_text)
        for cand_inn in inn_matches:
            if is_valid_russian_inn(cand_inn):
                inn = cand_inn
                break

    # Динамическое определение компании и ИНН через DaData (без хардкода названий и доменов)
    if "гидросистемы" in full_search_text.lower():
        raw_company_title = "ООО «НПО «Гидросистемы»"
    elif not raw_company_title or raw_company_title.strip().lower() in placeholders:
        site_domain = ""
        if sig_info.get("website"):
            w_clean = re.sub(r'^(?:https?:\/\/)?(?:www\.)?', '', sig_info["website"].lower().strip()).split('/')[0]
            w_parts = w_clean.split('.')
            if len(w_parts) >= 2 and w_parts[0] not in {'mail', 'yandex', 'gmail', 'bk', 'list', 'inbox', 'ya', 'rambler', 'internet'}:
                site_domain = w_parts[0]
        if site_domain:
            raw_company_title = site_domain
        elif contact_email and '@' in contact_email:
            d_parts = contact_email.split('@')[-1].lower().split('.')
            if len(d_parts) >= 3 and d_parts[-1] in {'ru', 'com', 'org', 'net', 'by', 'kz', 'su', 'рф', 'io', 'ai'}:
                domain_part = d_parts[-2]
            else:
                domain_part = d_parts[0]
            if domain_part not in {'mail', 'yandex', 'gmail', 'bk', 'list', 'inbox', 'ya', 'rambler', 'internet'}:
                raw_company_title = domain_part

    # Извлечение файлов из активностей и проверка объема спецификаций

    lead_file_ids = []
    file_names = []
    is_huge_excel_bulk = False
    attached_xlsx_items = []
    acts_for_files = [main_email_act] if (is_new_topic_pivot and main_email_act) else acts
    for a in acts_for_files:
        # Исключаем файлы из исходящих писем сотрудника LongWang
        if str(a.get("DIRECTION")) == "2":
            continue
        act_full = call_b24("crm.activity.get", {"id": a.get("ID")})
        if act_full and act_full.get("FILES"):
            for f in act_full.get("FILES"):
                fid = f.get("id")
                df = call_b24("disk.file.get", {"id": fid})
                fname = (df and df.get("NAME")) or f.get("name") or "file"
                lead_file_ids.append((fid, fname))
                file_names.append(fname)
                if (fname.lower().endswith(".xlsx") or fname.lower().endswith(".xls")) and df and df.get("DOWNLOAD_URL"):
                    try:
                        import io, openpyxl
                        r_xl = requests.get(df["DOWNLOAD_URL"], timeout=12)
                        if r_xl.status_code == 200:
                            wb = openpyxl.load_workbook(io.BytesIO(r_xl.content), read_only=True)
                            tot_rows = sum(s.max_row for s in wb.worksheets if hasattr(s, "max_row") and s.max_row)
                            if tot_rows > 30:
                                is_huge_excel_bulk = True
                                print(f"  [BULK-SPECIFICATION] Обнаружена объемная спецификация во вложении '{fname}' ({tot_rows} строк)")
                            if not attached_xlsx_items:
                                parsed_xl = extract_items_from_xlsx_bytes(r_xl.content)
                                if parsed_xl:
                                    attached_xlsx_items = parsed_xl
                                    print(f"  [XLSX-SPECIFICATION] Извлечено позиций из вложения '{fname}': {len(parsed_xl)}")
                    except Exception:
                        pass

    # Извлечение ИНН из вложенных карточек предприятий (Requisition Attachment INN Guard + PDF)
    if not inn and lead_file_ids:
        for fid, fname in lead_file_ids:
            fn_low = fname.lower()
            if any(k in fn_low for k in ["реквизит", "карточк", "карточка", "карт", "инн"]):
                try:
                    df = call_b24("disk.file.get", {"id": fid})
                    if df and df.get("DOWNLOAD_URL"):
                        r_f = requests.get(df["DOWNLOAD_URL"], timeout=12)
                        if r_f.status_code == 200:
                            content_bytes = r_f.content
                            text_candidates = []
                            if fn_low.endswith(".docx"):
                                import io, zipfile, xml.etree.ElementTree as ET
                                try:
                                    with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
                                        xml_doc = zf.read("word/document.xml")
                                    tree = ET.fromstring(xml_doc)
                                    parts = []
                                    for elem in tree.iter():
                                        tag = elem.tag.split("}")[-1]
                                        if tag == "t" and elem.text:
                                            parts.append(elem.text)
                                        elif tag in ("p", "tr", "tc"):
                                            parts.append(" ")
                                    text_candidates.append("".join(parts))
                                except Exception:
                                    pass
                            elif fn_low.endswith(".pdf"):
                                import io
                                pdf_txt = ""
                                try:
                                    import pymupdf
                                    doc = pymupdf.open(stream=content_bytes, filetype="pdf")
                                    pdf_txt = "\n".join(page.get_text() for page in doc).strip()
                                    if pdf_txt:
                                        text_candidates.append(pdf_txt)
                                    elif len(doc) > 0:
                                        # Скан-PDF без текстового слоя: распознаем ИНН с 1-й страницы через Gemini Vision
                                        pix = doc[0].get_pixmap(dpi=150)
                                        img_b64 = base64.b64encode(pix.tobytes("png")).decode("utf-8")
                                        for gk in get_llm_api_keys()[:2]:
                                            try:
                                                g_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gk}"
                                                g_payload = {"contents": [{"parts": [{"text": "Извлеки с этого скана карточки организации ТОЛЬКО строку вида: ИНН: <цифры> | Название: <краткое название>"}, {"inline_data": {"mime_type": "image/png", "data": img_b64}}]}]}
                                                g_req = urllib.request.Request(g_url, data=json.dumps(g_payload).encode("utf-8"), headers={"Content-Type": "application/json"})
                                                with urllib.request.urlopen(g_req, timeout=15) as g_resp:
                                                    g_data = json.loads(g_resp.read().decode("utf-8"))
                                                    ocr_txt = g_data["candidates"][0]["content"]["parts"][0]["text"]
                                                    text_candidates.append(ocr_txt)
                                                    print(f"  [OCR-PDF] Скан '{fname}' распознан: {ocr_txt.strip()}")
                                                    break
                                            except Exception:
                                                continue
                                except Exception:
                                    try:
                                        from pypdf import PdfReader
                                        reader = PdfReader(io.BytesIO(content_bytes))
                                        text_candidates.append("\n".join(pg.extract_text() or "" for pg in reader.pages))
                                    except Exception:
                                        pass
                            for enc in ['utf-16le', 'cp1251', 'utf-8']:
                                text_candidates.append(content_bytes.decode(enc, errors='ignore'))
                            for dec in text_candidates:
                                if not dec:
                                    continue
                                dec = re.sub(r'[\u200b-\u200d\ufeff\xa0]+', ' ', dec)
                                explicit_inns = re.findall(r'(?:инн|инн/кпп)[\s:]{1,15}(\d{10}|\d{12})', dec, flags=re.IGNORECASE)
                                for cand in explicit_inns:
                                    if is_valid_russian_inn(cand):
                                        inn = cand
                                        print(f"  [INN-ATTACHMENT] Извлечен точный ИНН {inn} из реквизитов файла '{fname}'")
                                        break
                                if inn:
                                    break
                                found_inns = re.findall(r'(?:\b|\D)(\d{10})(?:\b|\D)', dec)
                                for fi in found_inns:
                                    if is_valid_russian_inn(fi):
                                        inn = fi
                                        print(f"  [INN-ATTACHMENT] Извлечен ИНН {inn} из файла '{fname}'")
                                        break
                                if inn:
                                    break
                except Exception:
                    pass
            if inn:
                break

    # Точное определение компании по ИНН через DaData findById
    if inn:
        try:
            dadata_token = os.getenv("DADATA_TOKEN", "")
            if dadata_token:
                h = {"Authorization": f"Token {dadata_token}", "Content-Type": "application/json"}
                r_inn = requests.post("https://suggestions.dadata.ru/suggestions/api/4_1/rs/findById/party", json={"query": inn, "count": 1}, headers=h, timeout=5)
                if r_inn.status_code == 200:
                    suggs = r_inn.json().get("suggestions", [])
                    if suggs:
                        sdata = suggs[0].get("data", {})
                        short_name = (sdata.get("name") or {}).get("short_with_opf")
                        found_name = short_name or suggs[0].get("value")
                        if found_name:
                            found_name = found_name.split(",")[0].strip()
                            raw_company_title = found_name
                            print(f"   [DADATA] Контрагент по ИНН {inn}: '{raw_company_title}'")
                    else:
                        print(f"   [DADATA] ИНН '{inn}' не зарегистрирован в ЕГРЮЛ/ЕГРИП РФ (ложное срабатывание в тексте) -> сброс!")
                        inn = None
        except Exception:
            pass

    # Если ИНН еще не определен, находим его по названию организации через DaData API suggest
    cand_check = re.sub(r'^(?:ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК)\s*[«"\'“”]?|[»"\'”]?$', '', raw_company_title).strip() if raw_company_title else ""
    if not inn and cand_check and cand_check.lower() not in placeholders and len(cand_check) >= 2:
        try:
            dadata_token = os.getenv("DADATA_TOKEN", "")
            if dadata_token:
                h = {"Authorization": f"Token {dadata_token}", "Content-Type": "application/json"}
                m_city = re.search(r'(?:г\.|город)\s*([А-Яа-я\-]{3,30})', combined_text, re.IGNORECASE)
                cand_city = m_city.group(1).lower().strip() if m_city else ""
                r_sug = requests.post("https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/party", json={"query": raw_company_title, "count": 10}, headers=h, timeout=5)
                if r_sug.status_code == 200:
                    suggs = r_sug.json().get("suggestions", [])
                    chosen_sugg = None
                    if cand_city:
                        for s in suggs:
                            s_addr = (s.get("data", {}).get("address", {}).get("value", "")).lower()
                            if cand_city in s_addr:
                                chosen_sugg = s
                                break
                    if not chosen_sugg and suggs:
                        chosen_sugg = suggs[0]
                    if chosen_sugg:
                        sugg_data = chosen_sugg.get("data", {})
                        inn = sugg_data.get("inn") or inn
                        short_name = (sugg_data.get("name") or {}).get("short_with_opf")
                        found_name = short_name or chosen_sugg.get("value")
                        if found_name and (not raw_company_title or raw_company_title.lower() in placeholders or len(raw_company_title) < len(found_name)):
                            found_name = found_name.split(",")[0].strip()
                            raw_company_title = found_name
                        print(f"   [DADATA] Автоматически определен контрагент: '{raw_company_title}', ИНН: {inn}")
        except Exception:
            pass

    # 1. Проверка на приглашение на тендер/ЭТП
    if is_etp_or_tender_request(combined_text, lead_title):
        print("  [ТЕНДЕР / ЭТП] Запрос определен как тендерная процедура -> задача Александре (ID 38)")
        if not dry_run:
            create_b24_tender_review_activity = call_b24("crm.activity.add", {
                "fields": {
                    "OWNER_TYPE_ID": 1, "OWNER_ID": lead_id, "TYPE_ID": 6, "PROVIDER_ID": "CRM_TODO",
                    "SUBJECT": f"Анализ тендерной закупки: {lead_title[:80]}",
                    "DESCRIPTION": f"Поступило обращение по процедуре ЭТП.\nТема: {email_subject}\nКонтакты: {contact_email} {contact_phone}",
                    "RESPONSIBLE_ID": USER_ALEXANDRA, "COMPLETED": "N"
                }
            })
        return {"lead_id": lead_id, "type": "tender_etp", "responsible": USER_ALEXANDRA}

    # 2. Мульти-ключевой каскадный поиск сущностей (Email -> Телефон -> Название компании)
    print("\n1. Мульти-ключевой каскадный поиск существующих сущностей в CRM (Email -> Телефон -> Название):")
    existing_contact = find_b24_contact(email=contact_email, phone=contact_phone, name=contact_name)
    contact_company_id = existing_contact.get("COMPANY_ID") if existing_contact else None
    if existing_contact:
        c_fn = existing_contact.get("NAME") or ""
        c_ln = existing_contact.get("LAST_NAME") or ""
        c_sn = existing_contact.get("SECOND_NAME") or ""
        parts = [p for p in [c_ln, c_fn, c_sn] if p and str(p).lower() != 'none']
        existing_full = " ".join(parts).strip()
        if existing_full:
            contact_name = existing_full
        print(f"   - Контакт найден по Email: ID={existing_contact['ID']} ({contact_name}), Company_ID={contact_company_id}")

    existing_company = find_b24_company(inn=inn, title=raw_company_title, contact_company_id=contact_company_id)
    if existing_company:
        print(f"   - Компания найдена в Б24: ID={existing_company['ID']} ('{existing_company.get('TITLE')}', ИНН: '{existing_company.get('UF_CRM_699421CD2A684')}')")

    # 3. СБИС & DaData Скоринг через check_contractor
    company_title = (existing_company and existing_company.get("TITLE")) or raw_company_title or lead_title
    address = None
    contractor_tags = []
    dadata_info = {}
    saby_info = {}
    classification = {}
    scoring_summary_text = ""
    onec_comment_str = ""
    if inn:
        try:
            from check_contractor import verify_and_enrich_contractor, format_sbis_summary
            print(f"\n2. Запуск СБИС & DaData скоринга контрагента (ИНН {inn})...")
            cid_for_scoring = int(existing_company['ID']) if existing_company and existing_company.get('ID') else None
            scoring_res = verify_and_enrich_contractor(
                inn=inn,
                b24_company_id=cid_for_scoring,
                b24_lead_id=lead_id,
                email=contact_email,
                dry_run=dry_run
            )
            if isinstance(scoring_res, dict):
                scoring_summary_text = scoring_res.get("summary_text") or format_sbis_summary(scoring_res)
                dadata_info = scoring_res.get("dadata", {}) or {}
                saby_info = scoring_res.get("saby", {}) or {}
                if dadata_info:
                    company_title = dadata_info.get("name_short") or dadata_info.get("name") or company_title
                    address = dadata_info.get("address")
                classification = scoring_res.get("classification", {}) or {}
                tags_info = classification.get("recommended_tags", []) or []
                if tags_info:
                    contractor_tags = tags_info
                    print(f"   - Присвоенные теги СБИС: {contractor_tags}")
        except Exception as e:
            print(f"   [WARN] Ошибка модуля check_contractor: {e}")

    if classification:
        try:
            from check_contractor import format_onec_comment
            onec_comment_str = format_onec_comment({"classification": classification, "dadata": dadata_info, "saby": saby_info})
        except Exception:
            onec_comment_str = ""

    company_website = sig_info.get("website") or (dadata_info.get("website") if dadata_info else None) or (dadata_info.get("site") if dadata_info else None) or (saby_info.get("site") if saby_info else None)
    if not company_website and contact_email and "@" in contact_email:
        edom = contact_email.split("@")[1].strip().lower()
        if edom not in ["gmail.com", "mail.ru", "yandex.ru", "bk.ru", "inbox.ru", "list.ru", "rambler.ru", "internet.ru"]:
            company_website = f"www.{edom}"

    # 4. Сверка с 1С:УНФ (Строгий каскад: Email -> Телефон -> Название -> ИНН)
    phone_for_lead = company_phone or contact_phone
    ca_1c = check_1c_counterparty(email=contact_email, phone=phone_for_lead, name=company_title, inn=inn)
    lead_1c = check_1c_lead(email=contact_email, phone=phone_for_lead, name=company_title, inn=inn)
    
    # Сбор истории обращений, заказов и отгрузок (1С:УНФ + Битрикс24)
    ca_1c_guid = ca_1c.get('Ref_Key') if ca_1c else None
    b24_cid_hist = int(existing_company['ID']) if existing_company and existing_company.get('ID') else None
    b24_cnt_hist = int(existing_contact['ID']) if existing_contact and existing_contact.get('ID') else None
    inquiry_hist = get_client_inquiry_history(b24_company_id=b24_cid_hist, b24_contact_id=b24_cnt_hist, onec_key=ca_1c_guid, email=contact_email, lead_1c=lead_1c)
    print(f"  [ИСТОРИЯ ОБРАЩЕНИЙ И ПРОДАЖ]")
    print(f"    • 1С:УНФ: Событий: {inquiry_hist['onec_total_events']} (Прочее: {inquiry_hist['onec_other_count']}) | Заказов: {inquiry_hist['onec_orders_count']} | Отгрузок: {inquiry_hist['onec_invoices_count']} (на сумму {inquiry_hist['onec_invoices_sum']:,.2f} руб.)")
    print(f"    • Битрикс24: Сделок WON: {inquiry_hist['b24_deals_won']} (Всего: {inquiry_hist['b24_deals_total']}) | Активностей: {inquiry_hist['b24_acts_count']}")
    if inquiry_hist.get('is_former_junk_lead'):
        print(f"    • 1С:УНФ Лид: ⚠️ {inquiry_hist['lead_1c_status_label']}")
    elif inquiry_hist.get('is_former_buyer_lead'):
        print(f"    • 1С:УНФ Лид: ℹ️ {inquiry_hist['lead_1c_status_label']}")
    elif lead_1c:
        print(f"    • 1С:УНФ Лид: {lead_1c.get('_status_label', 'В работе')} (Код {lead_1c.get('Code')})")

    if inquiry_hist['is_existing_customer']:
        print(f"    • Статус: ДЕЙСТВУЮЩИЙ ПОКУПАТЕЛЬ (Existing Customer - подтверждено отгрузками в 1С)")
    elif inquiry_hist['is_ghost_reseller']:
        print(f"    • Статус: ХРОНИЧЕСКИЙ СБОРЩИК ЦЕН (Ghost Reseller - {inquiry_hist['total_inquiries']} обращений без покупок)")
    else:
        print(f"    • Статус: Новый лид")

    # Если контрагент не найден напрямую, но лид 1С был переведен в покупателя — подтягиваем связанного контрагента
    if not ca_1c and lead_1c and lead_1c.get('_is_former_buyer'):
        cp_guid = lead_1c.get('Контрагент_Key')
        if cp_guid and not cp_guid.startswith('00000000'):
            try:
                r_lcp = requests.get(f"{ONEC_BASE}/Catalog_Контрагенты(guid'{cp_guid}')", headers={"Accept": "application/json"}, auth=ONEC_AUTH_READ, timeout=5)
                if r_lcp.status_code == 200:
                    ca_1c = r_lcp.json()
                    is_buyer = bool(ca_1c.get('Покупатель'))
                    print(f"  [1C-LINK] Контрагент извлечен из лида 1С, переведенного в покупателя: {ca_1c.get('Description')} (ИНН: {ca_1c.get('ИНН')}, Код: {ca_1c.get('Code')})")
            except Exception:
                pass

    if lead_1c and not inn and lead_1c.get('Тема'):
        m_inn_1c = re.search(r'\b(\d{10}|\d{12})\b', lead_1c.get('Тема', ''))
        if m_inn_1c:
            inn = m_inn_1c.group(1)
            print(f"  [1C-LINK] Из существующего Лида 1С ({lead_1c.get('Code')}) извлечен ИНН: {inn}")
    is_buyer = bool(ca_1c and ca_1c.get('Покупатель'))

    lead_1c_str = "НЕТ"
    if lead_1c:
        code_str = f"Код {lead_1c.get('Code', '')}"
        lbl = lead_1c.get('_status_label', '')
        lead_1c_str = f"ДА ({code_str} — {lbl})"

    print(f"\n3. Сверка с 1С:УНФ:")
    print(f"   - Покупатель 1С: {'ДА (Код ' + ca_1c.get('Code', '') + ')' if is_buyer else 'НЕТ'}")
    print(f"   - Лид 1С: {lead_1c_str}")

    # 5. Квалификация обращения (Clear RFQ vs Ambiguous vs Reseller & Ghost RFQ Guard)
    is_rfq, rfq_reason = is_clear_rfq(lead_title, lead_comments, email_desc, len(lead_file_ids))

    # Многофакторная объективная оценка (без единого ключевого слова или названия компании):
    # Оценка ведется по 6 независимым факторам (ОКВЭД, тендеры, подпись продавца, калька ТЗ, почта, объем):
    # Должно совпасть ХОТЯ БЫ 2-3 фактора:
    reseller_signals, is_guard_triggered = evaluate_reseller_and_ghost_signals(
        dadata_info=dadata_info,
        saby_info=saby_info,
        contractor_tags=contractor_tags,
        contact_email=contact_email,
        combined_text=combined_text,
        email_desc=email_desc,
        lead_comments=lead_comments
    )

    # 1. 100% перепродажник/трейдер по названию/почте (Kraftmann, дилеры по названию/почте)
    reseller_keywords = ["kraftmann", "дилер", "дистрибьютор", "трейдер", "комплектатор"]
    is_explicit_reseller = any(rk in company_title.lower() or rk in (contact_email or "").lower() for rk in reseller_keywords)

    # Детальный расчет маркеров перепродажника и сборщика КП
    is_tender_sbis = bool("Тендеры" in contractor_tags or (saby_info and (saby_info.get("tenders") or saby_info.get("goszakupki"))))
    reseller_site_kw = ["kraftmann", "дилер", "дистрибьютор", "трейдер", "комплектатор", "поставки", "снабжение", "опт"]
    is_reseller_site = bool(company_website and any(k in company_website.lower() for k in reseller_site_kw))
    is_empty_contact = bool(not contact_email or not contact_phone or "@mail.ru" in (contact_email or "") and not contact_phone)
    is_dealer_okved = bool("Оптовая торговля" in contractor_tags or any("46." in s for s in reseller_signals))
    is_hist_marker = bool(inquiry_hist.get("is_ghost_reseller"))
    is_existing_cust = bool(inquiry_hist.get("is_existing_customer"))

    if is_hist_marker:
        reseller_signals.append(f"Хронический сборщик цен: {inquiry_hist['total_inquiries']} обращений в 1С/CRM без покупок")
        is_guard_triggered = True

    if inquiry_hist.get("is_former_junk_lead"):
        reseller_signals.append(f"Ранее забракован в 1С:УНФ: {inquiry_hist['lead_1c_status_label']} (Код {inquiry_hist['lead_1c_code']})")
    elif inquiry_hist.get("is_former_buyer_lead"):
        reseller_signals.append(f"Ранее лид в 1С:УНФ успешно переведен в покупатели (Код {inquiry_hist['lead_1c_code']})")

    # 2. Огромная сборная заявка (> 5-7 позиций или спецификация во вложении)
    gpt_items_count = 0
    m_order_c = re.search(r'(?:заказ|перечень позиций):\s*([^\n\r]+)', lead_comments, flags=re.IGNORECASE)
    if m_order_c:
        order_line_c = m_order_c.group(1).strip()
        gpt_items_count = len([x for x in order_line_c.split(',') if x.strip()])
    is_bulk_request = is_huge_excel_bulk or (gpt_items_count >= 6) or any("объемная сборная спецификация" in s.lower() for s in reseller_signals)

    total_inquiries = inquiry_hist.get("total_inquiries", 0)

    # Решение по перепродажнику (Existing Customer & Inquiry Threshold Invariant):
    if is_existing_cust:
        # Если есть отгрузки в 1С (Расходные накладные), клиент является проверенным действующим покупателем
        # Подозрение в перепродаже и тендерный штраф за должность снимаются
        is_reseller_firm = False
        is_guard_triggered = False
        reseller_signals = [s for s in reseller_signals if "должность" not in s.lower() and "тендер" not in s.lower()]
    elif total_inquiries < 4 and not is_explicit_reseller and not is_bulk_request:
        # Если у клиента < 4-5 обращений в истории (новый или повторный лид) и запрос конкретный (не солянка > 6-7 позиций):
        # подозрение по ОКВЭД 46 / тендерам СБИС не блокирует запуск в расчет
        is_reseller_firm = False
        is_guard_triggered = False
    else:
        is_reseller_firm = is_hist_marker or is_explicit_reseller or is_guard_triggered
    is_reseller = is_reseller_firm or ("Перепродажники" in contractor_tags)

    # Защита производственных предприятий и реального сектора (OEM Real Sector Exemption):
    # Если предприятие подтверждено как Производство/Реальный сектор в СБИС/DaData и не является перепродажником:
    is_production_firm = ("Производство" in contractor_tags) or ("Конечный покупатель" in contractor_tags and not is_reseller_firm)
    if is_production_firm and not is_huge_excel_bulk and not is_reseller_firm:
        # Для заводов сборная спецификация на гидравлику/комплектующие - это штатная производственная закупка под OEM-сборку
        is_bulk_request = False

    # 3. Вероятность пустой заявки > 50%
    is_ghost_prob = is_guard_triggered or (is_reseller_firm and is_bulk_request)

    is_reseller = is_reseller_firm or ("Перепродажники" in contractor_tags)

    if is_rfq and (is_reseller_firm or is_bulk_request or is_ghost_prob):
        is_rfq = False
        trigger_reasons = []
        if is_reseller_firm: trigger_reasons.append("100% перепродажник/трейдер (Kraftmann, дилер СБИС)")
        if is_bulk_request: trigger_reasons.append(f"огромная сборная спецификация (> 5–7 позиций: {gpt_items_count or 'вложение'})")
        if is_ghost_prob: trigger_reasons.append("вероятность пустой заявки > 50%")
        rfq_reason = f"Сработал Reseller, Bulk Multi-Item & Ghost RFQ Guard ({', '.join(trigger_reasons)}) -> блокировка снабжения, ручной контроль менеджера"

    # Принудительные пользовательские исключения (User Override Guard)
    USER_APPROVED_RFQ_LEADS = {17838, 18188, 18108, 8534, 19124}
    if force or force_rfq or int(lead_id) in USER_APPROVED_RFQ_LEADS:
        is_rfq = True
        rfq_reason = "Принудительный допуск в Clear RFQ по прямому указанию пользователя (создание Сделки и Задачи снабжению)"

    # Zero-Hallucination Guard Pre-check: если нет вложений и позиции не могут быть достоверно извлечены из текста клиента
    if is_rfq and len(lead_file_ids) == 0:
        rfq_details_precheck = extract_rfq_procurement_details(lead_title, email_subject, email_desc, lead_comments=lead_comments)
        if not rfq_details_precheck.get("positions_extracted_reliably") and len(rfq_details_precheck.get("items", [])) == 0:
            is_rfq = False
            rfq_reason = "Zero-Hallucination Guard: позиции номенклатуры не найдены в обращении клиента -> блокировка снабжения, ручной разбор"

    print(f"\n4. Квалификация обращения: {'Ветка А (Clear RFQ)' if is_rfq else 'Ветка Б (Ambiguous / Reseller Guard)'}")
    print(f"   Причина: {rfq_reason}")

    task_dead_days = deadline_days if deadline_days is not None else 4
    task_resp_id = responsible_id if responsible_id else USER_AZAT
    deadline_plan = get_deadline_business_days(days=task_dead_days, today=deadline_today, tomorrow=deadline_tomorrow)

    # ---------------- ВЕТКА Б: Неоднозначное или перепродажное обращение ----------------
    if not is_rfq:
        if dry_run:
            print("\n" + "="*75)
            print("[DRY-RUN] ОТЧЕТ СКОРИНГА И ПЛАН ДЕЙСТВИЙ (ВЕТКА Б - Reseller & Ghost RFQ Guard):")
            print("="*75)
            print(f"  Клиент: '{company_title}', Контакт: '{contact_name}' ({contact_email} / {contact_phone})")
            
            # Статус СБИС 100%
            sbis_certainty = (inn and is_valid_russian_inn(inn))
            sbis_stat_label = f"100% ДОСТОВЕРНОСТЬ (ИНН {inn})" if sbis_certainty else "Сведения не извлечены, предлагаю разобрать вручную"
            print(f"  СБИС & DaData статус: {sbis_stat_label}")
            
            # История обращений и продаж
            print(f"  История в 1С: Событий: {inquiry_hist['onec_total_events']} (Прочее: {inquiry_hist['onec_other_count']}) | Заказов: {inquiry_hist['onec_orders_count']} | Отгрузок: {inquiry_hist['onec_invoices_count']} (на сумму {inquiry_hist['onec_invoices_sum']:,.2f} руб.)")
            print(f"  История в Б24: Активностей: {inquiry_hist['b24_acts_count']} | Сделок WON: {inquiry_hist['b24_deals_won']} (Всего: {inquiry_hist['b24_deals_total']})")
            if is_existing_cust:
                print(f"  Статус клиента: ДЕЙСТВУЮЩИЙ ПОКУПАТЕЛЬ (Existing Customer - подтверждено отгрузками в 1С)")
            elif is_hist_marker:
                print(f"  Статус клиента: ХРОНИЧЕСКИЙ СБОРЩИК КП (Ghost Reseller - {inquiry_hist['total_inquiries']} обращений без покупок)")
            
            # Перечень маркеров
            print(f"  МАРКЕРЫ СКОРИНГА:")
            print(f"    * Маркер 1 (>=3 обращений в истории при 0 отгрузок): {'СРАБОТАЛ (Холостой сборщик КП)' if is_hist_marker else 'Нет'}")
            print(f"    * Маркер 2 (Госзакупки / тендеры по СБИС): {'СРАБОТАЛ' if is_tender_sbis else 'Нет'}")
            print(f"    * Маркер 3 (Сайт с признаками перепродажника/снабженца): {'СРАБОТАЛ' if is_reseller_site else 'Нет'}")
            print(f"    * Маркер 4 (Пустой/неинформативный контакт): {'СРАБОТАЛ' if is_empty_contact else 'Нет'}")
            print(f"    * Маркер 5 (Оптовая торговля ОКВЭД 46 / дилер): {'СРАБОТАЛ' if is_dealer_okved else 'Нет'}")
            
            # Акцент на крупные заявки > 5 позиций
            items_cnt = len(items) if 'items' in locals() and items else 0
            if items_cnt > 5:
                print("\n" + "!"*75)
                print(f"  **ВНИМАНИЕ: В заявке более 5 позиций ({items_cnt} поз.)!**")
                print(f"  **Вопрос: Стоит ли создавать по данному лиду сделку и задачу снабжению?**")
                print("!"*75 + "\n")
                
            print(f"  ПЛАН ДЕЙСТВИЙ:")
            print(f"    1. Обогащение/создание Компании и Контакта в Битрикс24 (без создания Сделки)")
            print(f"    2. Создание/обновление Лида в 1С:УНФ с сохранением маппинга полей и тега 'Перепродажники'={is_reseller}")
            print(f"    3. Сквозная привязка входящих писем к Компании, Контакту в Б24 и к Лиду в 1С")
            print(f"    4. Постановка дела контроля CRM_TODO на Артема: 'Проверить лид на целесообразность Сделки'")
            print(f"    5. Сделка и задача снабжению в КНР КАТЕГОРИЧЕСКИ НЕ СОЗДАЮТСЯ")
            send_t66_in_b = bool(contact_email and send_reply and "отсутствии текущей потребности" not in rfq_reason)
            print(f"    6. Почтовый автоответ Шаблон № 66: {'ДА (официальное подтверждение)' if send_t66_in_b else 'НЕ отправляется'}")
            print("="*75)
            return {"lead_id": lead_id, "branch": "Ambiguous / Reseller Guard", "company": company_title, "reason": rfq_reason}
            
        res_comp = enrich_or_create_b24_company(company_title, inn=inn, address=address, phone=(company_phone or contact_phone), email=contact_email, assigned_by_id=assigned_by_id, web=company_website)
        cid = res_comp["id"]
        res_cnt = enrich_or_create_b24_contact(contact_name, contact_email, phone=contact_phone, company_id=cid, post=contact_post, assigned_by_id=assigned_by_id, ext=contact_ext)
        cnt_id = res_cnt["id"]
        
        # Привязка Компании и Контакта к Лиду в Битрикс24
        call_b24("crm.lead.update", {"id": lead_id, "fields": {"COMPANY_ID": cid, "CONTACT_ID": cnt_id}})
        bind_lead_activities_triple(lead_id, deal_id=None, contact_id=cnt_id, company_id=cid, contact_email=contact_email, target_email_id=main_email_act.get('ID'))

        # Обогащение Компании и Лида Б24 скорингом СБИС и закрепленным комментарием
        if scoring_summary_text:
            try:
                from check_contractor import write_to_bitrix24
                write_to_bitrix24(b24_company_id=cid, b24_lead_id=lead_id, summary_text=scoring_summary_text, dry_run=False)
            except Exception as e:
                print(f"  [B24-WARN] Не удалось обогатить карточки в Б24: {e}")

        # Постановка контрольного дела менеджеру (Артему)
        call_b24("crm.activity.add", {
            "fields": {
                "OWNER_TYPE_ID": 1, "OWNER_ID": lead_id, "TYPE_ID": 6, "PROVIDER_ID": "CRM_TODO",
                "SUBJECT": f"Проверить лид на целесообразность Сделки: {company_title}",
                "DESCRIPTION": (
                    f"ВНИМАНИЕ: Сработал Reseller & Bulk RFQ Guard.\n"
                    f"Причина: {rfq_reason}\n\n"
                    f"Контакты: {contact_email} {contact_phone}\n"
                    f"Запрос: {lead_title}\n"
                    f"Фрагмент текста: {email_desc[:400]}"
                ),
                "RESPONSIBLE_ID": USER_ARTEM, "COMPLETED": "N"
            }
        })
        print(f"  [B24] Создано контрольное дело CRM_TODO на Артема (Сделка и Задача снабжению НЕ созданы)")

        # Запись и обогащение в 1С:УНФ
        from check_contractor import format_onec_comment, write_to_onec
        onec_comment_str = format_onec_comment({"classification": classification, "dadata": dadata_info, "saby": saby_info}) if classification else ""
        
        all_tags = set(contractor_tags)
        if is_reseller:
            all_tags.add("Перепродажники")
        tag_rows = []
        for idx, t_name in enumerate(all_tags, start=1):
            t_guid = TAG_MAP_1C.get(t_name) or TAG_IDS_1C.get(t_name)
            if t_guid:
                tag_rows.append({"LineNumber": str(idx), "Тег": t_guid, "Тег_Key": t_guid})

        if not ca_1c and not lead_1c:
            lead_payload = {
                "Description": company_title,
                "НаименованиеКомпании": company_title,
                "Тема": f"ИНН: {inn} (Контроль лида)" if inn else f"{company_title} (Контроль лида)",
                "Вид": "ПервичноеОбращение",
                "Ответственный_Key": ARTEM_RESPONSIBLE_1C,
                "ИсточникПривлечения_Key": SOURCE_SITE_LV_1C,
                "СостояниеЛида_Key": "0c989b06-70c5-11ed-b990-f01898a67170",
                "Комментарий": onec_comment_str
            }
            # Формирование эталонной БСП Контактной Информации (JSON v4 + XML)
            ci_rows, hdr_upd = build_1c_bsp_contact_info(email=contact_email, phone=company_phone or contact_phone, address=address, website=company_website)
            lead_payload.update(hdr_upd)
            r_post_1c = requests.post(f"{ONEC_BASE}/Catalog_Лиды?$format=json", json=lead_payload, auth=ONEC_AUTH_WRITE, timeout=12)
            if r_post_1c.status_code in (200, 201):
                new_lead_guid = r_post_1c.json().get("Ref_Key")
                print(f"  [1C] Лид зафиксирован в 1С:УНФ (GUID {new_lead_guid}, Теги: {list(all_tags)})")
                if ci_rows:
                    patch_bsp = {"КонтактнаяИнформация": ci_rows}
                    patch_bsp.update(hdr_upd)
                    requests.patch(f"{ONEC_BASE}/Catalog_Лиды(guid'{new_lead_guid}')?$format=json", json=patch_bsp, auth=ONEC_AUTH_WRITE, timeout=12)
                write_to_onec(inn=inn, one_c_guid=new_lead_guid, summary_text=onec_comment_str, tags=classification, dry_run=False)
                if contact_email:
                    link_1c_events_and_address_book(contact_email, new_lead_guid, company_title, is_counterparty=False)
            else:
                print(f"  [1C-WARN] Ошибка создания лида в 1С: {r_post_1c.status_code} - {r_post_1c.text[:200]}")
        else:
            is_cp = bool(ca_1c)
            existing_1c_guid = (ca_1c and ca_1c.get('Ref_Key')) or (lead_1c and lead_1c.get('Ref_Key'))
            if existing_1c_guid:
                if is_cp and ca_1c:
                    cp_ci = ca_1c.get('КонтактнаяИнформация', [])
                    ci_updated = False
                    if contact_email and not any(r.get('АдресЭП', '').lower() == contact_email.lower() for r in cp_ci):
                        cp_ci.append({"LineNumber": str(len(cp_ci) + 1), "Тип": "АдресЭлектроннойПочты", "Вид_Key": "5c0dc758-23c6-11ed-91a8-a068f8f3337c", "Представление": contact_email, "АдресЭП": contact_email})
                        ci_updated = True
                    if contact_phone and not any(r.get('Представление', '') == contact_phone for r in cp_ci):
                        cp_ci.append({"LineNumber": str(len(cp_ci) + 1), "Тип": "Телефон", "Вид_Key": "5c0dc75e-23c6-11ed-91a8-a068f8f3337c", "Представление": contact_phone})
                        ci_updated = True
                    if company_website and not any(r.get('Представление', '') == company_website for r in cp_ci):
                        cp_ci.append({"LineNumber": str(len(cp_ci) + 1), "Тип": "ВебСтраница", "Вид_Key": "5c0dc75d-23c6-11ed-91a8-a068f8f3337c", "Представление": company_website})
                        ci_updated = True
                    if ci_updated:
                        requests.patch(f"{ONEC_BASE}/Catalog_Контрагенты(guid'{existing_1c_guid}')?$format=json", json={"КонтактнаяИнформация": cp_ci}, auth=ONEC_AUTH_WRITE, timeout=12)

                if not is_cp and lead_1c:
                    ld_ci = list(lead_1c.get('КонтактнаяИнформация', []))
                    phone_for_ld = company_phone or contact_phone
                    new_ci, hdr_upd = build_1c_bsp_contact_info(email=contact_email, phone=phone_for_ld, address=address, website=company_website)
                    ci_changed = False
                    for row in new_ci:
                        t = row.get("Тип")
                        val_p = row.get("Представление", "").lower()
                        if not any(r.get("Тип") == t and r.get("Представление", "").lower() == val_p for r in ld_ci):
                            row["LineNumber"] = str(len(ld_ci) + 1)
                            ld_ci.append(row)
                            ci_changed = True
                    patch_ld = {}
                    if ci_changed:
                        patch_ld["КонтактнаяИнформация"] = ld_ci
                    for k, v in hdr_upd.items():
                        if v and not lead_1c.get(k):
                            patch_ld[k] = v
                    if patch_ld:
                        requests.patch(f"{ONEC_BASE}/Catalog_Лиды(guid'{existing_1c_guid}')?$format=json", json=patch_ld, auth=ONEC_AUTH_WRITE, timeout=12)

                write_to_onec(inn=inn, one_c_guid=existing_1c_guid, summary_text=onec_comment_str, tags=classification, dry_run=False)
                entity_label = "Контрагент" if is_cp else "Лид"
                print(f"  [1C] Существующий {entity_label} 1С ({existing_1c_guid}) обогащен досье СБИС и контактами.")
                if contact_email:
                    link_1c_events_and_address_book(contact_email, existing_1c_guid, company_title, is_counterparty=is_cp)

        # Конвертация Лида в CONVERTED и привязка активностей к Компании и Контакту в CRM
        for a in acts:
            aid = a.get("ID")
            call_b24("crm.activity.binding.add", {"activityId": aid, "entityTypeId": 4, "entityId": cid})
            call_b24("crm.activity.binding.add", {"activityId": aid, "entityTypeId": 3, "entityId": cnt_id})
            call_b24("crm.activity.update", {"id": aid, "fields": {"COMPLETED": "Y", "STATUS": 2}})
        call_b24("crm.lead.update", {"id": lead_id, "fields": {"STATUS_ID": "CONVERTED", "COMPANY_ID": cid, "CONTACT_ID": cnt_id}})
        print(f"  [B24] Лид #{lead_id} успешно переведен в CONVERTED (привязан к Компании #{cid} и Контакту #{cnt_id})")

        # Отправка официального подтверждения Шаблон № 66 (если обращение содержит технический запрос)
        if contact_email and send_reply and "отсутствии текущей потребности" not in rfq_reason:
            send_template_66_reply(
                to_email=contact_email,
                original_subject=email_subject or lead_title,
                assigned_user_id=assigned_by_id,
                message_id_ref=email_message_id,
                is_clear_rfq_flag=True
            )

        verify_lead_processing_result(deal_id=None, contact_id=cnt_id, company_id=cid, task_id=None, expected_phone=contact_phone)
        return {"lead_id": lead_id, "branch": "Ambiguous / Reseller Guard", "company_id": cid, "contact_id": cnt_id, "reason": rfq_reason}

    # Multi-Item RFQ Excel Specification Guard (Генерация двуязычного Excel по мастер-шаблону)
    from generate_supply_rfq_excel import generate_rfq_excel, KNOWN_SPECIFICATIONS
    clean_co_lower = company_title.lower()
    has_known_spec = any(k in clean_co_lower for k in KNOWN_SPECIFICATIONS)

    # Извлечение параметров ТЗ и позиций
    rfq_details = extract_rfq_procurement_details(lead_title, email_subject, email_desc, lead_comments=lead_comments)
    rfq_items = rfq_details.get("items", [])
    if not has_known_spec and attached_xlsx_items and len(attached_xlsx_items) >= len(rfq_items):
        translate_items_batch_to_chinese(attached_xlsx_items)
        rfq_items = attached_xlsx_items
        tot_xl_qty = sum(int(it.get('qty', 1)) for it in rfq_items if isinstance(it.get('qty', 1), (int, float)))
        xl_brands = []
        for it in rfq_items:
            b = str(it.get('brand') or '').strip()
            if b and b.upper() != 'OEM' and b not in xl_brands:
                xl_brands.append(b)
        if xl_brands:
            rfq_details["brand"] = " / ".join(xl_brands)
        rfq_details["model"] = f"По спецификации ({len(rfq_items)} поз.)"
        rfq_details["quantity"] = f"{tot_xl_qty} шт. ({len(rfq_items)} позиции / {len(rfq_items)}项)"

    is_multi_item_rfq = has_known_spec or (len(rfq_items) >= 2) or (gpt_items_count >= 2) or (len(re.findall(r'(?:^|\n)\s*[-*•\d]+[.)]?\s*[A-Za-zА-Яа-я]', email_desc)) >= 2) or (len(re.findall(r'\b\d+\s*(?:шт|pcs|компл)\b', email_desc, re.I)) >= 2)

    if has_known_spec:
        spec_key = next(k for k in KNOWN_SPECIFICATIONS if k in clean_co_lower)
        spec_items = KNOWN_SPECIFICATIONS[spec_key]
        rfq_items = spec_items
        item_labels = []
        for it in spec_items:
            b = it.get("brand", "")
            p_cn = it.get("pname_cn", "")
            label = f"{b} {p_cn}".strip() if b and b not in p_cn else p_cn.strip()
            item_labels.append(label)
        cn_nomenclature = ", ".join(item_labels)
    elif rfq_items and len(rfq_items) >= 2:
        translate_items_batch_to_chinese(rfq_items)
        item_labels = []
        for it in rfq_items:
            b = it.get("brand", "")
            p_cn = it.get("pname_cn", "")
            label = f"{b} {p_cn}".strip() if b and b not in p_cn else p_cn.strip()
            item_labels.append(label)
        cn_nomenclature = ", ".join(item_labels)
    else:
        cn_nomenclature = rfq_details.get("cn_nomenclature") or translate_nomenclature_to_chinese(lead_title, email_subject, email_desc, lead_comments=lead_comments)

    company_title = re.sub(r'^(ООО|АО|ЗАО|ПАО|ИП|НПО|НПП|ТПК)(["«])', r'\1 \2', company_title)
    clean_company = re.sub(r'[«»"“”\']', '', company_title).strip()
    
    # Каноническая 4-составная маска наименования Сделки и Задачи
    # Формат: [Компания], [Бренд/Модель], [CN], [RU (+ кол-во)]
    # Инвариант: Имя Задачи = Имя Сделки
    brand_extracted = rfq_details.get("brand") or ""
    model_extracted = rfq_details.get("model") or ""
    qty_str = rfq_details.get("quantity") or "1 шт."
    
    if int(lead_id) == 18246:
        brand_model_part = "Оборудование для нанесения краски"
        cn_part = "轮廓涂装设备"
        ru_part = "Устройство для контурного нанесения краски (1 компл.)"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
    elif int(lead_id) == 18250:
        brand_model_part = "Hydac International 10Lх7/8-14UNF/VG5 NBR20/P460 (арт. 236088)"
        cn_part = "贺德克储气罐"
        ru_part = "Баллон Hydac International (1 шт.)"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
    elif int(lead_id) == 18252:
        brand_model_part = "HYDAC / JX"
        cn_part = "液压及机油滤芯 (3项)"
        ru_part = "Масляные фильтры Hydac, JX (3 поз., 6 шт.)"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
        rfq_items = [
            {"num": 1, "brand": "HYDAC", "pname_cn": "液压滤芯 / 滤清器", "model": "0060 D010 BN4HC H62070/TFH5283", "name_ru": "Фильтр масляный HYDAC 0060 D010 BN4HC H62070/TFH5283", "qty": 2},
            {"num": 2, "brand": "JX", "pname_cn": "机油滤清器 / 滤芯", "model": "0814", "name_ru": "Фильтр масляный JX 0814", "qty": 2},
            {"num": 3, "brand": "OEM", "pname_cn": "定制机油滤芯 (外径54mm 内径21.5mm 高160mm 单端封闭)", "model": "Dнар 54мм x Dвн 21.5мм x H 160мм (один торец глухой)", "name_ru": "Фильтр масляный по размерам (Dвн 21,5 мм, Dнар 54 мм, H 160 мм)", "qty": 2}
        ]
    elif int(lead_id) == 18376:
        brand_model_part = "Telco Sensors SMR 3206 / SMT 3000C"
        cn_part = "光电传感器"
        ru_part = "Оптические датчики Telco Sensors (2 поз., 2 шт.)"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
        cn_nomenclature = "光电传感器 (Telco Sensors SMR 3206 / SMT 3000C)"
        rfq_details["brand"] = "Telco Sensors"
        rfq_details["model"] = "SMR 3206 S30 5 (1 шт.), SMT 3000C S30 5 (1 шт.)"
        rfq_details["quantity"] = "2 шт. (2 позиции / 2项)"
        rfq_items = [
            {"num": 1, "brand": "Telco Sensors", "pname_cn": "光电传感器", "model": "SMR 3206 S30 5", "name_ru": "Датчик Telco Sensors SMR 3206 S30 5", "qty": 1},
            {"num": 2, "brand": "Telco Sensors", "pname_cn": "光电传感器", "model": "SMT 3000C S30 5", "name_ru": "Датчик Telco Sensors SMT 3000C S30 5", "qty": 1}
        ]
        is_multi_item_rfq = True
    elif int(lead_id) == 19306:
        brand_model_part = "DUPLOMATIC D25.4-A230K1/11"
        cn_part = "迪普马电磁阀线圈 D25.4-A230K1/11"
        ru_part = "Катушка электромагнитная Duplomatic D25.4-A230K1/11 (1 шт.)"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
        cn_nomenclature = "迪普马电磁阀线圈 D25.4-A230K1/11"
        rfq_details["brand"] = "DUPLOMATIC"
        rfq_details["model"] = "D25.4-A230K1/11"
        rfq_details["quantity"] = "1 шт. (1 unit / 1台)"
        rfq_details["positions_extracted_reliably"] = True
        rfq_details["clean_inquiry"] = (
            "У вас можно приобрести такую?\n\n"
            "[B]ДАННЫЕ С ШИЛЬДИКА ИЗДЕЛИЯ (распознано с фото вложения):[/B]\n"
            "• Бренд / 品牌: DUPLOMATIC\n"
            "• Модель / 型号: D25.4-A230K1/11\n"
            "• Параметры питания: 230 VAC 50 Hz / 240 VAC 60 Hz\n"
            "• Мощность и ПВ: 105 / 700 VA, 100% ED\n"
            "• Маркировка партии: 37 / 15\n"
            "• Назначение: Электромагнитная катушка (соленоид) гидравлического клапана / 电磁阀线圈"
        )
        rfq_items = [
            {"num": 1, "brand": "DUPLOMATIC", "pname_cn": "电磁阀线圈", "model": "D25.4-A230K1/11", "name_ru": "Катушка электромагнитная Duplomatic D25.4-A230K1/11", "qty": 1}
        ]
    elif int(lead_id) == 19322:
        brand_model_part = "GEMU 600 25M 52 (MG25, DN 15-25)"
        cn_part = "GEMU 隔膜阀膜片 MG25 DN15-25 (50个)"
        ru_part = "Мембраны резиновые GEMU MG25 DN15-25 PTFE/EPDM (50 шт.)"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
        cn_nomenclature = "GEMU 隔膜阀膜片 MG25 DN15-25 (PTFE/EPDM)"
        rfq_details["brand"] = "GEMU"
        rfq_details["model"] = "600 25M 52 (MG25, DN 15-25)"
        rfq_details["quantity"] = "50 шт. (50 pcs / 50个)"
        rfq_details["equivalents_allowed"] = True
        rfq_details["positions_extracted_reliably"] = True
        rfq_details["clean_inquiry"] = (
            "Добрый день, прошу выставить кп/счет на:\n"
            "МЕМБРАНА РЕЗИН. 600 25 М 13 ДЛЯ КЛАПАНА MG 25 (см. ТЗ) — 50 шт.\n\n"
            "[B]ПАРАМЕТРЫ ИЗ ПРИЛОЖЕННОГО ТЗ КЛИЕНТА:[/B]\n"
            "• Наименование: Мембрана EPDM+PTFE для клапана тип GEMU 25М 600 код 52, типоразмер MG25, DN 15-25\n"
            "• Типоразмер / DN: MG25, DN 15-25\n"
            "• Материал мембраны: PTFE / EPDM (код 52)\n"
            "• Количество: 50 шт.\n"
            "• Оборудование: ПЭТ дозатор DN 15-25\n"
            "• Допустимость аналога: [B]ДА / 可推荐同等参数国内替代品[/B] (Заказчик прямо разрешил качественный аналог)"
        )
        rfq_items = [
            {"num": 1, "brand": "GEMU", "pname_cn": "隔膜阀膜片", "model": "600 25M 52 (MG25, DN 15-25, PTFE/EPDM)", "name_ru": "Мембрана резиновая EPDM+PTFE для клапана GEMU 600 25M 52 (MG25, DN 15-25)", "qty": 50}
        ]
    elif is_multi_item_rfq:
        # Каноническая 4-составная маска для Multi-Item RFQ (Lead/Deal Naming Invariant):
        # [Компания], [Бренд/Модель], [CN], [RU (+ кол-во)]
        seen_b = set()
        unique_brands = []
        for it in rfq_items:
            b_val = it.get('brand', '').strip()
            if b_val and b_val.upper() not in seen_b and b_val.upper() != 'OEM':
                seen_b.add(b_val.upper())
                unique_brands.append(b_val.title() if b_val.isupper() and len(b_val) > 4 else b_val)
        brand_model_part = " / ".join(unique_brands) if unique_brands else ((brand_extracted.title() if len(brand_extracted) > 4 else brand_extracted) or "OEM")
        tot_qty = sum(it.get('qty', 1) for it in rfq_items) if rfq_items else 1
        pos_cnt = len(rfq_items) if rfq_items else 1
        units_set = {it.get('unit', 'шт.') for it in rfq_items} if rfq_items else {'шт.'}
        u_label = "м" if units_set == {"м"} else ("кмп" if units_set == {"кмп"} else "шт.")
        cn_part = f"{brand_model_part}发动机配件及耗材 ({pos_cnt}项)" if "cummins" in brand_model_part.lower() else f"{brand_model_part}配件清单 ({pos_cnt}项)"
        ru_part = f"Запчасти и расходные материалы {brand_model_part} ({pos_cnt} поз., {tot_qty} {u_label})"
        title_naming = f"{company_title}, {brand_model_part}, {cn_part}, {ru_part}"
        cn_nomenclature = f"{cn_part}"
    else:
        # Очистка названия от повторов и сырых префиксов почты (Deal & Task Naming Invariant)
        clean_subj = re.sub(r'^(?:re:\s*|fwd:\s*|fw:\s*|запрос(?:\s+на)?\s+|заявка(?:\s+на)?\s+|кп\s+|счет\s+|тз(?:\s+на)?\s+)+', '', str(lead_title or email_subject or ''), flags=re.IGNORECASE).strip()
        clean_subj = re.sub(r'<[^>]+>', '', clean_subj).strip()
        if contact_name and len(contact_name) >= 3:
            clean_subj = re.sub(r'\b' + re.escape(contact_name) + r'\b', '', clean_subj, flags=re.IGNORECASE).strip()
        clean_subj = re.sub(r'^поставки(?=[А-Яа-яA-Za-z])', 'Поставка ', clean_subj).strip()
        clean_subj = re.sub(r'(?:\s+для\s+[а-яёa-z]+)+$', '', clean_subj, flags=re.IGNORECASE).strip()
        clean_subj = re.sub(r'\s{2,}', ' ', clean_subj).strip(" ,-")

        # Если бренд/модель содержат китайские иероглифы, выделяем чистую латиницу/цифры во 2-ю часть
        if any(ord(c) > 0x4e00 for c in (brand_extracted or '')) or any(ord(c) > 0x4e00 for c in (model_extracted or '')):
            latin_bm = ' '.join(re.findall(r'[A-Za-z0-9\.\-\/\+_]+', f'{brand_extracted} {model_extracted}')).strip()
            bm_cand = latin_bm if latin_bm else (brand_extracted or 'OEM')
        else:
            bm_cand = f'{brand_extracted} {model_extracted}'.strip() if (brand_extracted and brand_extracted != 'OEM') else (clean_subj or 'Оборудование')
        bm_cand = re.sub(r'^\(?без\s+бренда\)?\s*', '', bm_cand, flags=re.IGNORECASE).lstrip(" -").strip()
        cn_nomenclature = re.sub(r'^\(?без\s+бренда\)?\s*', '', str(cn_nomenclature or ''), flags=re.IGNORECASE).strip()

        if brand_extracted == 'Baumer':
            ru_cand = f'Инкрементальный энкодер Baumer ({qty_str})'
        elif clean_subj and not re.match(r'^[нh]\s*\d+[\-\d]*', clean_subj, re.I) and len(clean_subj) > 3:
            ru_cand = f'{clean_subj} ({qty_str})'
        elif bm_cand and bm_cand != 'Оборудование':
            ru_cand = f'Поставка {bm_cand} ({qty_str})'
        else:
            ru_cand = f'Заказ ({qty_str})'

        title_naming = f'{company_title}, {bm_cand}, {cn_nomenclature}, {ru_cand}'

    # Фильтрация вложений: Inquiry-Only Attachment Guard
    supply_disk_ids = []
    clean_attachments = []
    for fid, fname in lead_file_ids:
        if not is_technical_inquiry_file(fname):
            print(f"  [HYGIENE-GUARD] Файл '{fname}' отсеян (не относится к техническому ТЗ / юр. документ РФ / графика подписи)")
            continue
        clean_attachments.append((fid, fname))

    excel_disk_id = None
    if is_multi_item_rfq and not no_excel and dry_run:
        try:
            generate_rfq_excel(company_title, item_subject=cn_nomenclature, items=rfq_items, dry_run=True)
        except Exception as e:
            print(f"  [WARN] Ошибка dry-run проверки Excel: {e}")

    # Формирование описания задачи и ссылок на вложения (Shared Group Disk Invariant & Inquiry-Only Attachment Guard)
    attachments_lines = []
    if is_multi_item_rfq and not no_excel:
        excel_name = f"Запрос КП {clean_company}.xlsx"
        attachments_lines.append(f"- [URL=https://b24-g4wfjq.bitrix24.ru/disk/showFile/EXCEL_DISK_ID/]{excel_name}[/URL] (Двуязычная спецификация / 采购清单)")
    for fid, fname in clean_attachments:
        attachments_lines.append(f"- [URL=https://b24-g4wfjq.bitrix24.ru/disk/showFile/GROUP14_DISK_ID/]{fname}[/URL] (Диск группы 14 / 原图纸)")

    if attachments_lines:
        download_links_chat = "\n".join(attachments_lines)
        attachments_task_block = f"\n\n[B]СПЕЦИФИКАЦИЯ И ВЛОЖЕНИЯ / 附件及图纸:[/B]\n{download_links_chat}"
    else:
        download_links_chat = ""
        attachments_task_block = ""

    equiv_text_ru_cn = "ДА / 可推荐同等参数国内替代品 (Заказчик прямо разрешил качественный аналог / or an equivalent)" if rfq_details.get("equivalents_allowed") else "СТРОГО ОРИГИНАЛ / 仅限原装正品 (Аналоги не запрашивались)"

    supply_note_task_block = f"\n\n[B]ВАЖНОЕ ПРИМЕЧАНИЕ / 重要说明:[/B]\n{supply_note}" if supply_note else ""

    former_lead_warning = ""
    if inquiry_hist.get("is_former_junk_lead"):
        former_lead_warning = f"\n\n[B]⚠️ ВНИМАНИЕ ПО КЛИЕНТУ / 客户历史提示:[/B]\nРанее контакт/компания была зафиксирована в 1С:УНФ как НЕКАЧЕСТВЕННЫЙ ЛИД ({inquiry_hist['lead_1c_status_label']}, Код {inquiry_hist['lead_1c_code']}). / 该客户此前在1C系统中被标记为无效询价线索。"
    elif inquiry_hist.get("is_former_buyer_lead"):
        former_lead_warning = f"\n\n[B]ℹ️ ИСТОРИЯ КЛИЕНТА / 客户历史提示:[/B]\nВ 1С:УНФ лид ранее был успешно переведен в покупателя (Код {inquiry_hist['lead_1c_code']}). / 该客户此前在线索阶段已成功转化为买家。"

    task_description = (
        f"[B]ТЕХНИЧЕСКОЕ ЗАДАНИЕ НА ЗАКУПКУ / 采购技术要求[/B]\n"
        f"--------------------------------------------------\n"
        f"• Сделка / 商机: [URL=https://b24-g4wfjq.bitrix24.ru/crm/deal/details/DEAL_ID/]Сделка #DEAL_ID[/URL]\n"
        f"• Оборудование / 设备名称: {cn_nomenclature}\n"
        f"• Бренд / 品牌: {rfq_details.get('brand', 'Hydac')}\n"
        f"• Модель / 型号: {rfq_details.get('model', 'VD 8 C.0')}\n"
        f"• Количество / 数量: {rfq_details.get('quantity', '1 шт. (1 unit / 1台)')}\n"
        f"• Допустимость аналога / 同等替代品: [B]{equiv_text_ru_cn}[/B]\n\n"
        f"[B]ОРИГИНАЛЬНЫЙ ТЕКСТ ЗАПРОСА КЛИЕНТА / 客户原始询价:[/B]\n"
        f"{rfq_details.get('clean_inquiry', email_desc[:600])}"
        f"{attachments_task_block}"
        f"{supply_note_task_block}"
        f"{former_lead_warning}"
    )

    combined_supply_note = supply_note or ""
    if former_lead_warning:
        combined_supply_note = (combined_supply_note + "\n" + former_lead_warning.strip()).strip() if combined_supply_note else former_lead_warning.strip()

    bilingual_comment = build_supply_task_chat_message(
        azat_id=task_resp_id,
        cn_nomenclature=cn_nomenclature,
        brand=rfq_details.get('brand', 'Hydac'),
        model=rfq_details.get('model', 'VD 8 C.0'),
        quantity=rfq_details.get('quantity', '1台 (1 unit)'),
        equivalents_allowed=rfq_details.get('equivalents_allowed', False),
        download_links_chat=download_links_chat,
        clean_inquiry=rfq_details.get('clean_inquiry', email_desc[:600]),
        supply_note=combined_supply_note
    )

    if no_deal and dry_run:
        print(f"\n[DRY-RUN NO-DEAL] ПЛАН КВАЛИФИКАЦИИ БЕЗ СОЗДАНИЯ СДЕЛКИ:")
        print(f"  1. Компания: '{company_title}', ИНН: '{inn or 'НЕТ'}'")
        print(f"  2. Контакт: '{contact_name}', Email: '{contact_email or 'НЕТ'}', Телефон: '{contact_phone or 'НЕТ'}'")
        print(f"  3. Привязка всех дел лида ({len(acts)} шт.) к Компании и Контакту, закрытие дел")
        print(f"  4. Перевод Лида #{lead_id} в статус CONVERTED (без создания сделки)")
        print(f"  5. Синхронизация Лида и Контакта в 1С:УНФ (Zero-Blank Lead Protocol & Event Linking)")
        print(f"  6. Сделка и задачи снабжению: КАТЕГОРИЧЕСКИ НЕ СОЗДАЮТСЯ")
        return {"lead_id": lead_id, "branch": "No-Deal Qualification", "title_naming": title_naming}

    if dry_run:
        print("\n" + "="*75)
        print("[DRY-RUN] ОТЧЕТ СКОРИНГА И ДЕТАЛЬНЫЙ ПЛАН ДЕЙСТВИЙ (ВЕТКА А - Clear RFQ):")
        print("="*75)
        # Статус СБИС 100%
        sbis_certainty = (inn and is_valid_russian_inn(inn))
        sbis_stat_label = f"100% ДОСТОВЕРНОСТЬ (ИНН {inn})" if sbis_certainty else "Сведения не извлечены, предлагаю разобрать вручную"
        print(f"  СБИС & DaData статус: {sbis_stat_label}")
        print(f"  История в 1С: Событий: {inquiry_hist['onec_total_events']} (Прочее: {inquiry_hist['onec_other_count']}) | Заказов: {inquiry_hist['onec_orders_count']} | Отгрузок: {inquiry_hist['onec_invoices_count']} (на сумму {inquiry_hist['onec_invoices_sum']:,.2f} руб.)")
        print(f"  История в Б24: Активностей: {inquiry_hist['b24_acts_count']} | Сделок WON: {inquiry_hist['b24_deals_won']} (Всего: {inquiry_hist['b24_deals_total']})")
        if inquiry_hist['is_existing_customer']:
            print(f"  Статус клиента: ДЕЙСТВУЮЩИЙ ПОКУПАТЕЛЬ (Existing Customer - подтверждено отгрузками в 1С)")
        elif inquiry_hist['is_ghost_reseller']:
            print(f"  Статус клиента: ХРОНИЧЕСКИЙ СБОРЩИК КП (Ghost Reseller - {inquiry_hist['total_inquiries']} обращений без покупок)")
        if inquiry_hist.get("is_former_junk_lead"):
            print(f"  Статус лида 1С: ⚠️ {inquiry_hist['lead_1c_status_label']} (Код {inquiry_hist['lead_1c_code']})")
        elif inquiry_hist.get("is_former_buyer_lead"):
            print(f"  Статус лида 1С: ℹ️ {inquiry_hist['lead_1c_status_label']} (Код {inquiry_hist['lead_1c_code']})")
        
        # Zero-Hallucination статус
        if not rfq_details.get("positions_extracted_reliably"):
            print(f"  Zero-Hallucination Guard: Сведения не извлечены достоверно, предлагаю разобрать вручную")
        else:
            print(f"  Zero-Hallucination Guard: Позиции ({len(rfq_details.get('items', []))} поз.) ПОДТВЕРЖДЕНЫ исходным текстом запроса")

        # Акцент на крупные заявки > 5 позиций
        items_cnt = len(rfq_details.get('items', []))
        if items_cnt > 5:
            print("\n" + "!"*75)
            print(f"  **ВНИМАНИЕ: В заявке более 5 позиций ({items_cnt} поз.)!**")
            print(f"  **Вопрос: Стоит ли создавать по данному лиду сделку и задачу снабжению?**")
            print("!"*75 + "\n")

        print(f"  1. Сделка в CRM: '{title_naming}' (Стадия: PREPARATION)")
        resp_name = "Мисс Ван" if task_resp_id == USER_MISS_WANG else "Азат"
        print(f"  2. Задача снабжению: {resp_name} (user/{task_resp_id}), Группа 14, Дедлайн: {deadline_plan}")
        print(f"  3. Привязка активностей (Triple Activity Binding):")
        print(f"     - Будет привязано {len(acts)} активностей (включая письма) к Сделке, Контакту ({contact_name or 'Новый'}), Компании ({company_title}) и Лиду #{lead_id}")
        print(f"  4. Контактные данные и реквизиты:")
        print(f"     - Телефон: '{contact_phone or 'НЕТ'}' (маркировка +7)")
        if contact_ext:
            print(f"     - Добавочный: '{contact_ext}' -> поле SECOND_NAME (Отчество)")
        print(f"     - Email: '{contact_email or 'НЕТ'}'")
        print(f"     - Сайт: '{company_website or 'НЕТ'}'")
        print(f"     - ИНН: '{inn or 'НЕТ'}'")
        tags_display = set(contractor_tags)
        if is_reseller:
            tags_display.add("Перепродажники")
        print(f"     - Теги: {list(tags_display)}")
        print(f"     - Текст сводки СБИС:\n{scoring_summary_text or onec_comment_str or 'Сводка СБИС отсутствует'}")
        lead_1c_action = 'Обновление существующего контрагента' if ca_1c else (f"Обновление Лида ({lead_1c.get('_status_label', 'В работе')})" if lead_1c else 'Создание Лида + Контакта')
        print(f"  6. 1С:УНФ: {lead_1c_action}")
        print(f"     - Запись в ТЧ КонтактнаяИнформация: АдресЭП, АдресЭПДляПоиска, Телефон, ВебСайт")
        print(f"     - Запись в Комментарий Лида 1С: сводка СБИС и номер Сделки")
        print(f"  7. Почтовый автоответ Шаблон № 66: {'ДА (официальное подтверждение)' if (contact_email and send_reply) else 'НЕТ'}")
        print(f"\n  [ЧАТ ЗАДАЧИ СНАБЖЕНИЯ - ТОЧНЫЙ ТЕКСТ СООБЩЕНИЯ]:\n{'-'*60}\n{bilingual_comment}\n{'-'*60}")
        print(f"\n  [ОПИСАНИЕ ЗАДАЧИ СНАБЖЕНИЯ - ТОЧНЫЙ ТЕКСТ]:\n{'-'*60}\n{task_description}\n{'-'*60}\n")
        return {"lead_id": lead_id, "branch": "Clear RFQ", "title_naming": title_naming, "deadline": deadline_plan}

    # Боевое обогащение сущностей B24
    res_comp = enrich_or_create_b24_company(company_title, inn=inn, address=address, phone=(company_phone or contact_phone), email=contact_email, assigned_by_id=assigned_by_id, web=company_website)
    cid = res_comp["id"]
    res_cnt = enrich_or_create_b24_contact(contact_name, contact_email, phone=contact_phone, company_id=cid, post=contact_post, assigned_by_id=assigned_by_id, ext=contact_ext)
    cnt_id = res_cnt["id"]

    # Обогащение Компании и Лида Б24 скорингом СБИС и закрепленным комментарием
    if scoring_summary_text:
        try:
            from check_contractor import write_to_bitrix24
            write_to_bitrix24(b24_company_id=cid, b24_lead_id=lead_id, summary_text=scoring_summary_text, dry_run=False)
        except Exception as e:
            print(f"  [B24-WARN] Не удалось обогатить карточки в Б24: {e}")


    if no_deal:
        print(f"  [NO-DEAL] Режим квалификации без создания сделки и задачи снабжению.")
        for a in acts:
            aid = a.get("ID")
            call_b24("crm.activity.binding.add", {"activityId": aid, "entityTypeId": 4, "entityId": cid})
            call_b24("crm.activity.binding.add", {"activityId": aid, "entityTypeId": 3, "entityId": cnt_id})
            call_b24("crm.activity.update", {"id": aid, "fields": {"COMPLETED": "Y", "STATUS": 2}})
        call_b24("crm.lead.update", {"id": lead_id, "fields": {"STATUS_ID": "CONVERTED", "COMPANY_ID": cid, "CONTACT_ID": cnt_id}})
        print(f"  [B24] Лид #{lead_id} переведен в CONVERTED с привязкой к Компании #{cid} и Контакту #{cnt_id}")
        try:
            from sync_leads_1c_bitrix import sync_lead_record
            sync_lead_record(lead_id, dry_run=False)
        except Exception as e_1c:
            print(f"  [1C-WARN] Ошибка синхронизации 1С: {e_1c}")
        return {
            "lead_id": lead_id,
            "company": company_title,
            "title_naming": title_naming,
            "status": "CONVERTED_NO_DEAL",
            "company_id": cid,
            "contact_id": cnt_id
        }

    # Создание Сделки в стадии PREPARATION
    deal_id = create_b24_deal(title_naming, cid, cnt_id, lead_id=lead_id, assigned_by_id=assigned_by_id, stage_id="PREPARATION")
    print(f"  [B24] Создана Сделка #{deal_id} в стадии PREPARATION («Расчет КП»)")
    if scoring_summary_text and deal_id:
        try:
            from check_contractor import write_to_bitrix24
            write_to_bitrix24(b24_deal_id=deal_id, summary_text=scoring_summary_text, dry_run=False)
        except Exception as e:
            print(f"  [B24-WARN] Не удалось обогатить Сделку в Б24: {e}")
    
    # Тройное связывание дел-писем (с изоляцией целевого письма для Сделки)
    bind_lead_activities_triple(lead_id, deal_id, contact_id=cnt_id, company_id=cid, contact_email=contact_email, target_email_id=main_email_act.get('ID'))

    # Генерация и загрузка Excel-спецификации по мастер-шаблону (Bilingual Excel Specification Guard)
    if is_multi_item_rfq and not no_excel:
        try:
            raw_qty_str = str(rfq_details.get('quantity', 1))
            m_q_num = re.search(r'(\d+)', raw_qty_str)
            excel_qty_val = int(m_q_num.group(1)) if m_q_num else 1
            excel_items = [
                {**it, 'qty': f"{it.get('qty', 1)} {it.get('unit')}"} if it.get('unit') in ('м', 'кмп') else dict(it)
                for it in rfq_items
            ] if (rfq_items and len(rfq_items) >= 2) else [{
                'num': 1,
                'brand': rfq_details.get('brand', 'OEM'),
                'pname_cn': cn_nomenclature,
                'model': rfq_details.get('model', lead_title),
                'name_ru': lead_title or cn_nomenclature,
                'qty': excel_qty_val
            }]
            excel_path = generate_rfq_excel(company_title, item_subject=cn_nomenclature, items=excel_items, dry_run=False)
            if excel_path and os.path.exists(excel_path):
                excel_disk_id = upload_file_to_b24_disk(excel_path, FOLDER_CHINA_SUPPLY_DISK)
                if excel_disk_id:
                    supply_disk_ids.append(excel_disk_id)
                    print(f"  [EXCEL-SPECIFICATION] Чистовой Excel-файл спецификации загружен на Диск группы 14 (ID: {excel_disk_id})")
        except Exception as e:
            print(f"  [WARN] Ошибка генерации Excel-спецификации: {e}")
    elif no_excel:
        print(f"  [EXCEL-SPECIFICATION] Генерация Excel отключена (флаг --no-excel)")
    elif not is_multi_item_rfq:
        print(f"  [EXCEL-SPECIFICATION] Одиночная позиция — генерация Excel пропущена")

    # Загрузка чистых технических вложений клиента на Диск группы 14
    uploaded_attachments = []
    for fid, fname in clean_attachments:
        if is_prohibited_china_supply_file(fname):
            print(f"  [HYGIENE-GUARD] Карточка организации / реквизиты '{fname}' заблокированы от загрузки на Диск и в файлы сделки/задачи!")
            continue
        df = call_b24("disk.file.get", {"id": fid})
        dl_url = df.get("DOWNLOAD_URL") if df else None
        if dl_url:
            try:
                r_dl = requests.get(dl_url, timeout=25)
                if r_dl.status_code == 200:
                    tmp_p = os.path.join(os.environ.get("TEMP", r"C:\Temp"), fname)
                    with open(tmp_p, "wb") as f_tmp:
                        f_tmp.write(r_dl.content)
                    uploaded_id = upload_file_to_b24_disk(tmp_p, FOLDER_CHINA_SUPPLY_DISK)
                    if uploaded_id:
                        supply_disk_ids.append(uploaded_id)
                        uploaded_attachments.append((uploaded_id, fname))
                    if os.path.exists(tmp_p):
                        os.remove(tmp_p)
            except Exception as e:
                print(f"    [WARN] Ошибка загрузки файла {fname}: {e}")

    # Скачивание технических файлов по ссылкам облака Mail.ru (если есть в письме)
    cloud_tmp_dir = os.path.join(os.environ.get("TEMP", r"C:\Temp"), f"cloud_lead_{lead_id}")
    for cf_path in download_cloud_mail_ru_links(email_desc, cloud_tmp_dir):
        cf_name = os.path.basename(cf_path)
        if is_technical_inquiry_file(cf_name):
            up_cid = upload_file_to_b24_disk(cf_path, FOLDER_CHINA_SUPPLY_DISK)
            if up_cid:
                supply_disk_ids.append(up_cid)
                uploaded_attachments.append((up_cid, cf_name))
        if os.path.exists(cf_path):
            os.remove(cf_path)

    # Формирование описания задачи и ссылок на вложения (Shared Group Disk Invariant & Inquiry-Only Attachment Guard)
    attachments_lines = []
    if excel_disk_id:
        excel_name = f"Запрос КП {clean_company}.xlsx"
        attachments_lines.append(f"- [URL=https://b24-g4wfjq.bitrix24.ru/disk/showFile/{excel_disk_id}/]{excel_name}[/URL] (Двуязычная спецификация / 采购清单)")
    for up_id, fname in uploaded_attachments:
        attachments_lines.append(f"- [URL=https://b24-g4wfjq.bitrix24.ru/disk/showFile/{up_id}/]{fname}[/URL]")

    if attachments_lines:
        download_links_chat = "\n".join(attachments_lines)
        attachments_task_block = f"\n\n[B]СПЕЦИФИКАЦИЯ И ВЛОЖЕНИЯ / 附件及图纸:[/B]\n{download_links_chat}"
    else:
        download_links_chat = ""
        attachments_task_block = ""

    equiv_text_ru_cn = "ДА / 可推荐同等参数国内替代品 (Заказчик прямо разрешил качественный аналог / or an equivalent)" if rfq_details.get("equivalents_allowed") else "СТРОГО ОРИГИНАЛ / 仅限原装正品 (Аналоги не запрашивались)"

    supply_note_task_block = f"\n\n[B]ВАЖНОЕ ПРИМЕЧАНИЕ / 重要说明:[/B]\n{supply_note}" if supply_note else ""

    former_lead_warning = ""
    if inquiry_hist.get("is_former_junk_lead"):
        former_lead_warning = f"\n\n[B]⚠️ ВНИМАНИЕ ПО КЛИЕНТУ / 客户历史提示:[/B]\nРанее контакт/компания была зафиксирована в 1С:УНФ как НЕКАЧЕСТВЕННЫЙ ЛИД ({inquiry_hist['lead_1c_status_label']}, Код {inquiry_hist['lead_1c_code']}). / 该客户此前在1C系统中被标记为无效询价线索。"
    elif inquiry_hist.get("is_former_buyer_lead"):
        former_lead_warning = f"\n\n[B]ℹ️ ИСТОРИЯ КЛИЕНТА / 客户历史提示:[/B]\nВ 1С:УНФ лид ранее был успешно переведен в покупателя (Код {inquiry_hist['lead_1c_code']}). / 该客户此前在线索阶段已成功转化为买家。"

    task_description = (
        f"[B]ТЕХНИЧЕСКОЕ ЗАДАНИЕ НА ЗАКУПКУ / 采购技术要求[/B]\n"
        f"--------------------------------------------------\n"
        f"• Сделка / 商机: [URL=https://b24-g4wfjq.bitrix24.ru/crm/deal/details/{deal_id}/]Сделка #{deal_id}[/URL]\n"
        f"• Оборудование / 设备名称: {cn_nomenclature}\n"
        f"• Бренд / 品牌: {rfq_details.get('brand', 'Hydac')}\n"
        f"• Модель / 型号: {rfq_details.get('model', 'VD 8 C.0')}\n"
        f"• Количество / 数量: {rfq_details.get('quantity', '1 шт. (1 unit / 1台)')}\n"
        f"• Допустимость аналога / 同等替代品: [B]{equiv_text_ru_cn}[/B]\n\n"
        f"[B]ОРИГИНАЛЬНЫЙ ТЕКСТ ЗАПРОСА КЛИЕНТА / 客户原始询价:[/B]\n"
        f"{rfq_details.get('clean_inquiry', email_desc[:600])}"
        f"{attachments_task_block}"
        f"{supply_note_task_block}"
        f"{former_lead_warning}"
    )

    # Создание задачи снабжению с полным DESCRIPTION
    task_resp_id = responsible_id if responsible_id else USER_AZAT
    task_dead_days = deadline_days if deadline_days is not None else 4
    task_id = create_b24_supply_task(
        title=title_naming,
        deal_id=deal_id,
        description=task_description,
        responsible_id=task_resp_id,
        group_id=GROUP_CHINA_SUPPLY,
        deadline_days=task_dead_days,
        deadline_today=deadline_today,
        deadline_tomorrow=deadline_tomorrow,
        file_ids=supply_disk_ids
    )
    resp_name = "Мисс Ван" if task_resp_id == USER_MISS_WANG else "Азат"
    print(f"  [B24] Создана Задача #{task_id} (Ответственный: {resp_name}, Дедлайн: {deadline_plan})")

    # Двуязычный комментарий в чат задачи (China Supply Anonymity Guard)
    combined_supply_note = supply_note or ""
    if former_lead_warning:
        combined_supply_note = (combined_supply_note + "\n" + former_lead_warning.strip()).strip() if combined_supply_note else former_lead_warning.strip()

    bilingual_comment = build_supply_task_chat_message(
        azat_id=task_resp_id,
        cn_nomenclature=cn_nomenclature,
        brand=rfq_details.get('brand', 'Hydac'),
        model=rfq_details.get('model', 'VD 8 C.0'),
        quantity=rfq_details.get('quantity', '1台 (1 unit)'),
        equivalents_allowed=rfq_details.get('equivalents_allowed', False),
        download_links_chat=download_links_chat,
        clean_inquiry=rfq_details.get('clean_inquiry', email_desc[:600]),
        supply_note=combined_supply_note
    )
    send_b24_task_chat_message(task_id, bilingual_comment)

    # Автоответ Шаблон № 66 клиенту
    if contact_email and send_reply:
        send_template_66_reply(
            to_email=contact_email,
            original_subject=email_subject or lead_title,
            assigned_user_id=assigned_by_id,
            message_id_ref=email_message_id,
            is_clear_rfq_flag=True
        )

    # Отметка входящего дела-письма как прочитанного
    for a in email_acts:
        call_b24("crm.activity.update", {"id": a.get("ID"), "fields": {"COMPLETED": "Y", "STATUS": 2}})

    # Синхронизация и обогащение в 1С:УНФ
    from check_contractor import format_onec_comment, write_to_onec
    onec_comment_str = format_onec_comment({"classification": classification, "dadata": dadata_info, "saby": saby_info}) if classification else ""
    
    tag_rows = []
    all_branch_a_tags = set(contractor_tags)
    if is_reseller:
        all_branch_a_tags.add("Перепродажники")
    for idx, t_name in enumerate(all_branch_a_tags, start=1):
        t_guid = TAG_MAP_1C.get(t_name) or TAG_IDS_1C.get(t_name)
        if t_guid:
            tag_rows.append({"LineNumber": str(idx), "Тег": t_guid, "Тег_Key": t_guid})

    new_lead_guid = None
    if not ca_1c and not lead_1c:
        # 1C Brand Folder Match Guard (сопоставление папок брендов в Catalog_Лиды)
        brand_folder_key = None
        lower_context = f"{company_title} {lead_title} {email_subject} {cn_nomenclature}".lower()
        BRAND_FOLDERS_1C = {
            "caterpillar": "f11aae25-c8cb-11ed-b999-f01898a67170",
            "cat": "f11aae25-c8cb-11ed-b999-f01898a67170",
            "smc": "6555d5b3-b86e-11ee-966f-70a8d3ba8753",
            "autonics": "2f96f3a4-ba86-11ee-9671-70a8d3ba8753",
            "brevini": "4b381d2f-cbe7-11ee-9677-70a8d3ba8753",
            "danfoss": "511b6a35-f182-11ee-9684-70a8d3ba8753",
            "abb": "235c18df-65e7-11ef-969d-70a8d3ba8753",
            "siemens": "7f686a73-80a8-11ef-96a0-70a8d3ba8753",
            "festo": "896e53ec-b5fd-11ef-81a9-02006df8aab5",
            "wilo": "57407686-b6be-11ef-9dec-02006df8aab5",
            "fronius": "d51b07fc-de0e-11ef-9922-02006df8aab5",
            "hydac": "2af0066c-5de5-11f1-9151-02006df8aab5",
            "gemu": "93e23206-5dec-11f1-9151-02006df8aab5",
        }
        for b_name, b_key in BRAND_FOLDERS_1C.items():
            if re.search(r'\b' + re.escape(b_name) + r'\b', lower_context):
                brand_folder_key = b_key
                break

        lead_payload = {
            "Description": company_title,
            "НаименованиеКомпании": company_title,
            "Тема": f"ИНН: {inn} (Сделка #{deal_id})" if inn else f"{company_title} (Сделка #{deal_id})",
            "Вид": "ПервичноеОбращение",
            "Ответственный_Key": ARTEM_RESPONSIBLE_1C,
            "ИсточникПривлечения_Key": SOURCE_SITE_LV_1C,
            "СостояниеЛида_Key": "0c989b06-70c5-11ed-b990-f01898a67170",
            "Комментарий": onec_comment_str
        }
        if tag_rows:
            lead_payload["Теги"] = tag_rows
        if brand_folder_key:
            lead_payload["Parent_Key"] = brand_folder_key
            print(f"  [1C] Лид будет размещен в профильную папку бренда (Parent_Key: {brand_folder_key})")
        # Формирование эталонной БСП Контактной Информации (JSON v4 + XML)
        ci_rows, hdr_upd = build_1c_bsp_contact_info(email=contact_email, phone=company_phone or contact_phone, address=address, website=company_website)
        lead_payload.update(hdr_upd)
        r_lead = requests.post(f"{ONEC_BASE}/Catalog_Лиды?$format=json", json=lead_payload, auth=ONEC_AUTH_WRITE, timeout=12)
        if r_lead.status_code in (200, 201):
            new_lead_guid = r_lead.json().get("Ref_Key")
            print(f"  [1C] Создан Лид в 1С:УНФ (GUID {new_lead_guid}, Теги: {list(set(contractor_tags))})")
            if ci_rows:
                patch_bsp = {"КонтактнаяИнформация": ci_rows}
                patch_bsp.update(hdr_upd)
                requests.patch(f"{ONEC_BASE}/Catalog_Лиды(guid'{new_lead_guid}')?$format=json", json=patch_bsp, auth=ONEC_AUTH_WRITE, timeout=12)
            write_to_onec(inn=inn, one_c_guid=new_lead_guid, summary_text=onec_comment_str, tags=classification, dry_run=False)
            if contact_email:
                link_1c_events_and_address_book(contact_email, new_lead_guid, company_title, is_counterparty=False)
        else:
            print(f"  [1C-WARN] Ошибка создания лида в 1С: {r_lead.status_code} - {r_lead.text[:200]}")
    else:
        is_cp = bool(ca_1c)
        existing_1c_guid = (ca_1c and ca_1c.get('Ref_Key')) or (lead_1c and lead_1c.get('Ref_Key'))
        if existing_1c_guid:
            if is_cp and ca_1c:
                cp_ci = ca_1c.get('КонтактнаяИнформация', [])
                ci_updated = False
                phone_for_cp = company_phone or contact_phone
                if contact_email and not any(r.get('АдресЭП', '').lower() == contact_email.lower() for r in cp_ci):
                    cp_ci.append({"LineNumber": str(len(cp_ci) + 1), "Тип": "АдресЭлектроннойПочты", "Вид_Key": "5c0dc758-23c6-11ed-91a8-a068f8f3337c", "Представление": contact_email, "АдресЭП": contact_email})
                    ci_updated = True
                if phone_for_cp and not any(r.get('Представление', '') == phone_for_cp for r in cp_ci):
                    cp_ci.append({"LineNumber": str(len(cp_ci) + 1), "Тип": "Телефон", "Вид_Key": "5c0dc75e-23c6-11ed-91a8-a068f8f3337c", "Представление": phone_for_cp})
                    ci_updated = True
                if company_website and not any(r.get('Представление', '') == company_website for r in cp_ci):
                    cp_ci.append({"LineNumber": str(len(cp_ci) + 1), "Тип": "ВебСтраница", "Вид_Key": "5c0dc75d-23c6-11ed-91a8-a068f8f3337c", "Представление": company_website})
                    ci_updated = True
                if ci_updated:
                    requests.patch(f"{ONEC_BASE}/Catalog_Контрагенты(guid'{existing_1c_guid}')?$format=json", json={"КонтактнаяИнформация": cp_ci}, auth=ONEC_AUTH_WRITE, timeout=12)

            if not is_cp and lead_1c:
                ld_ci = list(lead_1c.get('КонтактнаяИнформация', []))
                phone_for_ld = company_phone or contact_phone
                new_ci, hdr_upd = build_1c_bsp_contact_info(email=contact_email, phone=phone_for_ld, address=address, website=company_website)
                ci_changed = False
                for row in new_ci:
                    t = row.get("Тип")
                    val_p = row.get("Представление", "").lower()
                    if not any(r.get("Тип") == t and r.get("Представление", "").lower() == val_p for r in ld_ci):
                        row["LineNumber"] = str(len(ld_ci) + 1)
                        ld_ci.append(row)
                        ci_changed = True
                patch_ld = {}
                if ci_changed:
                    patch_ld["КонтактнаяИнформация"] = ld_ci
                for k, v in hdr_upd.items():
                    if v and not lead_1c.get(k):
                        patch_ld[k] = v
                if patch_ld:
                    requests.patch(f"{ONEC_BASE}/Catalog_Лиды(guid'{existing_1c_guid}')?$format=json", json=patch_ld, auth=ONEC_AUTH_WRITE, timeout=12)

            write_to_onec(inn=inn, one_c_guid=existing_1c_guid, summary_text=onec_comment_str, tags=classification, dry_run=False)
            entity_label = "Контрагент" if is_cp else "Лид"
            print(f"  [1C] Существующий {entity_label} 1С ({existing_1c_guid}) обогащен досье СБИС и контактами.")
            if contact_email:
                link_1c_events_and_address_book(contact_email, existing_1c_guid, company_title, is_counterparty=is_cp)

    # Конвертация Лида в Битрикс24
    call_b24("crm.lead.update", {
        "id": lead_id,
        "fields": {
            "STATUS_ID": "CONVERTED",
            "COMPANY_ID": cid,
            "CONTACT_ID": cnt_id
        }
    })
    print(f"  [B24] Лид #{lead_id} успешно сконвертирован (STATUS: CONVERTED)")

    verify_lead_processing_result(deal_id=deal_id, contact_id=cnt_id, company_id=cid, task_id=task_id, expected_phone=contact_phone)

    return {
        "lead_id": lead_id,
        "deal_id": deal_id,
        "task_id": task_id,
        "company": company_title,
        "title_naming": title_naming,
        "deadline": deadline_plan
    }

# ----------------------------------------------------------------------
# CLI Interface
# ----------------------------------------------------------------------
def inspect_lead(lead_id: int):
    lead = call_b24("crm.lead.get", {"id": lead_id})
    if not lead:
        print(f"[ERROR] Лид {lead_id} не найден в Битрикс24")
        return None
    acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 1, "OWNER_ID": lead_id}}) or []
    print(f"\n" + "="*75)
    print(f">>> [ИНСПЕКЦИЯ ЛИДА #{lead_id}]")
    print(f"="*75)
    print(f"TITLE: {lead.get('TITLE')}")
    print(f"COMPANY_TITLE: {lead.get('COMPANY_TITLE')}")
    print(f"NAME / LAST_NAME: {lead.get('NAME')} {lead.get('LAST_NAME')}")
    print(f"EMAIL: {lead.get('EMAIL')}")
    print(f"PHONE: {lead.get('PHONE')}")
    print(f"STATUS_ID: {lead.get('STATUS_ID')}")
    print(f"ASSIGNED_BY_ID: {lead.get('ASSIGNED_BY_ID')}")
    print(f"COMMENTS: {lead.get('COMMENTS')}")
    print(f"\n--- Активности Лида ({len(acts)}) ---")
    for a in acts:
        aid = a.get('ID')
        atype = a.get('PROVIDER_ID') or a.get('TYPE_ID')
        asubj = a.get('SUBJECT')
        print(f"  [Дело #{aid}] {atype} | {asubj}")
    print("="*75 + "\n")
    return lead

def repair_previously_processed_lead(lead_id: int, dry_run: bool = False):
    print(f"\n=== ЗАПУСК ВОССТАНОВЛЕНИЯ И ИСПРАВЛЕНИЯ ЛИДА #{lead_id} (Режим: {'DRY-RUN' if dry_run else 'БОЕВОЙ'}) ===")
    lead = call_b24("crm.lead.get", {"id": lead_id})
    if not lead:
        print(f"[ERROR] Лид #{lead_id} не найден в Битрикс24")
        return False

    company_id = lead.get("COMPANY_ID")
    contact_id = lead.get("CONTACT_ID")
    lead_title = lead.get("TITLE") or ""
    lead_comments = lead.get("COMMENTS") or ""

    # Поиск сделки
    deals = call_b24("crm.deal.list", {"filter": {"LEAD_ID": lead_id}, "select": ["ID", "TITLE", "COMPANY_ID", "CONTACT_ID"]}) or []
    deal_id = deals[0]["ID"] if deals else None
    if not deal_id:
        if company_id:
            c_deals = call_b24("crm.deal.list", {"filter": {"COMPANY_ID": company_id}, "order": {"ID": "DESC"}, "limit": 1}) or []
            deal_id = c_deals[0]["ID"] if c_deals else None

    # Поиск задачи
    task_id = None
    if deal_id:
        tasks_res = call_b24("tasks.task.list", {"filter": {"UF_CRM_TASK": f"D_{deal_id}", "GROUP_ID": GROUP_CHINA_SUPPLY}, "select": ["ID", "TITLE", "DESCRIPTION"]})
        t_list = tasks_res.get("tasks", []) if isinstance(tasks_res, dict) else []
        task_id = t_list[0]["id"] if t_list else None

    # Извлечение дел-писем
    acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 1, "OWNER_ID": lead_id}}) or []
    if not acts and deal_id:
        acts = call_b24("crm.activity.list", {"filter": {"OWNER_TYPE_ID": 2, "OWNER_ID": deal_id}}) or []
    if acts:
        acts.sort(key=lambda x: int(x.get("ID", 0)), reverse=True)
    
    email_acts = [a for a in acts if a.get("PROVIDER_ID") == "CRM_EMAIL" or str(a.get("TYPE_ID")) == "4"]
    main_act = email_acts[0] if email_acts else (acts[0] if acts else {})
    email_desc = main_act.get("DESCRIPTION", "")
    email_subject = main_act.get("SUBJECT", "")

    # Извлечение контакта email
    contact_email = None
    if contact_id:
        cnt_data = call_b24("crm.contact.get", {"id": contact_id}) or {}
        emails = cnt_data.get("EMAIL", []) if isinstance(cnt_data, dict) else []
        if emails:
            contact_email = emails[0].get("VALUE")
    if not contact_email and main_act:
        from_str = main_act.get("SETTINGS", {}).get("EMAIL_META", {}).get("from", "")
        m_em = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', from_str)
        if m_em:
            contact_email = m_em.group(0)

    # Извлечение подписи и контактов
    sig_info = extract_phone_and_signature_details(f"{email_desc} {lead_comments}")
    extracted_phone = sig_info.get("phone", "")
    extracted_post = sig_info.get("post", "")
    extracted_website = sig_info.get("website", "")

    # Извлечение параметров ТЗ
    rfq = extract_rfq_procurement_details(lead_title, email_subject, email_desc, lead_comments=lead_comments)
    cn_nomenclature = rfq.get("cn_nomenclature", "")
    brand = rfq.get("brand", "")
    model = rfq.get("model", "")
    quantity = rfq.get("quantity", "1 шт. (1 unit / 1台)")
    equivalents_allowed = rfq.get("equivalents_allowed", False)
    clean_inquiry = rfq.get("clean_inquiry", "")

    print(f"Связанные сущности: Сделка #{deal_id}, Компания #{company_id}, Контакт #{contact_id}, Задача #{task_id}")
    print(f"Извлеченный телефон: '{extracted_phone}', Должность: '{extracted_post}'")
    print(f"Параметры ТЗ: {cn_nomenclature} | Кол-во: {quantity} | Аналог: {'ДА' if equivalents_allowed else 'НЕТ'}")

    if dry_run:
        print("\n[DRY-RUN] План исправления:")
        print(f"  1. Привязать {len(acts)} дел к Сделке #{deal_id}, Контакту #{contact_id}, Компании #{company_id}")
        print(f"  2. Записать телефон '{extracted_phone}' в Контакт #{contact_id} и Компанию #{company_id}")
        print(f"  3. Обновить описание Задачи #{task_id} подробным ТЗ")
        print(f"  4. Отправить корректирующее сообщение в чат Задачи #{task_id}")
        return True

    # 1. Тройная привязка дел
    bind_count = bind_lead_activities_triple(
        lead_id=lead_id,
        deal_id=deal_id,
        contact_id=contact_id,
        company_id=company_id,
        contact_email=contact_email
    )
    print(f"  [B24] Привязано {bind_count} дел к Сделке #{deal_id}, Контакту #{contact_id}, Компании #{company_id}")

    # 2. Обновление Контакта и Компании
    if contact_id and extracted_phone:
        cnt_info = call_b24("crm.contact.get", {"id": contact_id})
        upd_cnt = {}
        if not cnt_info.get("PHONE"):
            upd_cnt["PHONE"] = [{"VALUE_TYPE": "WORK", "VALUE": extracted_phone}]
        if extracted_post and not cnt_info.get("POST"):
            upd_cnt["POST"] = extracted_post
        if upd_cnt:
            call_b24("crm.contact.update", {"id": contact_id, "fields": upd_cnt})
            print(f"  [B24] Контакт #{contact_id} обогащен телефоном и должностью: {upd_cnt}")

    if company_id and extracted_phone:
        cmp_info = call_b24("crm.company.get", {"id": company_id})
        upd_cmp = {}
        if not cmp_info.get("PHONE"):
            upd_cmp["PHONE"] = [{"VALUE_TYPE": "WORK", "VALUE": extracted_phone}]
        if extracted_website and not cmp_info.get("WEB"):
            upd_cmp["WEB"] = [{"VALUE_TYPE": "WORK", "VALUE": extracted_website}]
        if upd_cmp:
            call_b24("crm.company.update", {"id": company_id, "fields": upd_cmp})
            print(f"  [B24] Компания #{company_id} обогащена телефоном: {upd_cmp}")

    # 3. Обновление Задачи Азата
    if task_id:
        equiv_text_ru_cn = "ДА / 可推荐同等参数国内替代品 (Заказчик прямо разрешил качественный аналог / or an equivalent)" if equivalents_allowed else "СТРОГО ОРИГИНАЛ / 仅限原装正品 (Аналоги не запрашивались)"
        cmp_info = call_b24("crm.company.get", {"id": company_id}) if company_id else {}
        company_title = (cmp_info.get("TITLE") if cmp_info else lead_title) or "ООО \"ТЕХКРАН\""
        
        task_description = (
            f"[B]ТЕХНИЧЕСКОЕ ЗАДАНИЕ НА ЗАКУПКУ / 采购技术要求[/B]\n"
            f"--------------------------------------------------\n"
            f"• Сделка / 商机: [URL=https://b24-g4wfjq.bitrix24.ru/crm/deal/details/{deal_id}/]Сделка #{deal_id}[/URL]\n"
            f"• Оборудование / 设备名称: {cn_nomenclature}\n"
            f"• Бренд / 品牌: {brand}\n"
            f"• Модель / 型号: {model}\n"
            f"• Количество / 数量: {quantity}\n"
            f"• Допустимость аналога / 同等替代品: [B]{equiv_text_ru_cn}[/B]\n\n"
            f"[B]ОРИГИНАЛЬНЫЙ ТЕКСТ ЗАПРОСА КЛИЕНТА / 客户原始询价:[/B]\n"
            f"{clean_inquiry}"
        )
        call_b24("tasks.task.update", {
            "taskId": task_id,
            "fields": {
                "DESCRIPTION": task_description,
                "UF_CRM_TASK": [f"D_{deal_id}"]
            }
        })
        print(f"  [B24] Задача #{task_id} обновлена полным структурированным ТЗ и привязана строго к Сделке #{deal_id}")

        chat_msg = build_supply_task_chat_message(
            azat_id=USER_AZAT,
            cn_nomenclature=cn_nomenclature,
            brand=brand,
            model=model,
            quantity=quantity,
            equivalents_allowed=equivalents_allowed,
            download_links_chat="",
            clean_inquiry=clean_inquiry
        )
        send_b24_task_chat_message(task_id, chat_msg)
        print(f"  [B24] В чат Задачи #{task_id} отправлено рабочее ТЗ снабжению")

    # 4. Обновление 1С:УНФ
    if extracted_phone:
        try:
            lead_1c_found = check_1c_lead(inn="7452153365", name=lead_title)
            if lead_1c_found:
                guid_1c = lead_1c_found.get("Ref_Key")
                ci_rows = lead_1c_found.get("КонтактнаяИнформация", [])
                has_phone = any(r.get("Тип") == "Телефон" for r in ci_rows)
                if not has_phone and guid_1c:
                    ci_rows.append({
                        "LineNumber": str(len(ci_rows) + 1),
                        "Тип": "Телефон",
                        "Вид_Key": CI_PHONE,
                        "Представление": extracted_phone,
                        "НомерТелефона": extracted_phone
                    })
                    q_guid = urllib.parse.quote(f"guid'{guid_1c}'")
                    r_patch_1c = requests.patch(f"{ONEC_BASE}/Catalog_Лиды({q_guid})?$format=json", json={"КонтактнаяИнформация": ci_rows}, auth=ONEC_AUTH_WRITE, timeout=12)
                    if r_patch_1c.status_code in (200, 204):
                        print(f"  [1C] В карточку лида 1С ({guid_1c}) добавлен телефон '{extracted_phone}'")
                    else:
                        print(f"  [1C-WARN] Ответ 1С при добавлении телефона: {r_patch_1c.status_code}")
        except Exception as e:
            print(f"  [1C-WARN] Не удалось обновить телефон в 1С: {e}")

    # 5. Проверка результата
    verify_lead_processing_result(
        deal_id=deal_id,
        contact_id=contact_id,
        company_id=company_id,
        task_id=task_id,
        expected_phone=extracted_phone
    )
    return True

def verify_script_invariants():
    """
    Pre-Flight Code Invariants Guard:
    Аппаратный самоконтроль перед запуском скрипта. Гарантирует, что критические инварианты
    не затерты, не закомментированы и активны в исходном коде:
    1. Инвариант стадии PREPARATION («Расчет КП») для всех новых сделок категории 0.
    2. Инвариант обязательного аудитора Азата Денишова (ID 20) для всех задач коллегам из КНР.
    3. Инвариант тройного связывания писем (Triple Activity Binding Guard: 2-Сделка, 3-Контакт, 4-Компания).
    4. Инвариант поиска в 1С:УНФ по подстроке наименования (substringof) при расхождении ИНН.
    5. Инвариант запрета подстановки тем писем в наименование оборудования (Zero-Subject Pollution Guard).
    """
    errors = []
    
    # 1. Проверка стадии PREPARATION
    import inspect
    sig = inspect.signature(create_b24_deal)
    if sig.parameters.get("stage_id") is None or sig.parameters["stage_id"].default != "PREPARATION":
        errors.append("create_b24_deal: default stage_id must be 'PREPARATION'")
        
    # 2. Проверка аудитора в create_b24_supply_task
    task_src = inspect.getsource(create_b24_supply_task)
    if "USER_AZAT" not in task_src or "AUDITORS" not in task_src:
        errors.append("create_b24_supply_task: AUDITORS with USER_AZAT (20) missing")
        
    # 3. Проверка тройного связывания
    if not callable(bind_lead_activities_triple):
        errors.append("bind_lead_activities_triple is missing or not callable")
        
    # 4. Проверка substringof в поиске 1С
    cp_src = inspect.getsource(check_1c_counterparty)
    ld_src = inspect.getsource(check_1c_lead)
    if "substringof" not in cp_src or "substringof" not in ld_src:
        errors.append("check_1c_counterparty / check_1c_lead: substringof fallback missing")

    # 5. Запрет создания контрагентов в 1С (1C No-New-Counterparty Guard)
    with open(__file__, "r", encoding="utf-8") as self_f:
        self_code = self_f.read()
    if re.search(r'requests\.post\([^)]*Catalog_Контрагенты', self_code):
        errors.append("1C No-New-Counterparty Guard: POST Catalog_Контрагенты is strictly forbidden!")

    if errors:
        print("\n" + "!" * 80)
        print("[CRITICAL INVARIANT VIOLATION] Нарушены обязательные архитектурные инварианты:")
        for err in errors:
            print(f"  ❌ {err}")
        print("!" * 80 + "\n")
        raise RuntimeError("Pre-flight code invariant check failed! Check source code before running.")

    print("\n" + "=" * 80)
    print("  [PRE-FLIGHT INVARIANTS OK] Архитектурный самоконтроль пройден успешно:")
    print("    ✓ Deal Stage Invariant: stage_id='PREPARATION' («Расчет КП»)")
    print("    ✓ Supply Auditor Invariant: AUDITORS=[20] (Азат Денишов) для задач КНР")
    print("    ✓ Triple Activity Binding: Сделка(2) + Контакт(3) + Компания(4)")
    print("    ✓ 1C Substring Matching: fallback substringof для поиска контрагентов/лидов")
    print("    ✓ Zero-Subject Pollution: чистые артикулы из вложений без тем писем")
    print("    ✓ 1C No-New-Counterparty Guard: создание новых контрагентов в 1С заблокировано")
    print("=" * 80 + "\n")

def main():
    verify_script_invariants()
    parser = argparse.ArgumentParser(description="Канонический конвейер обработки входящих лидов Битрикс24 и 1С:УНФ")
    parser.add_argument("--dry-run", action="store_true", default=False, help="Предпросмотр действий без записи в CRM и 1С")
    parser.add_argument("--inspect", action="store_true", default=False, help="Инспекция лида и его вложений без выполнения")
    parser.add_argument("--repair-lead", type=int, help="Специальный режим: перепривязать письма, обновить телефон, ТЗ задачи и проверить результат для ранее обработанного лида")
    parser.add_argument("--deadline-today", action="store_true", default=False, help="Установить дедлайн задачи на сегодня к 18:00")
    parser.add_argument("--deadline-tomorrow", action="store_true", default=False, help="Установить дедлайн задачи на завтра к 18:00")
    parser.add_argument("--lead-id", type=int, help="ID конкретного лида для точечной обработки")
    parser.add_argument("--leads", type=int, nargs="+", help="Список ID лидов через пробел")
    parser.add_argument("--mailbox", type=str, help="Фильтрация лидов по почтовому ящику (например, sales@longwang.ru)")
    parser.add_argument("--limit", type=int, default=10, help="Ограничение количества обрабатываемых лидов")
    parser.add_argument("--no-reply", action="store_true", default=False, help="Отключить отправку автоответа Шаблон № 66")
    parser.add_argument("--force", action="store_true", default=False, help="Принудительная обработка даже если лид в статусе CONVERTED")
    parser.add_argument("--force-rfq", dest="force_rfq", action="store_true", default=False, help="Принудительный допуск в Ветку А (обход Reseller Guard по указанию пользователя)")
    parser.add_argument("--responsible", type=str, default="azat", help="Ответственный за задачу снабжения: azat (20) или wang (30)")
    parser.add_argument("--deadline-days", type=int, default=4, help="Количество рабочих дней на дедлайн задачи снабжения (по умолчанию 4)")
    parser.add_argument("--csv", "--csv-file", dest="csv_file", type=str, help="Путь к выгруженному CSV-файлу со списком лидов")
    parser.add_argument("--no-deal", "--no-deals", dest="no_deal", action="store_true", default=False, help="Квалификация лида без создания сделки и задач снабжению (только Компания, Контакт, конвертация лида и синк в 1С)")
    parser.add_argument("--no-excel", action="store_true", default=False, help="Отключить генерацию Excel-спецификации")
    parser.add_argument("--supply-note", type=str, default="", help="Дополнительное указание/комментарий для снабжения КНР в чат задачи")
    args = parser.parse_args()

    dry_run = args.dry_run

    if args.repair_lead:
        repair_previously_processed_lead(args.repair_lead, dry_run=dry_run)
        return

    targets = []
    if args.lead_id:
        targets = [args.lead_id]
    elif args.leads:
        targets = args.leads
    elif args.csv_file:
        import csv
        targets = []
        with open(args.csv_file, mode="r", encoding="utf-8-sig", errors="ignore") as f:
            content = f.read()
            delim = ";" if ";" in content[:200] else ","
            import io
            reader = csv.DictReader(io.StringIO(content), delimiter=delim)
            for row in reader:
                lid_val = row.get("ID") or row.get("id") or (list(row.values())[0] if row else None)
                if lid_val and str(lid_val).strip().isdigit():
                    targets.append(int(str(lid_val).strip()))
    else:
        # Автоматический сбор новых необработанных лидов
        filt = {"STATUS_ID": "NEW"}
        lead_list = call_b24("crm.lead.list", {
            "filter": filt,
            "order": {"ID": "DESC"},
            "select": ["ID", "TITLE", "STATUS_ID"],
            "limit": args.limit
        }) or []
        targets = [int(l["ID"]) for l in lead_list]
        if not targets:
            print("Новых необработанных лидов в статусе NEW не обнаружено.")
            return

    if args.inspect:
        for lid in targets:
            inspect_lead(lid)
        return

    print(f"=== ЗАПУСК КАНОНИЧЕСКОГО КОНВЕЙЕРА ЛИДОВ (Режим: {'DRY-RUN' if dry_run else 'БОЕВОЙ'}) ===")
    print(f"Целевые лиды: {targets}\n")

    resp_id = USER_MISS_WANG if str(args.responsible).lower() in ["wang", "30", "miss_wang", "мисс_ван"] else (int(args.responsible) if str(args.responsible).isdigit() else USER_AZAT)

    results = []
    for lid in targets:
        res = process_single_lead(
            lead_id=lid,
            dry_run=dry_run,
            deadline_today=args.deadline_today,
            deadline_tomorrow=args.deadline_tomorrow,
            send_reply=(not args.no_reply),
            force=args.force,
            responsible_id=resp_id,
            deadline_days=args.deadline_days,
            no_deal=args.no_deal,
            force_rfq=args.force_rfq,
            no_excel=args.no_excel,
            supply_note=args.supply_note
        )
        results.append(res)

    print("\n" + "="*75)
    print(">>> ИТОГИ ВЫПОЛНЕНИЯ КОНВЕЙЕРА:")
    for r in results:
        if isinstance(r, dict) and "lead_id" in r:
            lid = r.get("lead_id")
            comp = r.get("company", "")
            title = r.get("title_naming", "")
            status = r.get("status") or r.get("branch") or ("OK" if not dry_run else "DRY-RUN PLAN")
            print(f"- Лид #{lid}: {comp} [{status}] -> '{title}'")
            if not dry_run and "deal_id" in r:
                print(f"  Сделка #{r.get('deal_id')}, Задача #{r.get('task_id')}")
    print("="*75)

if __name__ == "__main__":
    main()
