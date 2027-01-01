# План смены IP-адреса VPS (`109.248.170.181` → `109.248.213.211`)

> **Статус:** Этапы 1–6 выполнены (15–16.12.2026); ожидается закрытие 2 блокеров перед Этапом 7 и удалением старого IP.  
> **Тикет хостера:** `gohost.kz` `#428959 - 220261215` (`support@gohost.kz`). Оба IP временно активны на `eth0` параллельно.  
> **Предусловие (выполнено 15.12.2026):** Прокси/сторонние VPN (`3x-ui`, `mtproto-proxy`, `openvpn`) удалены с сервера; в `/etc/wireguard/clients/` созданы 9 чистых конфигов (`MacBook`, `Victus`, `Saule`, `Irina`, `Alexander`, `Mikhail`, `Home_Router`, `iPhone17_Anzhelika`, `OnePlus15_Artem`).
>
> **Текущие блокеры перед удалением `109.248.170.181` (проверено 21.12.2026):**
> 1. `n8n.longwang.kz` на `8.8.8.8` по-прежнему резолвится в `109.248.170.181` (нужно обновить A-запись в PS.kz).
> 2. Ожидается подтверждение от Михаила Денисова по обновлению WeCom (`Callback URL` / `Trusted IP`), Google Apps Script (`VPS_API_BASE_URL`) и GitHub Webhook `:9876`.
>
> **Важный нюанс по 1С без VPN:** подключение «На сервере 1С:Предприятия» возвращает клиенту внутренний hostname `server` и не работает в РФ без VPN или записи в `hosts`. Для работы без VPN нужно использовать режим **«На веб-сервере»** (`https://artem.medianasoft.spb.ru/unf`).

---

## 0. Вопросы на утверждение перед стартом
1. **Окно простоя:** в какое время меняем IP у `gohost.kz` (заложить 30–60 минут на переключение)?
2. **Доступ к DNS 3 доменов (где именно менять A-записи):**
   - `artem.medianasoft.spb.ru` — DNS-серверы `ns1.medianasoft.spb.ru` / `ns2.medianasoft.spb.ru` / `ns1.borich.spb.ru` (**нужен контакт с Medianasoft**).
   - `n8n.3develop.ru` — панель DNS домена `3develop.ru` (**у кого доступ?**).
   - `n8n.longwang.kz` — панель DNS домена `longwang.kz` (**у кого доступ?**).
3. **WireGuard `Endpoint` для 9 клиентов:** прописываем `<НОВЫЙ_IP>:51820` или поддомен (например, `vpn.longwang.kz:51820`)?
4. **Доступ к внешним консолям:** есть ли вход в личный кабинет `gohost.kz` (VNC-консоль), в админку WeCom и в Google Apps Script (таблица Александры)?
5. **SSH-безопасность:** отключаем ли `PasswordAuthentication no` на новом IP (оставить только ключ `id_ed25519_wlisses`)?

---

## 1. Что НЕ сломается (остаётся без изменений)
- Базы данных 1С (`unf`, `buh`), сервер 1С (`srv1cv8*`), `Apache`, `pgvector-db` (`10.10.0.1:5433`), `unbound` (`10.10.0.1:53`), `RabbitMQ`.
- Внутренние подключения **Metabase** к БД на этом же сервере (`127.0.0.1` / `10.10.0.1`).
- Воркфлоу `n8n`, которые обращаются к 1С по домену `artem.medianasoft.spb.ru` (заработают автоматически после обновления DNS).

---

## 2. Пошаговый план миграции

### Этап 1. Финальная проверка до заявки в `gohost.kz` (режим чтения / `--dry-run`)
1. Проверить внутри SQLite баз `n8n` (`/Storage/docker/n8n/n8n_data/database.sqlite`) и `n8n-eng` (`/Storage/docker/n8n-eng/n8n_data/database.sqlite`), есть ли ноды с жёстко зашитым `109.248.170.181`.
2. Проверить в Битрикс24 и GitHub наличие вебхуков, смотрящих на `109.248.170.181` (включая автодеплой `tender-rag-api` `:9876`).
3. Сделать `dry-run` прогон замены IP в `C:\Codex` через `py config/infra_management/scripts/mass_replace.py`.

### Этап 2. Замена IP у хостера `gohost.kz`
1. Ответить в тикет `#428959` (подтвердить отключение сторонних VPN и запросить замену IP).
2. Получить `<НОВЫЙ_IP>` от поддержки.
3. Если сеть на сервере не поднялась — зайти в **VNC-консоль `gohost.kz`**, обновить IP в `/etc/network/interfaces` (строка 7: `address <НОВЫЙ_IP>`), перезапустить сеть (`systemctl restart networking`).
4. Проверить доступность `ssh -i ~/.ssh/id_ed25519_wlisses root@<НОВЫЙ_IP>` с провайдеров РФ (`Дом.ру`, `Ростелеком`, `Tele2`).

