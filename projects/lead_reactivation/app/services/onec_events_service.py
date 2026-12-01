import os
import sys
import json
import re
import datetime
import requests
from loguru import logger
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.config import settings
from app.db.models import EmailMessage, EmailMatchResult, ClientIntel, OnecOwner, OnecContact
from app.services.llm_service import llm_service
from app.services.email_composer import (
    clean_company_name, resolve_client_name, extract_first_name,
    OUR_STAFF_SIGNATURE_MARKERS, BOUNCE_MARKERS, AUTOREPLY_MARKERS
)

PUBLIC_DOMAINS = {
    "mail.ru", "inbox.ru", "bk.ru", "list.ru", "yandex.ru", "ya.ru",
    "gmail.com", "rambler.ru", "internet.ru", "ro.ru", "hotmail.com"
}

OUR_OUTGOING_PHRASES = (
    "с уважением, артем", "с уважением, петров", "longwang", "лун-ван",
    "заказывать будем из китая", "спешим сообщить об открытии", "я проверяю качество работы",
    "проблемы с оплатами в кнр нейтрализованы", "принимаем заявки на поставки брендов",
    "под вас выделяем человека", "получили вашу заявку на просьбу", "взимается предоплата",
    "с наступающим новым годом", "команда longwang llc поздравляет"
)

SUPPLIER_OFFER_PHRASES = (
    "официальный дилер", "просим прислать запрос на просчет", "предлагаем поставку со склада",
    "наша компания производит", "приглашаем к сотрудничеству", "прайс-лист во вложении",
    "являемся производителем", "готовы поставить вам", "china-bearings"
)

NON_TARGET_B2C_PHRASES = (
    "нецелевая заявка", "низкая стоимость запрашиваемой детали", "за 300 руб",
    "деталь для душевой", "радиатор охлаждения сузуки", "частное лицо", "для личного пользования"
)

PORTAL_NOTIFICATION_PHRASES = (
    "вкладке аккредитационные сведения", "аккредитация на этп", "необходимо пройти аккредитацию",
    "приложить документы во вкладке"
)

