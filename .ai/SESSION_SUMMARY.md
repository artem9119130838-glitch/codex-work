# Итоги сессии: Стабилизация конвейера реанимации 1С (01.12) и сетевой/почтовый обход блокировок VPS в Казахстане (04.12.2026)

## Краткий итог (1 абзац)
В ходе работ устранены системные сбои конвейера `lead_reactivation` (скрытый `HTTP 400` в 1С OData, отрыв `app/run_daily_reactivation.py` от `OnecEventsService`, заглушки `'Контактное лицо'`, битые темы `Re:`/`...для`, неверная атрибуция цитат, мертвый код шагов 2–6 и аудит перерасхода токенов `llm_usage_logs`), после чего изменения задеплоены в `onec_sync_daemon` с генерацией 11 валидных черновиков. Параллельно в контуре VPS `109.248.170.181` (Казахстан) диагностирована и устранена остановка работающих движков (`n8n`, `n8n-eng`, `wecom-bitrix-gateway`, `onec_sync_daemon`, `1С:Диалог`), вызванная блокировкой доступа с казахстанского IP к `mail.hostland.ru`, `*.bitrix24.ru` и `1cdialog.com`: развёрнут маршрутизатор Squid (`:3129`), исправлен `ConfLocation=/opt/1cv8/conf` для `1С:Диалог` и поднят обратимый туннель `hostland-mail-tunnel.service`.

---

## Выполненные задачи и изменённые файлы

1. **Конвейер реанимации `lead_reactivation` (01.12.2026, коммит `801d920` + [LEAD_REACTIVATION_POLICY.md](file:///C:/Codex/projects/lead_reactivation/LEAD_REACTIVATION_POLICY.md)):**
   - [onec_events_service.py](file:///C:/Codex/projects/lead_reactivation/app/services/onec_events_service.py): убраны `eq true` и `params=` из `$filter=substringof(...)` (устранен `HTTP 400`), добавлены сортировка в Python, фильтрация ролей/B2C (`classify_correspondence`), разграничение направлений по `ВходящееИсходящееСобытие` и `Document_МассоваяРассылка`, а также единая `extract_best_historical_quote()`.
   - [email_composer.py](file:///C:/Codex/projects/lead_reactivation/app/services/email_composer.py) и [llm_service.py](file:///C:/Codex/projects/lead_reactivation/app/services/llm_service.py): разделены входящие/исходящие блоки в `resolve_client_name()`, добавлены нормализация омоглифов, разбор латиницы и локальной части email, исправлены `clean_company_name()` и `format_b2b_subject(..., is_cold=...)`, внедрен `validate_draft_before_save()` (Pre-Draft Guard) и удален сломанный импорт из `scripts.test_pilot_reactivation`.
   - [run_daily_reactivation.py](file:///C:/Codex/projects/lead_reactivation/app/run_daily_reactivation.py) и [ingest_1c_cold_leads.py](file:///C:/Codex/projects/lead_reactivation/scripts/ingest_1c_cold_leads.py): встроена проверка `OnecEventsService` в боевой пайплайн, исправлен отступ шагов 2–6 (ранее недостижимых после `continue`), убрана заглушка `'Контактное лицо'`, удален дубликат `scripts/run_daily_reactivation.py`.
   - Задеплоено в `onec_sync_daemon:/app/`, сгенерировано и проверено 11 черновиков с PDF-вложением и `In-Reply-To`; в `llm_usage_logs` выявлен перерасход токенов из-за ошибок `gemini-3.5-flash` и ежечасного `run_summaries_batch`.

2. **VPS (`109.248.170.181`, Казахстан) — Восстановление связности движков и почты Hostland (03–04.12.2026, коммиты `ac8cfb4`, `7e7532c`):**
   - **Маршрутизатор Squid (`:3129`):** настроен `/etc/squid/squid.conf` (`cache deny all`, доступ только с локальных и Docker-подсетей + `iptables`), направляющий `.bitrix24.ru`, `.1c.ru` и `.1cdialog.com` через `195.239.140.59:3128` и подключенный к `n8n`, `n8n-eng`, `wecom-bitrix-gateway`, `onec_sync_daemon`, `crontab` и `1С:УНФ`.
   - **1С:Диалог (`1cdialog.com`):** скопирован `inetcfg.xml` в `/opt/1cv8/conf/`, добавлен `HTTPS_PROXY` в `systemd` `override.conf`, перезапущена `srv1cv8-8.5.1.1150.service`.
   - **Обратимый почтовый туннель `mail.hostland.ru`:** развёрнут `hostland-mail-tunnel.service` (`465, 587, 993, 995` на `127.0.0.1` и `172.17.0.1`), прописан `mail.hostland.ru` в `/etc/hosts` и `extra_hosts` контейнеров `n8n`/`n8n-eng`.
   - Зафиксировано в [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md) и [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) (`INC-2026-12-03`).

---

## Lessons Learned
- В 1С OData конструкция `substringof('...', СписокУчастников)` должна передаваться напрямую в URL **без `eq true` и без URL-кодирования `params=`**, иначе парсер 1С возвращает `HTTP 400`, а тихая проверка `if r.status_code == 200:` маскирует отказ.
- Блокировка почтового провайдера (`mail.hostland.ru`) по GeoIP Казахстана на VPS полностью останавливает все почтовые и CRM-движки: в таких случаях используется обратимый локальный туннель `hostland-mail-tunnel.service` (с доступом Docker через шлюз `172.17.0.1`) до ответа поддержки провайдера.
- В `1С:Предприятие 8.5.1.1150` фактический `ConfLocation=/opt/1cv8/conf` переопределяет каталог настроек (`inetcfg.xml`), а для `1С:Диалог` требуется явный `HTTPS_PROXY` в `override.conf`.

---

## Промпт для продолжения (в новой сессии)
```text
Проверь статус ответа поддержки Hostland по прямому маршруту с VPS 109.248.170.181 до mail.hostland.ru и при снятии блокировки выполни откат hostland-mail-tunnel.service по регламенту codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md. Также проверь суточные квоты LLM и оптимизацию расхода токенов (ошибки gemini-3.5-flash и частоту run_summaries_batch) для app.run_daily_reactivation согласно LEAD_REACTIVATION_POLICY.md. Соблюдай pre-flight дисциплину: сначала read-only диагностика, любые изменения на VPS — только после согласования плана в режиме --dry-run.
```