### Этап 3. Обновление DNS (3 домена)
Обновить A-запись `109.248.170.181` → `<НОВЫЙ_IP>` у соответствующих держателей DNS:
1. **`artem.medianasoft.spb.ru`** → запрос админам **Medianasoft** (`ns1.medianasoft.spb.ru`). *(Критично для OData 1С и веб-клиента!)*
2. **`n8n.3develop.ru`** → в DNS-панели домена `3develop.ru`.
3. **`n8n.longwang.kz`** → в DNS-панели домена `longwang.kz`.

### Этап 4. Обновление конфигов на VPS
1. **`WireGuard` (`/etc/wireguard/clients/*.conf`):** массово заменить `Endpoint = 109.248.170.181:51820` на `<НОВЫЙ_IP>:51820` (или поддомен) во всех 9 файлах.
2. **`WeCom Gateway` (`/opt/wecom-bitrix-gateway/`):**
   - `.env` (`NO_PROXY`), `app/core/config.py` (`PUBLIC_GATEWAY_URL`).
   - Перезапустить контейнер `wecom-bitrix-gateway`.
3. **`n8n`, `n8n-eng`, `onec_sync_daemon`:**
   - Обновить `NO_PROXY` в `/Storage/docker/n8n/docker-compose.yml`, `/Storage/docker/n8n-eng/docker-compose.yml`, `/root/n8n_email_ai/.env`.
   - При наличии голого IP в нодах `n8n` — обновить адреса в интерфейсе `n8n` и перезапустить контейнеры.
4. **`SSH` (`/etc/ssh/sshd_config`):** установить `PasswordAuthentication no` и перезапустить `sshd`.

### Этап 5. Внешние сервисы (вручную в веб-интерфейсах)
1. **WeCom (Корпоративный WeChat):**
   - Обновить **Callback URL**: `http://<НОВЫЙ_IP>:8002/api/wecom/webhook`.
   - Обновить **Company's Trusted IP**: `<НОВЫЙ_IP>`.
2. **Google Таблица Александры (Apps Script):**
   - В `google_apps_script_cascade_sync.js` заменить `http://109.248.170.181:8000/documents/cascade-sieve` на `http://<НОВЫЙ_IP>:8000/documents/cascade-sieve`.
3. **Вебхуки GitHub / Bitrix24** (если найдены на Этапе 1).

### Этап 6. Обновление локального ПК (`C:\Codex`) и раздача WireGuard
1. Обновить `C:\Users\Artem\.ssh\config` (`Host ... vps` → `HostName <НОВЫЙ_IP>`) и сессию MobaXterm.
2. Запустить замену IP в `C:\Codex` (скрипты `scripts/download_vps_backup.ps1`, `scripts/mirror_vps_scripts.py`, `projects/metabase_analytics/scripts/*`, `infrastructure_registry/registry.json`, `INFRASTRUCTURE.md`, `INFRA_VPS_POLICY.md` и др.).
3. Раздать обновлённые `.conf` из `/etc/wireguard/clients/` (9 устройств: `MacBook`, `Victus`, `Saule`, `Irina`, `Alexander`, `Mikhail`, `Home_Router`, `iPhone17_Anzhelika`, `OnePlus15_Artem`).

### Этап 7. Итоговая проверка
- `wg show wg0` (живые handshake у клиентов с `Дом.ру`, `Ростелеком`, `Tele2`).
- Вход в 1С у сотрудников + OData `artem.medianasoft.spb.ru`.
- `Metabase` (`http://<НОВЫЙ_IP>:3000`), `n8n` (`https://n8n.3develop.ru/`), `n8n-eng` (`https://n8n.longwang.kz/`), `wecom-bitrix-gateway` (`:8002/health`), `tender-rag-api-prod` (`:8000`), `pgvector-db` (`10.10.0.1:5433`).

### Статус на локальном ПК (проверено 2027-01-01)
- `C:\Windows\System32\drivers\etc\hosts`: запись `server` обновлена на `109.248.213.211`.
- DWH `marketing_db` (`localhost:5432`): восстановлен через SSH-туннель на `vps` (`109.248.213.211`) и закреплён в Планировщике задач Windows (`\VPS_PG_Tunnel_5432`).
- Внешний блокер DNS: `artem.medianasoft.spb.ru` и `n8n.3develop.ru` уже резолвятся в `109.248.213.211`, но `n8n.longwang.kz` по-прежнему смотрит на старый IP `109.248.170.181`.
