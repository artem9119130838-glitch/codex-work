# Итоги сессии: Прокси 1С:УНФ (ИНН), диагностика SMTP Hostland и резервный VLESS для сотрудников (03–04.12.2026)

## Краткий итог (1 абзац)
В сессии проверена связность до VPS `109.248.170.181`, работоспособность российского прокси `195.239.140.59:3128` и причина ошибки SMTP (код 25) при отправке почты `longwang.ru` из 1С. На сервере 1С настроен российский HTTP/HTTPS-прокси (`/opt/1cv8/x86_64/8.5.1.1150/conf/inetcfg.xml`) для восстановления заполнения по ИНН, служба `srv1cv8-8.5.1.1150.service` перезапущена. Для сотрудников Александры и Ирины разработан канонический скрипт [manage_3xui_vless.py](file:///C:/Codex/projects/server_ops/scripts/manage_3xui_vless.py), выпущены резервные ключи VLESS-Reality (`2053/tcp`) и подготовлена инструкция [VLESS_HAPP_INSTRUCTION.md](file:///C:/Codex/projects/server_ops/VLESS_HAPP_INSTRUCTION.md), а отчёт и инструменты выложены для Михаила в `wlissespanchame370-cyber/n8n_email_ai` (`docs/1c_vpn_ops/`, коммит `66a385a`). По `mail.hostland.ru` (`25/465/587/993`) 03.12 и 04.12 подтверждён обрыв трассировки с `109.248.170.181` после 8-го хопа `185.0.44.135` — результаты переданы в поддержку Hostland.

---

## Выполненные задачи и изменённые файлы
- **VPS (`109.248.170.181`) — Прокси 1С:УНФ (`8.5.1.1150`):**
  - Создан `/opt/1cv8/x86_64/8.5.1.1150/conf/inetcfg.xml` (`195.239.140.59:3128`, `bypassOnLocal="true"`, `bypassOnAddresses="127.0.0.1 localhost 10.10.0.* 192.168.*.* 109.248.170.181 *.bitrix24.ru"`), перезапущена служба `srv1cv8-8.5.1.1150.service`.
- **VPS (`3x-ui`, порт `2053`) — Резервный VLESS-Reality:**
  - Создан [manage_3xui_vless.py](file:///C:/Codex/projects/server_ops/scripts/manage_3xui_vless.py), выпущены ключи `alexandra` и `irina` (бэкап `x-ui.db.bak_20261203_113121`), порт `2053` проверен (`OK`).
  - Подготовлена инструкция [VLESS_HAPP_INSTRUCTION.md](file:///C:/Codex/projects/server_ops/VLESS_HAPP_INSTRUCTION.md), всё выгружено в `wlissespanchame370-cyber/n8n_email_ai` (`docs/1c_vpn_ops/`, коммит `66a385a`).
- **Диагностика `mail.hostland.ru` (`03.12` и `04.12`):**
  - Внешний IP `109.248.170.181`, порты `25/465/587/993` — `FAIL`, `curl` — таймаут 5 сек, `tracepath` — обрыв после 8-го хопа `185.0.44.135`.
- **Документация и реестры:**
  - Обновлены [INFRA_VPS_POLICY.md](file:///C:/Codex/codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md), [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) (`INC-2026-12-03`) и [SCRIPTS_CATALOG.md](file:///C:/Codex/codex_kb/SCRIPTS_CATALOG.md).

---

## Открытые вопросы и следующие шаги
1. **Таймауты Битрикс24 от VPS (`109.248.170.181`):** диагностировать, почему Битрикс24 сбрасывает запросы от VPS по таймауту (сеть/маршрут/WAF/прокси `inetcfg.xml` или `curl`/Python).
2. **Почта `mail.hostland.ru`:** дождаться ответа Hostland по трассировке `04.12.2026` либо настроить проброс через РФ-прокси Бориса (`195.239.140.59:3128`).
3. **Happ (VLESS) у сотрудниц:** подтвердить успешное подключение Александры и Ирины.

---

## Промпт для продолжения (в новой сессии)
```text
Продолжаем диагностику сетевой связности VPS 109.248.170.181 (см. .ai/SESSION_SUMMARY.md и codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md). Битрикс24 начал сбрасывать запросы с VPS по таймауту — нужно проверить маршрут, SSL/таймауты до портала Битрикс24 и исключения прокси, а также статус ответа Hostland по mail.hostland.ru. Соблюдай pre-flight дисциплину: сначала read-only диагностика, любые изменения на VPS — только после согласования плана в режиме --dry-run.
```
