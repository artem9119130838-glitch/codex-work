import os
import sys
import re
import json
import html
import random
import datetime
from loguru import logger
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import EmailMessage, EmailMatchResult, ClientReactivationHistory
from app.services.hr_guard import HRGuard

COMMON_FIRST_NAMES = {
    # Мужские
    "александр", "алексей", "анатолий", "андрей", "антон", "арсений", "артем", "артём", "артур", 
    "богдан", "борис", "вадим", "валентин", "валерий", "василий", "виктор", "виталий", "владимир", 
    "владислав", "всеволод", "вячеслав", "георгий", "глеб", "григорий", "даниил", "данил", "данила", 
    "денис", "дмитрий", "евгений", "егор", "иван", "игорь", "илья", "кирилл", "константин", "лев", 
    "леонид", "максим", "матвей", "михаил", "никита", "николай", "олег", "павел", "петр", "пётр", 
    "роман", "руслан", "сергей", "станислав", "степан", "тарас", "тимофей", "тимур", "федор", "фёдор", 
    "эдуард", "юрий", "ярослав", "роял", "рушан", "рамиль", "марат", "рашид", "азат", "айдар", "айрат",
    # Женские
    "александра", "алена", "алёна", "алина", "алиса", "алла", "анастасия", "ангелина", "анна", "антонина", 
    "валентина", "валерия", "варвара", "василиса", "вера", "вероника", "виктория", "галина", "дарья", 
    "диана", "евгения", "екатерина", "елена", "елизавета", "жанна", "жанетта", "зинаида", "злата", 
    "инна", "ирина", "карина", "кира", "клавдия", "кристина", "ксения", "лариса", "лидия", "лилия", 
    "любовь", "людмила", "маргарита", "марина", "мария", "милана", "надежда", "наталья", "наталия", 
    "нина", "оксана", "олеся", "ольга", "полина", "раиса", "регина", "роза", "светлана", "снежана", 
    "софия", "софья", "тамара", "татьяна", "ульяна", "фаина", "эвелина", "элеонора", "элла", "эльвира", 
    "юлия", "яна", "айгуль", "алсу", "гульназ", "диляра", "зульфия", "лейла", "наиля", "рената", "альфия"
}

GENERIC_TITLES_AND_DEPTS = {
    "инженер", "мтс", "снабжение", "закупки", "логист", "логистика", "бухгалтер", "бухгалтерия",
    "директор", "руководитель", "начальник", "зам", "офис", "склад", "секретарь", "отдел",
    "приемная", "приёмная", "администратор", "специалист", "менеджер", "главный", "ведущий",
    "консультант", "мастер", "гендиректор", "коммерческий", "технический", "продажи", "заказ",
    "общий", "контакт", "компания", "клиент", "партнер", "партнёр", "коллега", "ооо", "зао", "пао", "ао", "ип"
}

SURNAME_ENDINGS = ('ов', 'ев', 'ин', 'их', 'ых', 'ова', 'ева', 'ина', 'ский', 'ская', 'цкий', 'цкая', 'ный', 'ная')

STOP_WORDS_GENERIC = {
    "наш", "ваш", "мой", "свой", "пока", "все", "всё", "это", "тут", "там", "как", "что",
    "где", "когда", "уважаемый", "уважаемая", "дорогие", "дорогой", "коллега", "коллеги",
    "партнеры", "друзья", "сауле", "анна", "азат", "директор", "менеджер",
    "руководитель", "отдел", "общий", "команда", "компания", "клиент"
}

OUR_STAFF_SIGNATURE_MARKERS = (
    "longwang", "лун-ван", "ци линь", "sales@longwang.ru", "509-1245",
    "петров артем", "артем петров", "артем прохоров"
)

EMAIL_LOCALPART_NAME_MAP = {
    "anastasia": "Анастасия", "oxyanastasia": "Анастасия",
    "dmitrii": "Дмитрий", "dmitriy": "Дмитрий", "dmitry": "Дмитрий",
    "sergey": "Сергей", "sergei": "Сергей",
    "aleksandr": "Александр", "alexander": "Александр", "alexandr": "Александр",
    "tatyana": "Татьяна", "tatiana": "Татьяна",
    "ekaterina": "Екатерина", "elena": "Елена", "olga": "Ольга",
    "natalya": "Наталья", "natalia": "Наталья", "irina": "Ирина",
    "svetlana": "Светлана", "marina": "Марина", "maria": "Мария",
    "yulia": "Юлия", "julia": "Юлия", "anna": "Анна",
    "andrey": "Андрей", "andrei": "Андрей", "alexei": "Алексей", "alexey": "Алексей",
    "vladimir": "Владимир", "evgeniy": "Евгений", "evgeny": "Евгений",
    "mikhail": "Михаил", "maxim": "Максим", "maksim": "Максим",
    "nikolay": "Николай", "nikolai": "Николай", "pavel": "Павел",
    "roman": "Роман", "denis": "Денис", "igor": "Игорь", "oleg": "Олег",
    "ivan": "Иван", "anton": "Антон", "artur": "Артур", "kirill": "Кирилл",
    "konstantin": "Константин", "vitaliy": "Виталий", "vitaly": "Виталий",
    "victor": "Виктор", "viktor": "Виктор", "yuri": "Юрий", "yuriy": "Юрий",
    "david": "Давид"
}

PUBLIC_EMAIL_DOMAINS = {
    "mail.ru", "inbox.ru", "bk.ru", "list.ru", "yandex.ru", "ya.ru",
    "gmail.com", "rambler.ru", "internet.ru", "ro.ru"
}

BOUNCE_MARKERS = [
    "undelivered mail", "delivery status notification", "failure notice",
    "mail delivery failed", "mailer-daemon", "returned to sender",
    "postmaster", "message not delivered", "550 ", "554 ", "адрес не существует",
    "не доставлено", "не удалось доставить"
]

AUTOREPLY_MARKERS = [
    "автоматический ответ", "автоответ", "out of office", "автоматическое уведомление",
    "в отпуске", "absence notice", "auto-reply", "autoreply", "автоматическое сообщение"
]

_HOMOGLYPH_TRANS = str.maketrans("ABCEHKMOPTXacekopx", "АВСЕНКМОРТХасекорх")

