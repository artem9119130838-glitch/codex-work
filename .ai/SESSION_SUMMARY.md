# Итоги сессии: Маршрутизация Битрикс24, 1С:Диалог и обратимый почтовый туннель Hostland на VPS (04.12.2026)

## Краткий итог (1 абзац)
В сессии диагностирован и устранён обрыв сетевой связности VPS `109.248.170.181` до российских сервисов (`*.bitrix24.ru`, `1cdialog.com`, `mail.hostland.ru`). На VPS развёрнут локальный маршрутизирующий Squid (`:3129`, закрыт `iptables`, направляет через `195.239.140.59:3128` только `.bitrix24.ru`, `.1c.ru` и `.1cdialog.com`, не затрагивая зарубежные API) и подключён ко всем Docker-сервисам (`n8n`, `n8n-eng`, `wecom-bitrix-gateway`, `onec_sync_daemon`), `crontab` и `1С:УНФ`. Восстановлена работа 1С:Диалог (найдено расхождение `ConfLocation=/opt/1cv8/conf`, добавлены `inetcfg.xml` и `HTTPS_PROXY` в `override.conf`), а для почты `mail.hostland.ru` (`465/587/993/995`) поднят полностью обратимый `hostland-mail-tunnel.service` — все контуры проверены и работают штатно.

---

## Выполненные задачи и изменённые файлы
- **VPS (`109.248.170.181`) — Маршрутизатор Squid (`:3129`):**
  - Настроен `/etc/squid/squid.conf` (`cache deny all`, `cache_mem 8 MB`, доступ только с `127.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` + правила `iptables`).
  - Подключены `n8n`, `n8n-eng`, `wecom-bitrix-gateway`, `onec_sync_daemon` (`docker-compose.yml` / `.env` с бэкапами `.bak_20261204`) и `crontab`.
- **VPS — 1С:Диалог (`1cdialog.com`):**
  - Скопирован `inetcfg.xml` в фактический `ConfLocation` (`/opt/1cv8/conf/inetcfg.xml`), добавлены `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` в `/etc/systemd/system/srv1cv8-8.5.1.1150.service.d/override.conf`, перезапущена `srv1cv8-8.5.1.1150.service`.
- **VPS — Почтовый туннель `mail.hostland.ru` (обратимый):**
  - Развёрнут `hostland-mail-tunnel.service` (`/usr/local/bin/hostland_mail_tunnel.py`, порты `465, 587, 993, 995` на `127.0.0.1` и `172.17.0.1`), привязан `mail.hostland.ru` в `/etc/hosts` (`# hostland-tunnel-temp`) и `extra_hosts` в `n8n`/`n8n-eng`.
- **Тест `app.run_daily_reactivation` (`--limit 2 --cold-limit 1`):**
  - IMAP Hostland отработал штатно (зафиксированы отправка и ответ), генерация новых черновиков остановлена суточными лимитами DeepSeek (`50/50`) и Gemini Free Tier (`429`/`400`) на `2026-12-04`.
- **Документация в репозитории:**
  - Обновлены [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md) и [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) (`INC-2026-12-03`).

---

## Lessons Learned
- В `1С:Предприятие 8.5.1.1150` параметр `ConfLocation=/opt/1cv8/conf` в `conf.cfg` переопределяет каталог настроек: `inetcfg.xml` должен лежать в `/opt/1cv8/conf/`, а для подсистемы 1С:Диалог (`rphost`) дополнительно нужен `HTTPS_PROXY` в systemd `override.conf`.
- При `docker-compose 1.25.0` директива `host.docker.internal:host-gateway` не поддерживается — для доступа bridge-контейнеров к хостовым сервисам используется шлюз `172.17.0.1`.

---

## Промпт для продолжения (в новой сессии)
```text
Проверь статус ответа поддержки Hostland по прямому маршруту с VPS 109.248.170.181 до mail.hostland.ru и при необходимости выполни откат hostland-mail-tunnel.service по регламенту codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md, а также проверь квоты LLM для app.run_daily_reactivation. Соблюдай pre-flight дисциплину: сначала read-only диагностика, любые изменения на VPS — только после согласования плана в режиме --dry-run.
```
