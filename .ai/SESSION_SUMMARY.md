# Итог сессии (2026-12-28)

## Краткий итог (1 абзац)
В ходе сессии на VPS (`109.248.213.211`) подтянут коммит `423c2b9` из `mikhail-origin/main` в боевой контур `/home/mikhail/tender-rag-api` с перезапуском `tender-rag-api-prod` и `tender-worker-prod`, а также настроен и проверен единый автодеплой через `/usr/local/bin/deploy-tender.sh` (cron каждые 2 минуты и webhook на порту `9876`). При проверке выявлено и устранено зависание однопоточного `tender-webhook-deploy.service` в `CLOSE-WAIT`, а также зафиксирован ответ `503` (`Gemini API returned HTTP 400`) на `http://127.0.0.1:8000/health`.

---

## Выполненные задачи и артефакты (Свершившиеся факты)
1. **Деплой `423c2b9` в `/home/mikhail/tender-rag-api`:**
   - Выполнен `git pull mikhail-origin main` (`ea88f97..423c2b9`, Fast-forward) и перезапущены `tender-rag-api-prod` и `tender-worker-prod`.
2. **Настройка единого автодеплоя Tender RAG на VPS:**
   - Обновлён `/usr/local/bin/deploy-tender.sh` (бэкап `/usr/local/bin/deploy-tender.sh.bak`): `git fetch`/`git pull --ff-only mikhail-origin main`, проверка синтаксиса `py_compile`, `--build` при изменении `requirements*`/`Dockerfile*`/`docker-compose*`, иначе `docker restart tender-rag-api-prod tender-worker-prod`, лог `/var/log/tender-deploy.log`.
   - Обновлён `crontab` (бэкап `/tmp/crontab.bak`): задача `*/2 * * * *` переключена со старого `/root/tender-rag-api/scripts/auto_deploy.sh` на `/usr/local/bin/deploy-tender.sh` (`flock` + `timeout 300`).
   - Перезапущен `tender-webhook-deploy.service` (порт `9876` теперь отдаёт `200 OK`).
3. **Документация и реестр инцидентов:**
   - В [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md) добавлен раздел 15 с описанием автодеплоя Tender RAG.
   - В [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) зафиксирован инцидент `INC-2026-12-28` (зависание `:9876`, рассинхрон путей автодеплоя, `503` Gemini API).

---

## Незавершённые вопросы / Рекомендации
- Проверить причину `HTTP 400` от Gemini API в `/home/mikhail/tender-rag-api` (`http://127.0.0.1:8000/health` отдавал `503`).
- При желании перевести `/opt/scripts/tender_webhook_deploy.py` на `ThreadingHTTPServer` или ограничить доступ к порту `9876` в `ufw`, чтобы внешние сканеры не вешали однопоточный обработчик.

---

## Lessons Learned
- Однопоточный `http.server.HTTPServer` на публичном `0.0.0.0:9876` блокируется при `CLOSE-WAIT` от сканеров; при локальных проверках `curl` на VPS с настроенным `HTTP_PROXY` в `crontab`/окружении необходимо использовать `--noproxy '*'`.

---

## Промпт для следующей сессии (Handoff)
Продолжи работу по контуру VPS и Tender RAG согласно `AGENTS.md`, [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md) и [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) (`INC-2026-12-28`): проверь причину `503` (`Gemini API returned HTTP 400`) на `http://127.0.0.1:8000/health` в `/home/mikhail/tender-rag-api` и при необходимости согласуй перевод webhook `:9876` на `ThreadingHTTPServer` или закрытие порта файрволом после `--dry-run` диагностики.