def _normalize_cyrillic_homoglyphs(word: str) -> str:
    """Normalizes accidental Latin lookalike characters inside Cyrillic words (e.g. 'Cергей' -> 'Сергей')."""
    if any('а' <= ch.lower() <= 'я' or ch.lower() == 'ё' for ch in word):
        return word.translate(_HOMOGLYPH_TRANS)
    return word

def extract_first_name(full_name: str) -> str:
    if not full_name:
        return ""
    
    parts = re.split(r'[\s,\.-]+', full_name.strip())
    cleaned_tokens = []
    for p in parts:
        p_clean = _normalize_cyrillic_homoglyphs(p.strip())
        if not p_clean or not p_clean.isalpha() or len(p_clean) <= 1:
            continue
        p_lower = p_clean.lower()
        if p_lower in GENERIC_TITLES_AND_DEPTS:
            continue
        if p_lower.endswith(('ович', 'евич', 'ич', 'овна', 'евна', 'ична')):
            continue
        cleaned_tokens.append(p_clean)

    if not cleaned_tokens:
        return ""

    for token in cleaned_tokens:
        t_low = token.lower()
        if t_low in COMMON_FIRST_NAMES:
            return token.capitalize()
        if t_low in EMAIL_LOCALPART_NAME_MAP:
            return EMAIL_LOCALPART_NAME_MAP[t_low]

    if len(cleaned_tokens) == 2:
        t0_lower = cleaned_tokens[0].lower()
        t1_lower = cleaned_tokens[1].lower()
        t0_is_surname = t0_lower.endswith(SURNAME_ENDINGS)
        t1_is_surname = t1_lower.endswith(SURNAME_ENDINGS)
        if t0_is_surname and not t1_is_surname:
            return cleaned_tokens[1].capitalize()
        elif t1_is_surname and not t0_is_surname:
            return cleaned_tokens[0].capitalize()

    if len(cleaned_tokens) == 1 and cleaned_tokens[0].lower().endswith(SURNAME_ENDINGS):
        return ""

    return ""

def _strip_our_blocks(emails_text: str) -> tuple[str, str]:
    """Splits formatted email history into (incoming_client_text, outgoing_our_text)."""
    if not emails_text:
        return "", ""
    blocks = re.split(r'\n---\n?', emails_text)
    incoming_parts, outgoing_parts = [], []
    for blk in blocks:
        blk_low = blk.lower()
        is_our_dir = "направление: исходящие" in blk_low or "is_sent: true" in blk_low
        if is_our_dir or any(m in blk_low for m in OUR_STAFF_SIGNATURE_MARKERS):
            outgoing_parts.append(blk)
        else:
            incoming_parts.append(blk)
    return "\n".join(incoming_parts), "\n".join(outgoing_parts)

def resolve_client_name(contact_1c_name: str, contact_summary: dict = None, contact_emails_text: str = "", email: str = "", company_name: str = "") -> str:
    # 1. Explicit 1C contact name (excluding placeholders)
    if contact_1c_name and contact_1c_name.strip() not in ["Общий контакт компании", "Контактное лицо", ""]:
        fn = extract_first_name(contact_1c_name)
        if fn and fn.lower() not in STOP_WORDS_GENERIC:
            return fn

    # 2. Email local-part token match (e.g. tatyana.ponomareva@, aleksandr.shtefan@)
    if email and "@" in email:
        local_part = email.split('@')[0].lower()
        tokens = [t for t in re.split(r'[._\-\d]+', local_part) if t]
        for tok in tokens:
            if tok in EMAIL_LOCALPART_NAME_MAP:
                return EMAIL_LOCALPART_NAME_MAP[tok]

    # 3. Incoming vs outgoing correspondence scan (strictly separated so manager signature is never mistaken for client)
    if contact_emails_text:
        inc_text, out_text = _strip_our_blocks(contact_emails_text)
        if email:
            escaped_email = re.escape(email)
            header_matches = re.findall(r'["\']?([А-ЯЁA-Z][а-яёa-z]+(?:\s+[А-ЯЁA-Z][а-яёa-z]+){0,2})["\']?\s*<[^>]*' + escaped_email, contact_emails_text, re.IGNORECASE)
            for h in header_matches:
                fn = extract_first_name(h.strip())
                if fn and fn.lower() not in STOP_WORDS_GENERIC:
                    return fn

        # Greetings in our outgoing letters ("Здравствуйте, Юрий Анатольевич", "Добрый день, Денис")
        # Strictly require out_text so client greetings to us ("Добрый день, Артем") are never mistaken for client's name!
        if out_text:
            g_matches1 = re.findall(r'(?:[Зз]дравствуйте|[Дд]обрый\s+день|[Дд]оброе\s+утро|[Дд]обрый\s+вечер|[Пп]риветству(?:ю|ем))[,\s]+([А-ЯЁ][а-яё]+)', out_text)
            g_matches2 = re.findall(r'([А-ЯЁ][а-яё]+)[,\s]+(?:здравствуйте|добрый\s+день|доброе\s+утро|добрый\s+вечер)', out_text, re.IGNORECASE)
            for g in g_matches1 + g_matches2:
                cand = g.strip().capitalize()
                if cand.lower() in COMMON_FIRST_NAMES and cand.lower() not in STOP_WORDS_GENERIC:
                    return cand

        # Signatures ONLY from incoming client messages
        if inc_text:
            sig_matches = re.findall(r'(?:с уважением|с наилучшими пожеланиями|искренне ваш)[,\s]+([А-ЯЁ][а-яё]+)', inc_text, re.IGNORECASE)
            for s in sig_matches:
                cand = s.strip().capitalize()
                if cand.lower() in COMMON_FIRST_NAMES and cand.lower() not in STOP_WORDS_GENERIC:
                    return cand

    # 4. LLM-extracted name from summary
    if contact_summary and isinstance(contact_summary, dict):
        extracted = contact_summary.get("extracted_person_name")
        if extracted and isinstance(extracted, str):
            fn = extract_first_name(extracted)
            if fn and fn.lower() not in STOP_WORDS_GENERIC:
                return fn

    # 5. Leading person name inside 1C Lead Description/Company name (e.g. "Александр Нечаев ИП", "Александр VCSP")
    if company_name:
        first_word = re.split(r'[\s,\.«"]+', company_name.strip())[0]
        if first_word and first_word.lower() in COMMON_FIRST_NAMES and first_word.lower() not in STOP_WORDS_GENERIC:
            return first_word.capitalize()

    return ""

