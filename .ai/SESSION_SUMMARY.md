# Итоги сессии: Диагностика WireGuard / Keenetic для Gemini и подготовка к смене IP VPS (01–02.12.2026)

## Краткий итог (1 абзац)
В сессии проведена сквозная диагностика канала WireGuard на VPS (`109.248.170.181`) и роутера Keenetic Hero 4G (`192.168.1.1`) из-за неработающего Google Gemini. Установлено, что туннель `Wireguard1` исправен (58 мс, 0% потерь, утечек IPv6 нет), но Google ограничил сам казахский IP `109.248.170.181` (`AS203087`) для авторизованных сессий Gemini («Gemini недоступен в вашей стране» даже в `Policy1`). Расширен список `domain-list5` на Keenetic, подготовлен запрос в поддержку хостинга на дополнительный IP (через `SNAT` без правки клиентских конфигов) и оформлено ТЗ для Михаила по подготовке к возможному переезду VPS. Сессию можно продолжать после ответа хостинга по дополнительному IP или получения инвентаризации от Михаила.

---

## Выполненные задачи и изменённые файлы
- **Роутер Keenetic (`192.168.1.1`):** расширен `object-group fqdn domain-list5` (+13 доменов Google AI/API) и сохранена конфигурация (`system configuration save`).
- **Документация и регламенты:**
  - [MIKHAIL_VPS_MIGRATION_PREP.md](file:///C:/Codex/codex_kb/30_runbooks/MIKHAIL_VPS_MIGRATION_PREP.md) — ТЗ для Михаила по выносу адресов, аудиту БД/cron и smoke-check перед возможным переездом VPS.
  - [ROUTER_AND_VPN.md](file:///C:/Codex/codex_kb/10_assets/ROUTER_AND_VPN.md) — обновлён состав `domain-list5` и статус `dns-proxy`.
  - [VICTUS_HARDWARE_POLICY.md](file:///C:/Codex/codex_kb/20_domains/hardware_victus/VICTUS_HARDWARE_POLICY.md) — зафиксирован рецидив GeoIP-блокировки `109.248.170.181` и ограничение RAM Keenetic Hero 4G (112/131 МБ) для Xray/VLESS.
  - [INCIDENTS_LOG.md](file:///C:/Codex/codex_kb/00_control/INCIDENTS_LOG.md) — добавлен инцидент `INC-2026-12-01-03`.
  - [README.md](file:///C:/Codex/codex_kb/30_runbooks/README.md) — зарегистрирован новый ранбук `MIKHAIL_VPS_MIGRATION_PREP.md`.

---

## Lessons Learned
- **Проверка `curl` без авторизации обманчива:** `curl https://gemini.google.com/app` с `109.248.170.181` отдаёт `HTTP 200` (экран Sign in), но авторизованные сессии и мобильный клиент с этого IP Google блокирует сообщением «Gemini недоступен в вашей стране» (подтверждено на `OnePlus` в `Policy1`).
- **Keenetic Hero 4G не тянет Xray/VLESS (Happ):** на роутере занято 112 из 131 МБ RAM, поэтому ставить `XKeen`/`xray-core` на него нельзя — для Gemini используется либо Happ (`Geodema EU`), либо дополнительный IP на VPS с `iptables SNAT` (тогда клиентские конфиги, роутер, 1С и скрипты менять не нужно).
- **Риск переезда VPS целиком:** перед любым переносом сервера обязателен «стоп-кран» для `cron` и `n8n` до финального дампа `marketing_db`, чтобы не допустить повторной генерации черновиков, дублей в Б24 и слива токенов LLM.

---

## Промпт для продолжения (в новой сессии)
```text
Продолжаем задачу по дополнительному IP на VPS (109.248.170.181) и подготовке к возможному переезду: проверь ответ хостинга / список зависимостей от Михаила (см. codex_kb/30_runbooks/MIKHAIL_VPS_MIGRATION_PREP.md и codex_kb/20_domains/infra_vps/INFRA_VPS_POLICY.md). Соблюдай pre-flight дисциплину и перед любыми изменениями на VPS или в конфигах выведи план в режиме --dry-run на согласование.
```