class OnecEventsService:
    def __init__(self, db: Session):
        self.db = db
        self.base_url = (settings.ONEC_ODATA_URL or os.environ.get("ONEC_ODATA_URL") or os.environ.get("ONEC_BASE_URL", "http://192.168.1.100:8080/unf/odata/standard.odata")).rstrip('/')
        user = settings.ONEC_ODATA_USER or os.environ.get("ONEC_ODATA_USER") or os.environ.get("ONEC_USER", "admin")
        pw = settings.ONEC_ODATA_PASSWORD or os.environ.get("ONEC_ODATA_PASSWORD") or os.environ.get("ONEC_PASS", "")
        self.auth = (user, pw)
        self.headers = {"Accept": "application/json"}

    def _query_odata_events(self, filter_expr: str) -> list[dict]:
        """Executes a safe 1C OData Document_Событие query without requests params encoding breaking 1C's parser."""
        url = f"{self.base_url}/Document_Событие?$filter={filter_expr}&$format=json"
        try:
            r = requests.get(url, auth=self.auth, headers=self.headers, timeout=15)
            if r.status_code == 200:
                return r.json().get("value", [])
            logger.warning(f"1C OData HTTP {r.status_code} for filter [{filter_expr}]: {r.text[:200]}")
        except Exception as e:
            logger.warning(f"Error fetching 1C events for filter [{filter_expr}]: {e}")
        return []

    def fetch_events_for_email(self, email: str, domain: str = None, owner_ref_key: str = None) -> list[dict]:
        """
        Запрашивает из 1С:УНФ все документы 'Document_Событие' для конкретного email или корпоративного домена.
        Примечание: в 1С OData substringof() используется БЕЗ 'eq true' и передается напрямую в URL.
        """
        if not email:
            return []

        clean_email = email.lower().strip()
        events = self._query_odata_events(f"substringof('{clean_email}', СписокУчастников)")

        # 2. Если по прямому email пусто — ищем по домену (для корпоративных доменов)
        if not events:
            dom = domain or clean_email.split('@')[-1]
            if dom and dom not in PUBLIC_DOMAINS:
                events = self._query_odata_events(f"substringof('{dom}', СписокУчастников)")

        # 4. Fallback to snapshot file if OData returned empty (e.g. network/firewall boundary)
        if not events:
            snapshot_paths = [
                "/app/docs/drafts_1c_events_audit.json",
                "docs/drafts_1c_events_audit.json",
                "scratch/drafts_1c_events_audit.json",
                "/tmp/drafts_1c_events_audit.json"
            ]
            for sp in snapshot_paths:
                if os.path.exists(sp):
                    try:
                        with open(sp, "r", encoding="utf-8") as f:
                            snap_data = json.load(f)
                            if clean_email in snap_data:
                                file_events = snap_data[clean_email].get("events", [])
                                if file_events:
                                    logger.info(f"Loaded {len(file_events)} 1C events from snapshot {sp} for {clean_email}")
                                    events = file_events
                                    break
                    except Exception as ex:
                        logger.warning(f"Failed loading 1C events snapshot from {sp}: {ex}")

        # Нормализация
        normalized = []
        for ev in events:
            content = str(ev.get("Содержание") or ev.get("content") or "").strip()
            subj = str(ev.get("Тема") or ev.get("subject") or "").strip()
            participants = str(ev.get("СписокУчастников") or ev.get("participants") or "").strip()
            ref_key = ev.get("Ref_Key") or ev.get("ref_key")
            date_val = ev.get("Date") or ev.get("date")
            type_val = ev.get("ТипСобытия") or ev.get("type", "ЭлектронноеПисьмо")
            base_type = str(ev.get("ДокументОснование_Type") or "")
            direction_raw = str(ev.get("ВходящееИсходящееСобытие") or "").strip()

            if not content and not subj:
                continue

            is_mass_mailing = (
                "массоваярассылка" in base_type.lower()
                or any(h in subj.lower() or h in content.lower() for h in [
                    "с наступающим новым годом", "команда longwang llc поздравляет",
                    "принимаем заявки на поставки брендов", "проблемы с оплатами в кнр нейтрализованы"
                ])
            )

            # Определение направления: системное поле 1С имеет приоритет
            is_outgoing = bool(ev.get("is_outgoing", False))
            if direction_raw == "Исходящее" or is_mass_mailing:
                is_outgoing = True
            elif direction_raw == "Входящее":
                # Перепроверяем только на случай ручного сохранения нашего исходящего как входящего
                c_low = content.lower()
                if any(p in c_low[:250] for p in OUR_OUTGOING_PHRASES) or any(p in c_low[-250:] for p in ("с уважением, артем", "longwang.ru", "509-1245")):
                    is_outgoing = True
            else:
                c_low = content.lower()
                if any(p in c_low[:250] for p in OUR_OUTGOING_PHRASES) or any(m in c_low for m in OUR_STAFF_SIGNATURE_MARKERS):
                    is_outgoing = True

            normalized.append({
                "ref_key": ref_key,
                "date": date_val,
                "type": type_val,
                "subject": subj,
                "participants": participants,
                "content": content,
                "is_outgoing": is_outgoing,
                "is_mass_mailing": is_mass_mailing,
                "direction_raw": direction_raw,
                "base_type": base_type
            })

        normalized.sort(key=lambda x: str(x.get("date") or ""))
        return normalized

    @staticmethod
    def classify_correspondence(events: list[dict], lead_raw_payload: dict = None) -> tuple[bool, str]:
        """
        Checks whether the lead/events represent a valid B2B prospect.
        Returns (is_eligible, skip_reason).
        """
        if lead_raw_payload and isinstance(lead_raw_payload, dict):
            lead_blob = " ".join(str(lead_raw_payload.get(k) or "") for k in (
                "Description", "Комментарий", "ОсновныеСведения", "ЗаметкиЗавершенияРаботы"
            )).lower()
            for marker in NON_TARGET_B2C_PHRASES:
                if marker in lead_blob:
                    return False, f"Нецелевой/B2C лид в 1С (маркер: '{marker}')"

        if not events:
            return True, "OK"

        # Check incoming client messages for supplier offers or automated portal notices
        incoming = [e for e in events if not e.get("is_outgoing") and not e.get("is_mass_mailing")]
        for ev in incoming:
            blob = f"{ev.get('subject', '')} {ev.get('content', '')}".lower()
            if any(bm in blob for bm in BOUNCE_MARKERS):
                continue
            for sp in SUPPLIER_OFFER_PHRASES:
                if sp in blob:
                    return False, f"Контакт является поставщиком/продавцом (маркер: '{sp}')"
            for pp in PORTAL_NOTIFICATION_PHRASES:
                if pp in blob and len(incoming) == 1:
                    return False, f"Единственное входящее — техническое уведомление площадки (маркер: '{pp}')"

        return True, "OK"

    @staticmethod
    def extract_best_historical_quote(events: list[dict], email: str, client_name: str = "", company_name: str = "", wrap_blockquote: bool = True) -> tuple[str, str]:
        """
        Extracts the most representative non-mailing 1C event and formats HTML <blockquote> + orig_msg_id.
        Strictly avoids misattributing our outgoing letters or mass mailings to the client.
        """
        if not events:
            return "", None

        client_incoming = []
        our_meaningful_outbound = []
        for ev in events:
            content = (ev.get("content") or "").strip()
            subj = (ev.get("subject") or "").strip()
            if (not content and not subj) or ev.get("is_mass_mailing"):
                continue
            blob_low = f"{subj} {content}".lower()
            if any(bm in blob_low for bm in BOUNCE_MARKERS) or any(am in blob_low for am in AUTOREPLY_MARKERS):
                continue

            if not ev.get("is_outgoing") and len(content) > 10:
                client_incoming.append(ev)
            elif ev.get("is_outgoing") and len(content) > 20:
                our_meaningful_outbound.append(ev)

        if client_incoming:
            chosen_ev = client_incoming[-1]
            is_client = True
        elif our_meaningful_outbound:
            chosen_ev = our_meaningful_outbound[-1]
            is_client = False
        else:
            return "", None

        raw_content = chosen_ev.get("content") or chosen_ev.get("subject") or ""
        clean_content = re.sub(r'(?i)(?:с уважением, артем|longwang|лун-ван|тел\.\s*\+7|sales@longwang\.ru).*$', '', raw_content, flags=re.DOTALL).strip()
        clean_content = re.split(r'(?i)----------------\s*Кому:|(?:<br\s*/?>|\n)\s*(?:[0-9]{2}\.[0-9]{2}\.[0-9]{4}|[0-9]{1,2}\s+[а-яё]+\s+[0-9]{4}).*?написал\(а\):', clean_content)[0].strip()

        raw_date = chosen_ev.get("date", "")
        try:
            dt = datetime.datetime.fromisoformat(str(raw_date).replace("Z", ""))
            date_str = dt.strftime("%d.%m.%Y, %H:%M")
        except Exception:
            date_str = str(raw_date)[:16]

        if is_client:
            # Prefer real sender display name from СписокУчастников if present and not null
            part_str = chosen_ev.get("participants") or ""
            sender_name = ""
            m_part = re.match(r'^([^<]+)<', part_str)
            if m_part:
                cand_s = m_part.group(1).strip().strip('"\'')
                if cand_s and cand_s.lower() not in {"null", "none", "неизвестно", "контактное лицо"}:
                    sender_name = cand_s
            if not sender_name:
                sender_name = client_name or clean_company_name(company_name) or email
            sender_display = f"{sender_name} &lt;{email}&gt;"
        else:
            sender_display = "LongWang &lt;sales@longwang.ru&gt;"

        ref_key = chosen_ev.get("ref_key") or "1c_event"
        orig_msg_id = f"1c_event_{ref_key}@longwang.ru"

        lines = [l.strip() for l in clean_content.split('\n') if l.strip()]
        quoted_lines = [f"&gt; {l}" for l in lines[:12]]
        if not quoted_lines:
            quoted_lines = [f"&gt; {chosen_ev.get('subject', 'Запрос оборудования')}"]

        quote_body = f"{date_str}, {sender_display} написал(а):<br>\n" + "<br>\n".join(quoted_lines)
        if not wrap_blockquote:
            return quote_body, orig_msg_id
        quote_html = f"""<br><br>
<blockquote type="cite" style="border-left: 2px solid #3b82f6; margin-left: 5px; padding-left: 10px; color: #475569; font-style: normal;">
{quote_body}
</blockquote>"""
        return quote_html, orig_msg_id

    def sync_events_to_db(self, email: str, events: list[dict]):
        """
        Сохраняет или актуализирует события из 1С в таблицы EmailMessage и EmailMatchResult базы marketing_db.
        """
        if not events:
            return 0

        clean_email = email.lower().strip()
        saved_count = 0
        updated_count = 0

        for ev in events:
            ref_key = ev["ref_key"]
            msg_id = f"1c_event_{ref_key}"
            is_out = bool(ev.get("is_outgoing", False))
            is_mailing = bool(ev.get("is_mass_mailing", False))
            from_em = "sales@longwang.ru" if is_out else clean_email

            existing = self.db.query(EmailMessage).filter(EmailMessage.message_id == msg_id).first()
            if not existing:
                try:
                    dt = datetime.datetime.fromisoformat(str(ev["date"]).replace("Z", ""))
                except Exception:
                    dt = datetime.datetime.utcnow()

                msg = EmailMessage(
                    message_id=msg_id,
                    from_email=from_em,
                    from_name=ev.get("participants", ""),
                    subject=ev.get("subject", ""),
                    received_at=dt,
                    source_mailbox="1C_UNF_EVENTS",
                    raw_payload={
                        "text": ev["content"],
                        "cleaned_text": ev["content"],
                        "is_sent": str(is_out).lower(),
                        "is_mass_mailing": is_mailing,
                        "event_type": ev.get("type", "ЭлектронноеПисьмо"),
                        "ref_key": ref_key
                    },
                    is_junk=is_mailing,
                    junk_reason="1c_mass_mailing" if is_mailing else None,
                    created_at=datetime.datetime.utcnow()
                )
                self.db.add(msg)
                self.db.flush()

                mr = EmailMatchResult(
                    message_id=msg_id,
                    matched_email=clean_email,
                    matched_level="contact",
                    decision="matched",
                    ai_processed=True
                )
                self.db.add(mr)
                self.db.flush()
                saved_count += 1
            else:
                # Fix misclassified direction or mass mailing flag on previously synced 1C events
                payload = dict(existing.raw_payload or {})
                changed = False
                if payload.get("is_sent") != str(is_out).lower() or existing.from_email != from_em:
                    payload["is_sent"] = str(is_out).lower()
                    payload["is_mass_mailing"] = is_mailing
                    existing.raw_payload = payload
                    existing.from_email = from_em
                    changed = True
                if is_mailing and not existing.is_junk:
                    existing.is_junk = True
                    existing.junk_reason = "1c_mass_mailing"
                    changed = True
                if changed:
                    updated_count += 1

        if saved_count > 0 or updated_count > 0:
            self.db.commit()
            logger.info(f"Synced 1C events for {clean_email}: inserted={saved_count}, corrected={updated_count}")

        return saved_count

    def enrich_client_intel_from_1c_events(self, email: str, events: list[dict], company_name: str = None, lead_raw_payload: dict = None) -> ClientIntel:
        """
        Строит полноценное досье ClientIntel на основе реальной переписки из 1С:УНФ и полей карточки лида.
        """
        clean_email = email.lower().strip()
        meaningful_events = [e for e in (events or []) if not e.get("is_mass_mailing")]

        lead_notes = []
        if lead_raw_payload and isinstance(lead_raw_payload, dict):
            for fld, label in [
                ("НаименованиеКомпании", "Компания в 1С"),
                ("Комментарий", "Комментарий менеджера в 1С"),
                ("ОсновныеСведения", "Основные сведения в 1С"),
                ("ЗаметкиЗавершенияРаботы", "Итог работы в 1С"),
            ]:
                val = str(lead_raw_payload.get(fld) or "").strip()
                if val:
                    lead_notes.append(f"{label}: {val}")

        if not meaningful_events and not lead_notes:
            return self.db.query(ClientIntel).filter(ClientIntel.email == clean_email).first()

        # Формируем объединенный текст диалога для LLM
        dialog_lines = []
        if lead_notes:
            dialog_lines.append("КАРТОЧКА ЛИДА В 1С:\n" + "\n".join(lead_notes))
        for ev in meaningful_events:
            direction = "МЫ (LongWang) НАПИСАЛИ" if ev.get("is_outgoing") else "КЛИЕНТ НАПИСАЛ"
            dialog_lines.append(f"[{ev['date']}] {direction} (Тема: {ev['subject']} | Участники: {ev.get('participants','')}):\n{ev['content'][:1500]}\n")

        full_dialog = "\n---\n".join(dialog_lines)

        prompt = f"""Внимательно изучи переписку и карточку 1С по контакту {clean_email} ({company_name or 'Компания'}).
        Составь детальное структурированное досье по контакту и компании.

        ДАННЫЕ ИЗ 1С:
        {full_dialog[:12000]}

        Особое внимание:
        1. Извлеки реальное имя или Имя Отчество ЛПР клиента в поле extracted_person_name (ищи в заголовке Участники, в приветствии нашего менеджера к клиенту, в подписи клиента или в названии лида; НИКОГДА не ставь туда имя менеджера Артем/Азат/Сальман из нашей подписи!).
        2. Найди все конкретные артикулы оборудования, бренды (Kubler, SMC, Danfoss, Caterpillar, Lenze, Bosch Rexroth, Wilo, Atlas Copco, Festo, Hydac, Baluff и др.) и позиции в skus_and_amounts.
        3. Зафиксируй причину паузы или отказа (reason_deal_failed).
        4. Определи реальную роль контакта в client_type: если это продавец/дилер, приславший нам коммерческое предложение — укажи 'поставщик'; если это частная/нецелевая мелочь — 'нецелевой B2C'; иначе 'конечный заказчик', 'завод', 'дистрибьютор' или 'сервис'.
        """

        schema = {
            "type": "object",
            "properties": {
                "contact_summary": {
                    "type": "object",
                    "properties": {
                        "extracted_person_name": {"type": "string", "description": "Имя или Имя Отчество клиента, если упомянуто"},
                        "client_type": {"type": "string", "description": "конечный заказчик, завод, дистрибьютор, сервис, поставщик, нецелевой B2C"},
                        "interaction_history": {"type": "string", "description": "Что запрашивал, о чем договаривались"},
                        "reason_deal_failed": {"type": "string", "description": "Причина срыва или паузы"},
                        "next_action_recommendation": {"type": "string", "description": "Что предложить сейчас"},
                        "skus_and_amounts": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "sku": {"type": "string"},
                                    "amount": {"type": "string"}
                                },
                                "required": ["sku"]
                            }
                        }
                    },
                    "required": ["extracted_person_name", "client_type", "interaction_history", "reason_deal_failed", "skus_and_amounts"]
                },
                "company_summary": {
                    "type": "object",
                    "properties": {
                        "company_activity": {"type": "string"},
                        "cooperation_history": {"type": "string"},
                        "sales_potential": {"type": "string"}
                    },
                    "required": ["company_activity", "cooperation_history"]
                }
            },
            "required": ["contact_summary", "company_summary"]
        }

        try:
            logger.info(f"Generating enriched AI summary for {clean_email} based on {len(meaningful_events)} 1C events...")
            resp = llm_service._call_llm(prompt, schema=schema, request_type="client_enrichment_1c")
            summary_data = json.loads(resp)
        except Exception as e:
            logger.error(f"Failed to generate summary for {clean_email}: {e}")
            fallback_name = resolve_client_name("", None, full_dialog, email=clean_email, company_name=company_name or "")
            summary_data = {
                "contact_summary": {
                    "extracted_person_name": fallback_name,
                    "client_type": "производственное предприятие",
                    "interaction_history": full_dialog[:500],
                    "reason_deal_failed": "пауза в согласовании",
                    "skus_and_amounts": []
                },
                "company_summary": {
                    "company_activity": company_name or "Промышленность",
                    "cooperation_history": "Данные из 1С"
                }
            }

        ci = self.db.query(ClientIntel).filter(ClientIntel.email == clean_email).first()
        ct_summary = summary_data.get("contact_summary", {})
        skus = ct_summary.get("skus_and_amounts", [])

        # Validate extracted person name against OUR_STAFF_SIGNATURE_MARKERS / common first names
        raw_ext_name = ct_summary.get("extracted_person_name") or ""
        if raw_ext_name and extract_first_name(raw_ext_name):
            ct_summary["extracted_person_name"] = extract_first_name(raw_ext_name)
        else:
            ct_summary["extracted_person_name"] = resolve_client_name("", None, full_dialog, email=clean_email, company_name=company_name or "")

        resolved_type = ct_summary.get("client_type") or "производственное предприятие"
        if not ci:
            ci = ClientIntel(
                email=clean_email,
                company_name=company_name or "Компания",
                client_type=resolved_type,
                ai_summary=json.dumps(summary_data, ensure_ascii=False),
                skus_and_amounts=skus,
                updated_at=datetime.datetime.utcnow()
            )
            self.db.add(ci)
        else:
            ci.client_type = resolved_type
            if company_name and ci.company_name in ["Компания", "Неизвестная компания", None]:
                ci.company_name = company_name
            ci.ai_summary = json.dumps(summary_data, ensure_ascii=False)
            ci.skus_and_amounts = skus
            ci.updated_at = datetime.datetime.utcnow()

        self.db.commit()
        logger.info(f"Successfully enriched ClientIntel for {clean_email}: ЛПР='{ct_summary.get('extracted_person_name')}', Тип='{resolved_type}', SKUs={len(skus)}")
        return ci