def clean_company_name(raw_name: str) -> str:
    if not raw_name:
        return ""
    name = str(raw_name).strip()
    if any(p in name.lower() for p in ["неизвестная", "частное лицо", "не указано", "без названия", "физическое лицо", "с уважением"]):
        return ""

    # Strip manager attribution notes in 1C names (e.g. "Forsalliance от Артема Прохорова")
    name = re.sub(r'\s+от\s+[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+){0,2}\s*$', '', name, flags=re.IGNORECASE).strip()

    # Separate glued Cyrillic/Latin boundaries before cleaning
    name = re.sub(r'([a-zа-яё])([A-ZА-ЯЁ])', r'\1 \2', name)

    # 1. Strip leading person FIO when followed by a quoted company or legal form anywhere
    if re.search(r'(?:ООО|АО|ПАО|ЗАО|НПО|ПКФ|OOO|«[^»]+»)', name, re.IGNORECASE):
        tokens = name.split()
        # If starts with a known first name followed by a surname right before a quoted/legal company, drop both
        if len(tokens) >= 3 and tokens[0].strip('.,«»"\'').lower() in COMMON_FIRST_NAMES:
            t1 = tokens[1].strip('.,«»"\'')
            if not t1.startswith(('«', '"')) and t1.upper() not in {"ООО", "АО", "ЗАО", "ПАО", "НПО", "ПКФ", "OOO"}:
                if any(x in " ".join(tokens[2:]) for x in ["«", '"', "ООО", "АО", "ЗАО", "ПАО"]):
                    tokens = tokens[2:]
        while len(tokens) >= 2:
            t0 = tokens[0].strip('.,«»"\'').lower()
            if t0 in COMMON_FIRST_NAMES or (t0.endswith(SURNAME_ENDINGS) and t0 not in {"ооо", "ао", "зао", "пао"}):
                tokens.pop(0)
            else:
                break
        name = " ".join(tokens).strip()

    name = re.sub(r'["«»“”]', '', name).strip()
    legal_forms = ["ООО", "АО", "ПАО", "ЗАО", "ИП", "НПО", "ПКФ", "OOO"]
    found_form = None

    for form in legal_forms:
        m_end = re.search(rf'[,.\s/\\-]+{form}$', name, re.IGNORECASE)
        if m_end:
            found_form = "ООО" if form.upper() in ["ООО", "OOO"] else form.upper()
            name = name[:m_end.start()].strip()
            break

    if not found_form:
        for form in legal_forms:
            m_start = re.search(rf'^{form}[,.\s/\\-]+', name, re.IGNORECASE)
            if m_start:
                found_form = "ООО" if form.upper() in ["ООО", "OOO"] else form.upper()
                name = name[m_start.end():].strip()
                break

    clean_core = re.sub(r'\s+', ' ', name).strip(" \t\r\n,.;:!?'\"-–—«»")
    if not clean_core or len(clean_core) < 2:
        return ""

    known_acronyms = {"нтзмк", "эпк", "пзм", "рвб", "слк", "тмх", "лпз", "бсм", "аэм", "гк", "чтпз", "всмпо", "ммк", "нлмк", "омк", "тмк", "кэмз", "ржд", "vcsp"}
    if clean_core.isupper() and len(clean_core) > 4 and clean_core.lower() not in known_acronyms:
        clean_core = clean_core.title()
    elif clean_core.lower() in known_acronyms:
        clean_core = clean_core.upper()

    if found_form:
        if found_form == "ИП":
            return f"ИП {clean_core}"
        return f"{found_form} «{clean_core}»"
    return clean_core

def format_b2b_subject(clean_subj: str, llm_subj: str, company_name: str, client_name: str, skus_text: str = "", is_cold: bool = False) -> str:
    cleaned_company = clean_company_name(company_name)
    target_suffix = cleaned_company if cleaned_company else client_name

    boring_markers = [
        "поставки промышленного оборудования", "импорт из китая", "сотрудничес",
        "первая неделя", "запрос оборудования", "прибытие груза", "зарплата",
        "коммерческое предложение", "кп по запросу", "новое сообщение", "без темы",
        "поставки оборудования", "запчасти из кнр", "undelivered mail", "returned to sender",
        "delivery status", "автоматический ответ", "out of office", "автоответ"
    ]

    def _clean_subj_str(raw: str) -> str:
        s = re.sub(r'^(?:(?:Re|Fwd|Fw|Исх|Ответ|\[Spam\]|Автоматический ответ|Auto-reply|Out of office)(?:\[\d+\])?:\s*)+', '', raw, flags=re.IGNORECASE).strip()
        s = re.sub(r'\b(?:Re|RE|Fwd)(?:\[\d+\])?:\s*', '', s, flags=re.IGNORECASE).strip()
        s = re.sub(r'([а-яёa-z])([A-ZА-ЯЁ])', r'\1 \2', s)
        s = re.sub(r'(?i)\bсвязьпо\b', 'связь по', s)
        return s

    selected_subj = ""
    if clean_subj:
        s_clean = _clean_subj_str(clean_subj)
        if not any(m in s_clean.lower() for m in boring_markers) and len(s_clean) >= 4:
            selected_subj = s_clean

    if not selected_subj and llm_subj:
        l_clean = _clean_subj_str(llm_subj)
        if not any(m in l_clean.lower() for m in boring_markers) and len(l_clean) >= 4:
            selected_subj = l_clean

    if not selected_subj:
        if skus_text and len(skus_text) > 3 and not any(m in skus_text.lower() for m in boring_markers):
            first_sku = skus_text.split('\n')[0].split(',')[0].strip()[:40]
            selected_subj = f"Спецификация {first_sku}"
        else:
            selected_subj = "Поставки оборудования и комплектующих" if is_cold else "Спецификация по оборудованию и комплектующим"

    # Strip dangling prepositions or orphaned legal suffixes at the end
    selected_subj = re.sub(r'[,.\s]+(?:для|по|от)\s+(?:ООО|АО|ПАО|ЗАО|ИП|НПО|ПКФ)?\s*$', '', selected_subj, flags=re.IGNORECASE)
    selected_subj = re.sub(r'\s+', ' ', selected_subj).strip()

    # Prevent duplicate "для Компании"
    company_core = re.sub(r'^(?:ООО|АО|ПАО|ЗАО|ИП|НПО|ПКФ)\s*', '', cleaned_company, flags=re.IGNORECASE).strip(' «»"\'')
    has_dlya = bool(re.search(r'\bдля\s+\S+', selected_subj, flags=re.IGNORECASE))
    company_already_in_subj = (company_core.lower() in selected_subj.lower()) if (company_core and len(company_core) >= 3) else False

    if target_suffix and not has_dlya and not company_already_in_subj:
        body_subj = f"{selected_subj} для {target_suffix}"
    else:
        body_subj = selected_subj

    body_subj = re.sub(r'\s+(?:для|по|от)\s*$', '', body_subj, flags=re.IGNORECASE).strip()

    if is_cold:
        return re.sub(r'^(?:Re:\s*)+', '', body_subj, flags=re.IGNORECASE).strip()

    final_subj = f"Re: {body_subj}"
    final_subj = re.sub(r'^(?:Re:\s*)+', 'Re: ', final_subj, flags=re.IGNORECASE)
    return re.sub(r'\s+', ' ', final_subj).strip()

