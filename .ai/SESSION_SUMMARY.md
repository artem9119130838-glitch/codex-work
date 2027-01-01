# Сводка сессии (2026-12-04 — 2026-12-05, закрытие 2027-01-01)

## Итог сессии (1 абзац)
Проведена диагностика прямого маршрута с VPS `109.248.170.181` до почтового сервера Hostland (`mail.hostland.ru` / `185.26.123.233`) и проверка квот LLM для конвейера реактивации `app.run_daily_reactivation` в `onec_sync_daemon`. После подтверждения поддержки Hostland и повторной проверки `mtr` (ICMP и TCP `993` — `0.0% Loss`, `RTT ~61–63 ms`) выполнен штатный откат временного туннеля `hostland-mail-tunnel.service` с пересозданием контейнеров `n8n` и `n8n-eng` без удаления сетей, а файлы туннеля сохранены в резерве на VPS и в репозитории. Почтовая инфраструктура переведена обратно на прямой маршрут и проверена, сессия завершена.

## Выполненные задачи (подтверждённые факты)
- **Диагностика и откат `hostland-mail-tunnel.service` (04–05.12.2026):**
  - Выполнена проверка прямого маршрута `mtr` (ICMP и TCP `993` до `185.26.123.233` — `0.0% Loss`), TLS-хендшейка и баннеров `993`/`465`/`587`, а также прямого IMAP-логина (`i_li@longwang.ru`, `sales@longwang.ru`).
  - Выполнен откат на VPS `109.248.170.181`: созданы бэкапы `/etc/hosts.bak_hostland_tunnel` и `docker-compose.yml.bak_hostland_tunnel` (`n8n`, `n8n-eng`), удалена запись `# hostland-tunnel-temp` из `/etc/hosts` и `mail.hostland.ru:172.17.0.1` из `extra_hosts`, контейнеры пересозданы через `docker-compose up -d --force-recreate`, служба `hostland-mail-tunnel.service` отключена (`systemctl disable --now`).
  - Выполнена post-failure верификация резолва `mail.hostland.ru -> 185.26.123.233` на хосте и в контейнерах `n8n`, `n8n-eng`, `onec_sync_daemon`, а также прямого TLS-подключения к портам `993` и `465`.
- **Резерв и документация:**
  - Зеркалированы резервные файлы [hostland_mail_tunnel.py](file:///C:/Codex/scripts/vps/hostland_mail_tunnel.py) и [hostland-mail-tunnel.service](file:///C:/Codex/scripts/vps/hostland-mail-tunnel.service), зарегистрированы в [VPS_SCRIPTS_MANIFEST.md](file:///C:/Codex/scripts/vps/VPS_SCRIPTS_MANIFEST.md).
  - Обновлены [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md#L618-L634) (`INC-2026-12-03`) и [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md).
- **Срез квот LLM для `app.run_daily_reactivation` (на момент проверки 04.12.2026):**
  - В контейнере `onec_sync_daemon` (`LLM_PROVIDER=deepseek`): ключ DeepSeek (`sk-dbd...0082`) был `ACTIVE (200)` с балансом `0.76 USD`; 3 ключа Gemini возвращали `429` (квота исчерпана), 1 ключ Gemini — `401` (`API key not valid`). *Требуется актуальная перепроверка на текущую дату.*

## Открытые задачи и наблюдения
- При необходимости перепроверить текущий баланс DeepSeek и статус ключей Gemini через канонический скрипт `py projects/metabase_analytics/scripts/audit_llm_keys.py --db-sync`.

## Промпт для следующей сессии
> На старте проверь размер и целостность [AGENTS.md](file:///C:/Codex/AGENTS.md), подтяни обновления из `origin/master` и для проверки квот LLM или состояния VPS используй [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md) и `audit_llm_keys.py`. Соблюдай pre-flight дисциплину контура и перед любыми изменениями на сервере или в БД согласуй план в режиме `--dry-run`.
