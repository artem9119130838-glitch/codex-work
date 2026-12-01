# Реестр архивных версий скриптов lead_reactivation

В данном каталоге сохраняются полные рабочие снимки боевых скриптов перед модификацией по правилу **Snapshot Before Edit Guard**.

| Файл архива | Дата | Исходный скрипт | Описание состояния |
|---|---|---|---|
| `2026-10-03_run_daily_reactivation_v1_before_sbis.py` | 03.10.2026 | `run_daily_reactivation.py` | Базовая версия конвейера реанимации до интеграции сквозного СБИС-скоринга и антиспам-фильтров активных диалогов. |
| `2026-10-04_run_daily_reactivation_v2_before_quote_and_company_fix.py` | 04.10.2026 | `run_daily_reactivation.py` | Версия v2.0 со СБИС-скорингом перед ликвидацией багов ложных цитат Артёма, грязных названий компаний и фантомных КП. |
| `2026-10-04_test_pilot_reactivation_v1_before_quote_and_company_fix.py` | 04.10.2026 | `test_pilot_reactivation.py` | Исходная вспомогательная библиотека перед исправлением clean_company_name, get_last_incoming_email_details и Quality Gate. |
| `2026-10-07_llm_service_v1_before_framework_fix.py` | 07.10.2026 | `app/services/llm_service.py` | Снимок перед внедрением Value-Driven B2B Framework, ликвидацией скидок 10% и дедлайнов. |
| `2026-10-07_run_daily_reactivation_v3_before_framework_fix.py` | 07.10.2026 | `app/run_daily_reactivation.py` | Снимок перед интеграцией Intent Classification Gate и проверки активных заказов. |
| `2026-10-07_test_pilot_reactivation_v2_before_framework_fix.py` | 07.10.2026 | `scripts/test_pilot_reactivation.py` | Снимок перед ограничением срока КП 45 днями и Quality Gate 3. |
| `2026-11-26_llm_service_v2_before_cold_leads_overhaul.py` | 26.11.2026 | `app/services/llm_service.py` | Снимок перед модернизацией генерации для старых/холодных лидов 1С (устранение спам-клонов SMC/Danfoss/Caterpillar). |
| `2026-11-26_run_daily_reactivation_v4_before_cold_leads_overhaul.py` | 26.11.2026 | `app/run_daily_reactivation.py` | Снимок конвейера перед внедрением ротации статей Приоритета 1 и расширением квоты до 10 лидов. |
| `2026-12-01_run_daily_reactivation_v5_before_1c_events_integration.py` | 01.12.2026 | `app/run_daily_reactivation.py` | Снимок до интеграции `OnecEventsService`, фикса имен ЛПР, тем и фильтрации ролей. |
| `2026-12-01_llm_service_v3_before_import_and_greeting_fix.py` | 01.12.2026 | `app/services/llm_service.py` | Снимок до устранения импорта `scripts.test_pilot_reactivation` и доработки промпта/приветствий. |
| `2026-12-01_email_composer_v1_before_subject_and_guard_fix.py` | 01.12.2026 | `app/services/email_composer.py` | Снимок до фикса `format_b2b_subject` (холодные `Re:`, обрезка `для`), имен и Pre-Draft Guard. |
| `2026-12-01_onec_events_service_v1_before_odata_filter_fix.py` | 01.12.2026 | `app/services/onec_events_service.py` | Снимок до удаления `eq true` из OData `$filter` и добавления классификации поставщиков/цитат. |
| `2026-12-01_ingest_1c_cold_leads_v1_before_lead_enrichment_fix.py` | 01.12.2026 | `scripts/ingest_1c_cold_leads.py` | Снимок до исправления маппинга полей `Catalog_Лиды` и проверки `Document_Событие`. |
| `2026-12-01_scripts_duplicate_run_daily_reactivation.py` | 01.12.2026 | `scripts/run_daily_reactivation.py` | Удаленный дубль боевого `app/run_daily_reactivation.py` (Single-Script Invariant). |
| `vps_current_*.py` | 07.10.2026 | VPS production mirror | Зеркальные копии боевых файлов, снятые прямо с контейнера VPS перед деплоем исправлений. |