def get_emails_text_for_contact(db: Session, contact_ref_key: str, email: str) -> str:
    messages = db.query(EmailMessage).join(
        EmailMatchResult, EmailMessage.message_id == EmailMatchResult.message_id
    ).filter(
        EmailMatchResult.contact_ref_key == contact_ref_key,
        EmailMessage.is_junk == False
    ).order_by(EmailMessage.received_at.desc()).limit(10).all()
    
    messages.reverse()
    lines = []
    for m in messages:
        direction = "Входящие (от КЛИЕНТА)" if m.from_email == email else "Исходящие (от НАШЕЙ компании)"
        payload = m.raw_payload or {}
        text_content = payload.get("cleaned_text") or payload.get("text") or payload.get("snippet") or ""
        lines.append(f"Дата: {m.received_at} | Направление: {direction} | Тема: {m.subject}\nТекст:\n{text_content[:600]}\n---")
    return "\n\n".join(lines)

def get_emails_text_for_company(db: Session, owner_ref_key: str) -> str:
    messages = db.query(EmailMessage).join(
        EmailMatchResult, EmailMessage.message_id == EmailMatchResult.message_id
    ).filter(
        EmailMatchResult.owner_ref_key == owner_ref_key,
        EmailMessage.is_junk == False
    ).order_by(EmailMessage.received_at.desc()).limit(10).all()
    
    messages.reverse()
    lines = []
    for m in messages:
        direction = "Входящие (от КЛИЕНТА)" if m.from_email != settings.IMAP_USER else "Исходящие (от НАШЕЙ компании)"
        payload = m.raw_payload or {}
        text_content = payload.get("cleaned_text") or payload.get("text") or payload.get("snippet") or ""
        lines.append(f"Дата: {m.received_at} | Направление: {direction} | Тема: {m.subject}\nТекст:\n{text_content[:600]}\n---")
    return "\n\n".join(lines)

