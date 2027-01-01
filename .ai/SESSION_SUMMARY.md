# Сводка сессии (2026-12-21 — 2027-01-01)

## Краткий итог (1 абзац)
В данной сессии актуализирован и восстановлен конвейер автоматической реанимации лидов 1С (`projects/lead_reactivation`) на VPS: на сервер задеплоена актуальная версия `app/` и пересобран контейнер `onec_sync_daemon`, проведены `--dry-run` и два боевых прогона по 10 черновиков (21 и 26 декабря 2026 г.), а также выявлена и устранена причина срыва утреннего `cron` 22–26 декабря (исчерпание лимита DeepSeek `20/20` почасовым `run_summaries_batch` на фоне гео-блокировки Gemini). Работа завершена стабильным сохранением черновиков в `Drafts` (`sales@longwang.ru`), обновлением лимитов в `llm_service.py` до `100/200` и фиксацией антирецидивного инцидента в `LEAD_REACTIVATION_POLICY.md`.

---

## Выполненные задачи и артефакты
1. **Деплой и актуализация `onec_sync_daemon` на VPS (`2026-12-21`):**
   - В контейнере работала устаревшая 582-строчная версия `run_daily_reactivation.py` без `--dry-run`, `--max-daily-drafts` и `--active-limit`. Код `app/` синхронизирован на VPS (`/root/n8n_email_ai/app`), контейнер пересобран (актуальные 1014 строк).
   - Выполнен `--dry-run` (`164 483` токенов `deepseek-chat`) и боевой прогон на **10 черновиков** (`326 388` токенов, ~$0.05).
2. **Расследование и устранение срыва утренних черновиков в `cron` (`2026-12-26`):**
   - По `/var/log/reactivation_cron.log` установлено, что почасовой `run_summaries_batch` сжигал лимит саммари DeepSeek (`20/20`) до `09:00`, а Gemini в контейнере падал с `400 User location is not supported` / `404` (`gemini-2.5-flash-lite`), из-за чего утренний `run_daily_reactivation` падал с `Exhausted all configured LLM providers`.
   - В [llm_service.py](file:///C:/Codex/projects/lead_reactivation/app/services/llm_service.py#L486-L496) суточные лимиты DeepSeek увеличены с `20/50` до **`100` (саммари) / `200` (всего)**, контейнер `onec_sync_daemon` пересобран.
   - В `crontab` на VPS отключён почасовой `run_summaries_batch` (бэкап `/tmp/crontab.bak_20261226`).
   - Проведён боевой прогон на **10 черновиков** в `Drafts` (`114 335` токенов `deepseek-chat`, ~$0.017).
3. **Документация и антирецидивный лог:**
   - Обновлён [LEAD_REACTIVATION_POLICY.md](file:///C:/Codex/projects/lead_reactivation/LEAD_REACTIVATION_POLICY.md) (лимиты `100/200` и запись об инциденте 22–26.12.2026).

---

## Lessons Learned (Критические уроки)
* **Разделение квот `run_summaries_batch` и `run_daily_reactivation`:** нельзя запускать фоновый `run_summaries_batch` каждый час на общем суточном счётчике DeepSeek, пока резервный Gemini в контейнере недоступен.
* **Права `docker exec` в `onec_sync_daemon`:** ручные запуски `run_daily_reactivation` нужно выполнять от root (`docker exec -u 0 onec_sync_daemon ...`), так как под `appuser` (UID 1000) таймаутится соединение к `mail.hostland.ru:993` и нет прав на запись в `/app/logs/`.
* **Контроль версии в Docker-образе:** `onec_sync_daemon` собирается через `COPY . .` (без bind-mount `app/`), поэтому после правок кода в `projects/lead_reactivation/app/` обязателен пересбор сервиса `onec_sync`.

---

## Промпт продолжения (Handoff Prompt)
> Перед началом работы проверь актуальность правил (`AGENTS.md`) и ознакомься с [LEAD_REACTIVATION_POLICY.md](file:///C:/Codex/projects/lead_reactivation/LEAD_REACTIVATION_POLICY.md). Проверь логи утреннего `cron` (`/var/log/reactivation_cron.log`) на VPS и состояние `Drafts` в `sales@longwang.ru`; при исчерпании пула новых контактов в `clients_intel` подготовь пачку из 10–100 холодных лидов через `py projects/lead_reactivation/scripts/ingest_1c_cold_leads.py --dry-run`.