def load_articles() -> list:
    articles = []
    paths = [
        "C:/Codex/ARCHIVE/codex_shared_archive/n8n_email_ai_backup/40_curated_kb/96_articles_index.md",
        "C:/Codex/projects/n8n_email_ai/kb_leads_v1/96_articles_index.md",
        "/app/40_curated_kb/96_articles_index.md",
        "40_curated_kb/96_articles_index.md"
    ]
    path_to_use = None
    for p in paths:
        if os.path.exists(p):
            path_to_use = p
            break
            
    if path_to_use:
        try:
            with open(path_to_use, "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("|") and not line.strip().startswith("|---") and "URL" not in line:
                        parts = [p.strip() for p in line.split("|")]
                        if len(parts) >= 5:
                            url = parts[1]
                            title = parts[2]
                            desc = parts[3]
                            h1 = parts[4]
                            if url.startswith("http"):
                                articles.append({
                                    "url": url,
                                    "title": title,
                                    "desc": desc,
                                    "h1": h1
                                })
        except Exception as e:
            logger.error(f"Failed parsing articles index: {e}")
            
    if not articles:
        articles = [{
            "url": "https://longwang.ru/useful-articles/worlds-brend-equipment/",
            "title": "Как не купить подделку или б/у санкционное оборудование в Китае через посредника",
            "desc": "Как не купить подделку или б/у санкционное оборудование в Китае через посредника",
            "h1": "Как не купить подделку или б/у санкционное оборудование в Китае через посредника"
        }]
    return articles

def find_best_article(articles: list, query_text: str) -> dict:
    query_words = set(query_text.lower().replace(",", " ").replace(".", " ").replace(":", " ").replace("-", " ").split())
    stop_words = {"это", "для", "как", "или", "что", "этот", "все", "был", "была", "было", "будет", "быть"}
    query_words = {w for w in query_words if len(w) > 3 and w not in stop_words}
    
    best_article = articles[0]
    max_score = -1
    
    for art in articles:
        score = 0
        h1_clean = art["h1"].lower()
        title_clean = art["title"].lower()
        desc_clean = art["desc"].lower()
        
        for word in query_words:
            if word in h1_clean:
                score += 4
            if word in title_clean:
                score += 3
            if word in desc_clean:
                score += 1
                
        if score > max_score:
            max_score = score
            best_article = art
            
    return best_article

def get_next_style_for_client(db: Session, email: str) -> str:
    styles = ["деловой", "дружелюбный", "технический", "короткий"]
    last_hist = db.query(ClientReactivationHistory).filter(
        ClientReactivationHistory.client_email == email
    ).order_by(ClientReactivationHistory.sent_at.desc()).first()
    
    if not last_hist or not last_hist.template_used:
        return "деловой"
        
    last_template = last_hist.template_used.lower()
    last_style = "деловой"
    for s in styles:
        if s in last_template:
            last_style = s
            break
            
    remaining_styles = [s for s in styles if s != last_style]
    return random.choice(remaining_styles)

def get_existing_draft_recipients() -> set:
    """
    Возвращает множество email адресов получателей, для которых в папке Drafts уже созданы черновики.
    Используется Sent Verification Guard для предотвращения задвоения черновиков.
    """
    from imap_tools import MailBox
    user = os.environ.get("MAIL_ACCOUNT_2_USER") or settings.IMAP_USER or "sales@longwang.ru"
    password = os.environ.get("MAIL_ACCOUNT_2_PASS") or settings.IMAP_PASSWORD
    imap_host = os.environ.get("IMAP_SERVER") or settings.IMAP_HOST or "mail.hostland.ru"

    if not password:
        accounts_json = os.environ.get("MAIL_ACCOUNTS")
        if accounts_json:
            try:
                accs = json.loads(accounts_json.strip("'"))
                for a in accs:
                    if a.get("user") == "sales@longwang.ru":
                        user = a.get("user")
                        password = a.get("pass")
                        break
            except Exception:
                pass

    if not password or not imap_host:
        return set()

    recipients = set()
    try:
        with MailBox(imap_host).login(user, password) as mailbox:
            draft_folder = None
            for f in mailbox.folder.list():
                fn_lower = f.name.lower()
                if fn_lower in ["drafts", "inbox.drafts", "черновики", "inbox.черновики"]:
                    draft_folder = f.name
                    break
            if not draft_folder:
                draft_folder = "Drafts"
            mailbox.folder.set(draft_folder)
            msgs = list(mailbox.fetch(reverse=True, mark_seen=False))
            for m in msgs:
                for to_addr in (m.to or []):
                    clean_addr = to_addr.lower().strip()
                    if clean_addr:
                        recipients.add(clean_addr)
    except Exception as e:
        logger.warning(f"Failed fetching existing draft recipients from IMAP: {e}")

    return recipients

def search_live_imap_incoming(email: str) -> tuple:
    """
    Живой поиск последнего входящего письма от клиента на IMAP-сервере (Level 2 Fallback):
    1. Ищет письма от клиента в папке INBOX (по точному email).
    2. При отсутствии ищет по корпоративному домену компании.
    3. При нахождении валидирует через HRGuard и формирует (clean_subject, quote_text, orig_message_id).
    """
    user = os.environ.get("MAIL_ACCOUNT_2_USER") or settings.IMAP_USER
    password = os.environ.get("MAIL_ACCOUNT_2_PASS") or settings.IMAP_PASSWORD
    imap_host = os.environ.get("IMAP_SERVER") or settings.IMAP_HOST or "mail.hostland.ru"

    if not user or not password:
        try:
            accounts_json = os.environ.get("MAIL_ACCOUNTS")
            if accounts_json:
                accounts = json.loads(accounts_json.strip("'"))
                for acc in accounts:
                    if acc.get("user") == "sales@longwang.ru":
                        user = acc.get("user")
                        password = acc.get("pass")
                        break
        except Exception as ex:
            logger.warning(f"Failed parsing MAIL_ACCOUNTS: {ex}")

    if not user or not password or not imap_host:
        return None, "", None

    try:
        from imap_tools import MailBox, AND
        with MailBox(imap_host).login(user, password) as mailbox:
            # 1. Поиск по точному email в INBOX
            msgs = list(mailbox.fetch(AND(from_=email), limit=3, reverse=True, mark_seen=False))

            # 2. Если не найдено, поиск по домену (если корпоративный)
            if not msgs:
                domain = email.split('@')[-1].lower().strip()
                if domain and domain not in PUBLIC_EMAIL_DOMAINS:
                    msgs = list(mailbox.fetch(AND(from_=domain), limit=3, reverse=True, mark_seen=False))

            valid_msg = None
            for cand_m in msgs:
                m_subj = (cand_m.subject or "").lower()
                if any(bm in m_subj for bm in BOUNCE_MARKERS):
                    logger.warning(f"[BOUNCE GUARD] Пропуск отбойника '{cand_m.subject}' на IMAP для {email}")
                    continue
                if any(am in m_subj for am in AUTOREPLY_MARKERS):
                    logger.warning(f"[AUTOREPLY GUARD] Пропуск автоответчика '{cand_m.subject}' на IMAP для {email}")
                    continue
                valid_msg = cand_m
                break

            if not valid_msg:
                return None, "", None

            msg = valid_msg
            subj = msg.subject or ""
            clean_subj = re.sub(r'^(?:(?:Re|Fwd|Fw|Исх|Ответ|\[Spam\]|Автоматический ответ|Auto-reply|Out of office):\s*)+', '', subj, flags=re.IGNORECASE).strip()
            if not clean_subj:
                clean_subj = "Спецификация оборудования"

            body_text = msg.text or ""
            if not body_text and msg.html:
                body_text = re.sub(r'<[^>]+>', ' ', msg.html)
                body_text = html.unescape(body_text)

            body_text = body_text.strip()
            if len(body_text) < 15:
                return clean_subj, "", None

            is_hr, _ = HRGuard.is_job_seeker(email=msg.from_, subject=subj, messages_text=body_text)
            if is_hr:
                return None, "", None

            date_str = msg.date.strftime("%d.%m.%Y, %H:%M") if msg.date else "Неизвестная дата"
            from_header = msg.from_ or email
            quote_header = f"{date_str}, {from_header}:"

            quoted_lines = []
            for line in body_text.split('\n'):
                line_str = line.strip()
                if line_str:
                    quoted_lines.append(f"&gt; {line_str}")
                if len(quoted_lines) >= 12:
                    break

            quote_text = quote_header + "<br>\n" + "<br>\n".join(quoted_lines)

            orig_msg_id = None
            msg_id_headers = msg.headers.get('message-id', ())
            if msg_id_headers:
                orig_msg_id = msg_id_headers[0] if isinstance(msg_id_headers, (list, tuple)) else str(msg_id_headers)

            logger.info(f"[LIVE IMAP FOUND] Обнаружено входящее письмо от {email} на IMAP: '{clean_subj}'")
            return clean_subj, quote_text, orig_msg_id

    except Exception as e:
        logger.warning(f"Live IMAP search failed for {email}: {e}")
        return None, "", None

def get_last_incoming_email_details(db: Session, contact_ref_key: str, email: str) -> tuple:
    """
    Интеллектуальный поиск предыдущего контекста переписки:
    1. Поиск входящих писем в SQL DWH по контакту и корпоративному домену.
    2. Живой опрос IMAP-сервера Hostland (INBOX), если в базе SQL нет писем.
    3. ФОЛБЭК: Если клиент не отвечал, поиск последнего отправленного нами КП/письма.
    Возвращает: (clean_subject, quote_text, orig_message_id)
    """
    cand_msgs = db.query(EmailMessage).join(
        EmailMatchResult, EmailMessage.message_id == EmailMatchResult.message_id
    ).filter(
        EmailMatchResult.contact_ref_key == contact_ref_key,
        EmailMessage.is_junk == False,
        EmailMessage.from_email == email
    ).order_by(EmailMessage.received_at.desc()).limit(10).all()

    msg = None
    for cand in cand_msgs:
        subj_lower = (cand.subject or "").lower()
        if any(bm in subj_lower for bm in BOUNCE_MARKERS):
            logger.warning(f"[BOUNCE GUARD] Пропуск отбойника '{cand.subject}' в базе для {email}")
            continue
        if any(am in subj_lower for am in AUTOREPLY_MARKERS):
            logger.warning(f"[AUTOREPLY GUARD] Пропуск автоответчика '{cand.subject}' в базе для {email}")
            continue

        payload = cand.raw_payload or {}
        if payload.get("is_sent") in (True, 'true', 'True'):
            continue
        sm = (cand.source_mailbox or "").lower()
        if any(f in sm for f in ["sent", "отправлен", "outbox"]):
            continue
        body_text = payload.get("cleaned_text") or payload.get("text") or payload.get("snippet") or ""
        body_lower = body_text.lower()
        if any(marker in body_lower for marker in ["longwang.ru", "с уважением, артем", "sales@longwang.ru", "ци линь", "лун-ван"]):
            continue
        is_hr, _ = HRGuard.is_job_seeker(email=cand.from_email, subject=cand.subject or "", messages_text=body_text)
        if not is_hr:
            msg = cand
            break

    if not msg:
        domain = email.split('@')[-1].lower().strip()
        if domain and domain not in PUBLIC_EMAIL_DOMAINS:
            candidates = db.query(EmailMessage).filter(
                EmailMessage.is_junk == False,
                EmailMessage.from_email.like(f"%@{domain}")
            ).order_by(EmailMessage.received_at.desc()).limit(10).all()
            for cand in candidates:
                subj_lower = (cand.subject or "").lower()
                if any(bm in subj_lower for bm in BOUNCE_MARKERS):
                    continue
                if any(am in subj_lower for am in AUTOREPLY_MARKERS):
                    continue

                payload = cand.raw_payload or {}
                if payload.get("is_sent") in (True, 'true', 'True'):
                    continue
                sm = (cand.source_mailbox or "").lower()
                if any(f in sm for f in ["sent", "отправлен", "outbox"]):
                    continue
                cand_text = payload.get("cleaned_text") or payload.get("text") or payload.get("snippet") or ""
                cand_lower = cand_text.lower()
                if any(marker in cand_lower for marker in ["longwang.ru", "с уважением, артем", "sales@longwang.ru", "ци линь", "лун-ван"]):
                    continue
                is_hr, _ = HRGuard.is_job_seeker(email=cand.from_email, subject=cand.subject or "", messages_text=cand_text)
                if not is_hr:
                    msg = cand
                    break

    # 2. LEVEL 2 FALLBACK: Живой поиск на сервере IMAP Hostland, если в SQL базе нет входящего письма
    if not msg:
        live_subj, live_quote, live_msg_id = search_live_imap_incoming(email)
        if live_subj and live_quote:
            return live_subj, live_quote, live_msg_id

    # 3. LEVEL 3 FALLBACK: Поиск последнего отправленного нами КП/письма
    is_outbound_quote = False
    if not msg:
        out_cand_msgs = db.query(EmailMessage).join(
            EmailMatchResult, EmailMessage.message_id == EmailMatchResult.message_id
        ).filter(
            EmailMatchResult.contact_ref_key == contact_ref_key,
            EmailMessage.is_junk == False
        ).order_by(EmailMessage.received_at.desc()).limit(15).all()
        
        for cand in out_cand_msgs:
            payload = cand.raw_payload or {}
            is_sent = payload.get("is_sent") in (True, 'true', 'True')
            sm = (cand.source_mailbox or "").lower()
            in_sent = any(f in sm for f in ["sent", "отправлен", "outbox"])
            if is_sent or in_sent:
                msg = cand
                is_outbound_quote = True
                break
                
        if not msg:
            out_by_to = db.query(EmailMessage).filter(
                EmailMessage.raw_payload.op('->>')('to').like(f"%{email}%"),
                EmailMessage.is_junk == False
            ).order_by(EmailMessage.received_at.desc()).limit(10).all()
            for cand in out_by_to:
                payload = cand.raw_payload or {}
                is_sent = payload.get("is_sent") in (True, 'true', 'True')
                sm = (cand.source_mailbox or "").lower()
                if is_sent or any(f in sm for f in ["sent", "отправлен"]):
                    msg = cand
                    is_outbound_quote = True
                    break

    if msg:
        subject = msg.subject or ""
        clean_subj = re.sub(r'^(?:(?:Re|Fwd|Fw|Исх|Ответ|\[Spam\]):\s*)+', '', subject, flags=re.IGNORECASE).strip()
        if not clean_subj:
            clean_subj = "Спецификация оборудования"
            
        payload = msg.raw_payload or {}
        body = payload.get("cleaned_text") or payload.get("text") or payload.get("snippet") or ""
        if not body or len(body.strip()) < 15:
            return clean_subj, "", None
            
        date_str = msg.received_at.strftime("%d.%m.%Y, %H:%M") if msg.received_at else "Неизвестная дата"
        raw_from_name = (msg.from_name or "").strip()
        if not raw_from_name or raw_from_name.lower() in {"null", "none", "неизвестно"}:
            raw_from_name = msg.from_email

        if is_outbound_quote:
            quote_header = f"{date_str}, LongWang &lt;sales@longwang.ru&gt; написал(а):"
            body = re.sub(r'(?i)(?:<br\s*/?>|\n)\s*(?:с\s+уважением|best\s+regards|менеджер|longwang|------------------------------).*$', '', body, flags=re.DOTALL).strip()
        else:
            quote_header = f"{date_str}, {raw_from_name} &lt;{msg.from_email}&gt; написал(а):"
            
        quoted_lines = []
        for line in body.split('\n'):
            line_str = line.strip()
            if line_str:
                quoted_lines.append(f"&gt; {line_str}")
            if len(quoted_lines) >= 12:
                break
        
        quote_text = quote_header + "<br>\n" + "<br>\n".join(quoted_lines)
        
        payload_headers = payload.get("headers") or {}
        orig_msg_id = payload_headers.get("message-id") or payload.get("message_id") or msg.message_id
        if orig_msg_id and "_" in orig_msg_id and "@" in orig_msg_id and not orig_msg_id.startswith("<"):
            orig_msg_id = f"{orig_msg_id}@longwang.ru"
            
        return clean_subj, quote_text, orig_msg_id
        
    return None, "", None

def find_last_kp_attachment(imap_host: str, user: str, password: str, recipient: str) -> list:
    from imap_tools import MailBox, AND
    
    kp_attachments = []
    try:
        with MailBox(imap_host).login(user, password) as mailbox:
            sent_folder = None
            for folder in mailbox.folder.list():
                fn_lower = folder.name.lower()
                if fn_lower in ["sent", "inbox.sent", "отправленные", "inbox.отправленные", "sent messages"]:
                    sent_folder = folder.name
                    break
                elif "sent" in fn_lower or "отправлен" in fn_lower:
                    sent_folder = folder.name
                    break
            
            if not sent_folder:
                return []
                
            mailbox.folder.set(sent_folder)
            msgs = list(mailbox.fetch(AND(to=recipient), limit=5, reverse=True, mark_seen=False))
            now_dt = datetime.datetime.now(datetime.timezone.utc)
            for msg in msgs:
                msg_date = msg.date
                if msg_date:
                    if msg_date.tzinfo is None:
                        msg_date = msg_date.replace(tzinfo=datetime.timezone.utc)
                    age_days = (now_dt - msg_date).days
                    if age_days > 45:
                        logger.info(f"[ATTACHMENT SKIPPED] Historical КП for {recipient} was sent {age_days} days ago (>45 days limit). Outdated КП will NOT be attached.")
                        return []
                for att in msg.attachments:
                    fname = att.filename or ""
                    fname_lower = fname.lower()
                    if any(kw in fname_lower for kw in ["кп", "коммерческ", "предложен", "спецификац", "счет", "longwang", "lw", "расчет"]) and fname_lower.endswith((".pdf", ".xlsx", ".xls", ".docx")):
                        kp_attachments.append({
                            "filename": fname,
                            "data": att.payload,
                            "maintype": "application" if fname_lower.endswith(".pdf") else "octet-stream",
                            "subtype": "pdf" if fname_lower.endswith(".pdf") else "bin"
                        })
                        logger.info(f"Found historical fresh КП attachment '{fname}' ({len(att.payload)} bytes) for {recipient}")
                        return kp_attachments
    except Exception as e:
        logger.warning(f"Failed searching historical КП attachment for {recipient}: {e}")
        
    return kp_attachments

def validate_draft_before_save(subject: str, body: str, recipient: str, is_cold: bool = False, in_reply_to: str = None, quote_text: str = "") -> tuple[bool, str]:
    """
    Pre-Draft Quality Gate: prevents saving broken subjects, fake Re: prefixes on cold emails,
    hallucinated staff greetings, or misattributed quotes into IMAP Drafts.
    """
    subj = (subject or "").strip()
    if len(subj) < 8:
        return False, f"Слишком короткая тема: '{subj}'"
    if re.search(r'\s+(?:для|по|от|и|в|на)\s*$', subj, flags=re.IGNORECASE):
        return False, f"Обрезанная тема на предлоге: '{subj}'"
    if is_cold and not in_reply_to and re.match(r'^Re:\s*', subj, flags=re.IGNORECASE):
        return False, f"Запрещенный префикс 'Re:' в холодном письме без треда: '{subj}'"

    first_line = (body or "").strip().split('\n')[0].strip().lower()
    if any(w in first_line for w in ["null", "коллега, добрый", "контактное лицо"]):
        return False, f"Недопустимое приветствие: '{first_line[:60]}'"

    if quote_text:
        q_low = quote_text.lower()
        if "null <" in q_low or "null &lt;" in q_low:
            return False, "В цитате обнаружен отправитель 'null'"
        # If quote header attributes the email to the client, ensure it is not our own outgoing text
        first_q_line = q_low.split("<br>")[0]
        if recipient and recipient.lower() in first_q_line and "sales@longwang.ru" not in first_q_line:
            if any(m in q_low for m in ["получили вашу заявку", "под вас выделяем человека", "проблемы с оплатами в кнр нейтрализованы", "спешим сообщить, что проблемы с оплатами"]):
                return False, "В цитате от имени клиента обнаружен текст нашей компании"

    return True, "OK"

def save_draft_to_imap(subject: str, body: str, recipient: str, quote_text: str = "", extra_attachments: list = None, in_reply_to: str = None, is_cold: bool = False) -> bool:
    from imap_tools import MailBox
    from email.message import EmailMessage

    user = os.environ.get("MAIL_ACCOUNT_2_USER") or settings.IMAP_USER
    password = os.environ.get("MAIL_ACCOUNT_2_PASS") or settings.IMAP_PASSWORD
    imap_host = os.environ.get("IMAP_SERVER") or settings.IMAP_HOST or settings.IMAP_SERVER

    if not user or not password:
        try:
            accounts_json = os.environ.get("MAIL_ACCOUNTS")
            if accounts_json:
                accounts = json.loads(accounts_json.strip("'"))
                for acc in accounts:
                    if acc.get("user") == "sales@longwang.ru":
                        user = acc.get("user")
                        password = acc.get("pass")
                        break
        except Exception as ex:
            logger.warning(f"Failed parsing MAIL_ACCOUNTS: {ex}")

    if not user or not password or not imap_host:
        logger.error(f"IMAP settings are incomplete (user: {user}, host: {imap_host}). Cannot save draft.")
        return False

    if quote_text:
        cut_patterns = [
            r'(?i)(?:<br\s*/?>|\n)\s*(?:&gt;\s*)?(?:с\s+уважением|best\s+regards|искренне\s+ваш|менеджер\s+по\s+продажам|артем|ци\s+линь|лун-ван|longwang).*$',
            r'(?i)(?:<br\s*/?>|\n)\s*(?:&gt;\s*)?------------------------------.*$'
        ]
        sanitized_quote = quote_text
        for cp in cut_patterns:
            sanitized_quote = re.sub(cp, '', sanitized_quote, flags=re.DOTALL).strip()
        
        if len(sanitized_quote) > 30:
            quote_text = sanitized_quote
        else:
            logger.warning(f"[QUALITY GATE] В цитате для {recipient} не обнаружено содержательного текста. Цитата исключена.")
            quote_text = ""

    subject = re.sub(r'[,.\s]+(?:для|по|от)\s+(?:ООО|АО|ПАО|ЗАО|ИП|НПО|ПКФ)?\s*$', '', subject, flags=re.IGNORECASE)
    subject = re.sub(r'«([^»]+),\s*»', r'«\1»', subject)
    subject = re.sub(r'"\s*([^"]+)\s*"', r'«\1»', subject)
    subject = re.sub(r'\s+', ' ', subject).strip()
    if is_cold and not in_reply_to:
        subject = re.sub(r'^(?:Re:\s*)+', '', subject, flags=re.IGNORECASE).strip()

    ok_guard, guard_reason = validate_draft_before_save(subject, body, recipient, is_cold=is_cold, in_reply_to=in_reply_to, quote_text=quote_text)
    if not ok_guard:
        logger.warning(f"[PRE-DRAFT GUARD BLOCKED] Черновик для {recipient} отклонен: {guard_reason}")
        return False
    subject = re.sub(r'"\s*([^"]+)\s*"', r'«\1»', subject)
    subject = re.sub(r'\s+', ' ', subject).strip()

    body = re.sub(r'(?i)\bскидк[а-я]*\s*(?:в\s*)?(?:10%|до\s*10%)?\b', 'специальные условия', body)
    body = re.sub(r'(?i)\b(?:наше\s+)?предложение\s+(?:сгорает|истекает)\s*(?:сегодня|завтра)?\b', 'будем рады актуализировать предложение', body)
    body = re.sub(r'(?i)\bпоследний\s+шанс\b', 'возможность', body)

    try:
        normalized = body.strip().replace('\r\n', '\n').replace('\r', '\n')
        normalized = re.sub(r'\n{3,}', '\n\n', normalized)
        paragraphs = normalized.split('\n\n')
        formatted_paragraphs = [p.strip().replace('\n', '<br>') for p in paragraphs if p.strip()]
        html_body = '<br><br>\n'.join(formatted_paragraphs)
        
        if quote_text and len(quote_text.strip()) > 20:
            html_body += f"""<br><br>
<blockquote type="cite" style="border-left: 2px solid #3b82f6; margin-left: 5px; padding-left: 10px; color: #475569; font-style: normal;">
{quote_text}
</blockquote>"""
            
        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = user
        msg['To'] = recipient
        if in_reply_to:
            clean_id = str(in_reply_to).strip().strip('<>')
            if clean_id:
                msg['In-Reply-To'] = f"<{clean_id}>"
                msg['References'] = f"<{clean_id}>"
                logger.info(f"Thread linking: In-Reply-To=<{clean_id}> for {recipient}")
        msg.set_content(html_body, subtype='html')

        pdf_paths = [
            "/root/n8n_email_ai/presentation_and_reference.pdf",
            "/app/presentation_and_reference.pdf",
            "presentation_and_reference.pdf",
            "../presentation_and_reference.pdf"
        ]
        for ppath in pdf_paths:
            if os.path.exists(ppath):
                try:
                    with open(ppath, "rb") as f:
                        pdf_data = f.read()
                    msg.add_attachment(
                        pdf_data,
                        maintype="application",
                        subtype="pdf",
                        filename="Презентация и референс-лист.pdf"
                    )
                    logger.info(f"Successfully attached PDF presentation from {ppath}")
                    break
                except Exception as ex:
                    logger.warning(f"Failed attaching PDF presentation {ppath}: {ex}")

        kp_atts = extra_attachments if extra_attachments is not None else find_last_kp_attachment(imap_host, user, password, recipient)
        if kp_atts:
            for att in kp_atts:
                try:
                    msg.add_attachment(
                        att["data"],
                        maintype=att.get("maintype", "application"),
                        subtype=att.get("subtype", "octet-stream"),
                        filename=att["filename"]
                    )
                    logger.info(f"Successfully attached fresh historical КП '{att['filename']}' for {recipient}")
                except Exception as ex:
                    logger.warning(f"Failed attaching fresh historical КП: {ex}")

        with MailBox(imap_host).login(user, password) as mailbox:
            draft_folder = None
            for folder in mailbox.folder.list():
                fn_lower = folder.name.lower()
                if fn_lower in ["drafts", "inbox.drafts", "черновики", "inbox.черновики"]:
                    draft_folder = folder.name
                    break
            if not draft_folder:
                draft_folder = "Drafts"

            logger.info(f"Uploading draft to IMAP folder: '{draft_folder}' for {recipient}")
            raw_email_bytes = msg.as_bytes()
            mailbox.append(raw_email_bytes, folder=draft_folder)
            logger.info(f"Draft for {recipient} successfully saved to '{draft_folder}'.")
            return True

    except Exception as e:
        logger.error(f"Failed creating/saving draft for {recipient}: {e}")
        return False
