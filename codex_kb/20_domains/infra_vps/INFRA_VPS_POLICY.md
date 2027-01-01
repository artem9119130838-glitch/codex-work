# Регламент безопасного деплоя, администрирования и защиты диска на VPS (Infra VPS Policy)

> **Статус документа:** Непререкаемый устав системного администрирования, защиты от сбоев и правил выполнения команд на сервере VPS.  
> **Сервер:** `109.248.213.211` (Ubuntu 22.04 LTS). Авторизация строго по SSH-ключу: `C:/Users/Artem/.ssh/id_ed25519_wlisses` под root. Вход по паролю отключен.  
> **Связанные навыки:** [linux](file:///C:/Users/Артем/.gemini/config/skills/linux/SKILL.md), [infra_management](file:///C:/Users/Артем/.gemini/config/skills/infra_management/SKILL.md).
> **Аварийный регламент (DRP):** [VPS_DISASTER_RECOVERY_RUNBOOK.md](file:///C:/Codex/codex_kb/30_runbooks/VPS_DISASTER_RECOVERY_RUNBOOK.md).

## Оглавление (TOC 1–35)
1. [Режим Strict Change Policy & Согласование](#1-режим-strict-change-policy--согласование-l3-l5)
2. [Группировка команд и защита от бана (Anti-Ban)](#2-группировка-команд-и-защита-от-бана-anti-ban--token-economy)
3. [Стандарты Docker Compose и защита сетей](#3-стандарты-docker-compose-и-защита-сетей)
4. [Защита дискового ввода-вывода и целостность n8n](#4-защита-дискового-ввода-вывода-и-целостность-n8n)
5. [Запрет создания дублирующих скриптов](#5-запрет-создания-дублирующих-скриптов-no-duplicate-scripts-guard)
6. [Запрет коллизий веб-серверов (Apache vs Nginx)](#6-запрет-коллизий-веб-серверов-apache-vs-nginx-collision-guard)
7. [Проверка восстановления после сбоев](#7-проверка-восстановления-после-сбоев-post-failure-verification)
8. [Unix LF & Tar Live-Log Invariant](#8-unix-lf--tar-live-log-invariant)
9. [Аварийное восстановление VPS за 20–30 минут (DRP)](#9-аварийное-восстановление-vps-за-2030-минут-drp)
10. [Защита Cron (`flock` + `timeout`) и часовой пояс VPS](#10-защита-cron-flock--timeout-и-часовой-пояс-vps-cron-hardening-invariant)
11. [Регламент упреждающей ротации бэкапов и защита от переполнения диска](#11-регламент-упреждающей-ротации-бэкапов-и-защита-от-переполнения-диска)
12. [Суточный сторож CRM и мониторинг массовых изменений](#12-суточный-сторож-crm-и-мониторинг-массовых-изменений-b24_daily_audit_guard)
13. [Регламент полного автономного бэкапа VPS и план восстановления](#13-регламент-полного-автономного-бэкапа-vps-и-план-восстановления)
14. [Защита памяти 1С (cgroup + Watchdog), Swap и сетевые таймауты](#14-защита-памяти-1с-cgroup--watchdog-swap-и-сетевые-таймауты)
15. [Автодеплой Tender RAG (`/home/mikhail/tender-rag-api`)](#15-автодеплой-tender-rag-homemikhailtender-rag-api)

---

## 1. Режим Strict Change Policy & Согласование (L3-L5)
- **Любые модифицирующие действия на VPS** (правка конфигов, деплой, остановка/перезапуск сервисов, контейнеров Docker, изменение cron) **СТРОГО ЗАПРЕЩЕНЫ БЕЗ ЯВНОГО ПРЕДВАРИТЕЛЬНОГО СОГЛАСОВАНИЯ С ПОЛЬЗОВАТЕЛЕМ**.
- Разрешена только пассивная диагностика и мониторинг.
- Изменения сначала согласуются в режиме `--dry-run` с выводом планируемых команд.

---

## 2. Группировка команд и защита от бана (Anti-Ban & Token Economy)
- **Лимит SSH:** Не более 3 SSH-подключений в минуту.
- **SSH Non-Interactive Invariant:** Авторизация настроена в `~/.ssh/config` под алиасом `vps` (`109.248.213.211`) с ключом `~/.ssh/id_ed25519_wlisses`, `BatchMode yes`, `ConnectTimeout 10`. Вызовы через SSH/SCP обязаны использовать алиас `vps` или флаги `-o BatchMode=yes -o ConnectTimeout=10` для исключения интерактивных зависаний.
- Объединять последовательные команды в одну цепочку (через `&&` или `;`) или упаковывать в один bash-скрипт и передавать за один вызов `scp`, исполняя за один вызов `ssh`.

### 2.1. Единый реестр SSH-ключей и маршрутизации Git (SSH Keys & Git Routing Index)

| Ключ (файл на ПК) | Хост в `~/.ssh/config` | Порт | Пользователь | Назначение / Права доступа |
|---|---|---|---|---|
| `~/.ssh/id_ed25519` | `github.com`, `ssh.github.com` | 443 | `git` | Основной аккаунт Артема (`artem9119130838-glitch`). Монорепозиторий компании `codex-work.git`. |
| `~/.ssh/id_ed25519_wlisses` | `vps` (`109.248.213.211`) | 22 | `root` | Боевой сервер VPS (`109.248.213.211`). Доступ под `root`, вход по паролю отключен. |
| `~/.ssh/id_ed25519_wlisses` | `wlisses.github.com` | 443 | `git` | Разработчик Михаил (`wlissespanchame370-cyber`). Доступ к репозиторию `wecom-bitrix-gateway`. |
| `~/.ssh/id_n8n_email_ai` | — | — | — | Сервисный ключ контуров автоматизации n8n и email-ai. |

---

## 3. Стандарты Docker Compose и защита сетей
- **Запрет `docker-compose down` при общих сетях:** Категорически запрещено вызывать `docker-compose down` в сценариях деплоя, если сеть проекта может использоваться сторонними сервисами (например, `metabase`). Использовать строго прямой `docker-compose up -d --build --force-recreate` без удаления сети.
- **Стандарт Docker Compose версии '3.3':** Утилита `docker-compose` на сервере не поддерживает формат Compose 3.8. Все боевые манифесты (`docker-compose.prod.yml`, `docker-compose.yml`) обязаны использовать версию `'3.3'`, чтобы исключить падения скриптов деплоя.

---

## 4. Защита дискового ввода-вывода и целостность n8n
- **Защита I/O при бэкапах SQLite:** Категорически запрещено выполнять слепое копирование `cp` баз данных SQLite (n8n) на диск `/Storage` без предварительной проверки размера через `du -h`. При размере базы > 1 ГБ бэкапить строго файлы исходного кода (`.py`, `.env`, схемы, воркфлоу), исключая блокировку дисковой очереди и зависание неинтерактивных SSH-сессий.
- **Целостность версий воркфлоу n8n в SQLite:** При сжатии/клонировании SQLite баз данных n8n v2.x КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО исключать таблицы `workflow_history` и `workflow_statistics`. Без них ядро n8n не видит опубликованные сценарии (`Processed 0 published workflows`), и все вебхуки падают с ошибкой `Active version not found`. Исключать строго только тяжелые таблицы логов выполнения (`execution_*`, `insights_*`).

---

## 5. Запрет создания дублирующих скриптов (No-Duplicate Scripts Guard)
- Категорически запрещено создавать новые скрипты бэкапов, дампов баз данных или мониторинга диска, если на VPS уже функционируют боевые скрипты:
  - `/Storage/run_server_backup.sh` (полный бэкап сервера)
  - `/Storage/backup-sql.sh` (ежедневный бэкап 1С)
  - `/Storage/monitor_disk.sh` (мониторинг диска с алертом в Б24)
  - `/usr/local/bin/n8n-sqlite-auto-vacuum.sh`
- Перед разработкой любых скриптов инфраструктуры ассистент обязан свериться с `scripts/vps/VPS_SCRIPTS_MANIFEST.md` и каталогом `SCRIPTS_CATALOG.md` (Раздел 14).
- Все скрипты на VPS должны быть зеркалированы в локальный каталог `scripts/vps/`.

---

## 6. Запрет коллизий веб-серверов (Apache vs Nginx Collision Guard)
- Падение службы Apache не должно приводить к бесконтрольному запуску Nginx (или наоборот) и захвату портов 80/443. Любые манипуляции с веб-серверами на VPS выполняются строго после проверки статуса (`systemctl status apache2 nginx`) и ТОЛЬКО после явного согласования с пользователем.

---

## 7. Проверка восстановления после сбоев (Post-Failure Verification)
- После ликвидации ошибок переполнения диска или перезапуска сервисов ИИ-ассистент обязан проверить статус всех связанных контейнеров Docker, портов и системных служб.
- Категорически запрещено завершать сессию, не убедившись, что все необходимые сервисы (включая n8n, n8n-eng, Metabase, 3x-ui и API) перезапущены, успешно слушают свои порты (`ss -tulpn`) и отдают корректные HTTP-ответы.

---

## 8. Unix LF & Tar Live-Log Invariant
- **Строгий Unix LF:** Все bash-скрипты на VPS (`/Storage/*.sh`, `/root/*.sh`, `/usr/local/bin/*.sh`) обязаны иметь окончания строк strictly Unix LF (`\n`). Сохранение Windows CRLF (`\r\n`) ведет к скрытому сбою в cron (`syntax error near unexpected token 'do\r'`), так как crontab глушит stderr (`>/dev/null 2>&1`). Перед сохранением любого скрипта на VPS обязательна проверка синтаксиса: `bash -n script.sh`.
- **Tar Live-Log Rule:** При архивации каталогов с работающими службами (журналы регистрации 1С `.lgd`, базы SQLite, системные сокеты) архиватор `tar` обязан вызываться с флагом `--warning=no-file-changed`. Без этого флага изменение лога ядром 1С во время чтения возвращает код `1`, что ложно прерывает bash-скрипты, работающие под `set -e`.

---

## 9. Аварийное восстановление VPS за 20–30 минут (DRP)
- Полный аварийный снимок сервера снимается каждое воскресенье в 02:00 через `/Storage/run_server_backup.sh` и выгружается на локальный диск `D:\server-backups` через `scripts/download_vps_backup.ps1`.
- Подробный пошаговый регламент разворота (восстановление сети и VPN за 5 мин, параллельный импорт баз 1С в 4 потока за 12 мин, запуск Docker и AI-проектов за 5 мин) зафиксирован в:  
  👉 [VPS_DISASTER_RECOVERY_RUNBOOK.md](file:///C:/Codex/codex_kb/30_runbooks/VPS_DISASTER_RECOVERY_RUNBOOK.md).

---

## 10. Защита Cron (`flock` + `timeout`) и часовой пояс VPS (Cron Hardening Invariant)
- **Обязательная двойная обёртка Cron:** Каждая периодическая сетевая/API/LLM-задача в crontab обязана запускаться строго через /usr/bin/flock -n <lockfile> (запрет параллельных дублей) и /usr/bin/timeout -k 15 <sec> (принудительное снятие ядром Linux при зависании для защиты RAM и Swap). Для фоновых задач выгрузки CRM в DWH (sync_analytics_dwh.py, sync_suppliers_and_tasks_dwh.py) таймаут устанавливается строго от 180 до 300 секунд.
- **Исключение для бэкапов:** Ночные бэкапы (`/Storage/run_server_backup.sh`, `/Storage/backup-sql.sh`) защищаются через `flock -n`, но без короткого `timeout`, чтобы не оборвать архивацию БД.
- **Контейнерное правило (`docker exec`):** Для задач, запускаемых через `docker exec` (например, `onec_sync_daemon`), `timeout -k 15 <sec>` обязан ставиться **внутри контейнера** (`docker exec ... timeout -k 15 600 python3 ...`), иначе по таймауту умрёт только CLI-обёртка на хосте, а Python-процесс продолжит висеть внутри контейнера.
- **Часовой пояс сервера:** VPS работает в **UTC (`+0000`, МСК − 3 часа)**. При настройке расписания cron по Москве обязательно сверять `date +%z` и переводить время в UTC.

---

## 11. Регламент упреждающей ротации бэкапов и защита от переполнения диска (Pre-Execution Retention & Single-Backup Invariant)

1. **Инвариант упреждающей ротации ДО старта (Pre-Execution Retention):**
   * В любых скриптах резервного копирования (`run_server_backup.sh`, `backup-sql.sh`) удаление устаревших копий обязано выполняться **СТРОГО В НАЧАЛЕ СКРИПТА (Шаг 0)** перед созданием любого нового дампа или файла.
   * Запрещено полагаться исключительно на удаление в конце скрипта: при аварийном завершении из-за `set -e` пост-ротация не срабатывает, что приводит к лавинообразному накоплению десятков гигабайт битых архивов.

2. **Политика строго единственной копии (Strict Single-Backup Policy):**
   * На сервере VPS (`/Storage`) разрешено хранить **СТРОГО 1 актуальную полную копию сервера** (`full-backup-*`) и **СТРОГО 1 актуальный дамп баз 1С** (`unf`, `buh`, `money`).
   * Запрещено использование многодневных фильтров типа `-mtime +2` или `-mtime +14`, раздувающих занятость диска до 150+ ГБ. Долгосрочное хранение архивов обеспечивается внешним скачиванием на локальное хранилище через `scripts/download_vps_backup.ps1`.

3. **Атомарная очистка незавершенных дампов (`trap cleanup_on_error`):**
   * Скрипты резервного копирования обязаны перехватывать сигналы `ERR`, `INT`, `TERM` через системный `trap`.
   * При возникновении ошибки на любом шаге немедленно удаляется временная незавершенная папка бэкапа, контейнеры Docker гарантированно поднимаются обратно (`docker-compose up -d`), а в журнал пишется детальный сбой.

4. **Автономный аварийный самосброс диска при 90% (Emergency Self-Healing Guard):**
   * Скрипт `monitor_disk.sh` запускается в cron ежечасно (`0 * * * *`).
   * При достижении порога `90%` заполнения `/Storage` скрипт автоматически удаляет любые старые копии, кроме 1 последней, без ожидания реакции оператора, предотвращая остановку СУБД PostgreSQL и ядра Metabase.

---

## 12. Суточный сторож CRM и мониторинг массовых изменений (b24_daily_audit_guard)

- **Назначение:** Обнаружение несанкционированных массовых изменений, фальсификации данных или скриптовых атак в Битрикс24 (сделки, компании, контакты).
- **Скрипт:** `projects/1c_odata/scripts/b24_daily_audit_guard.py`.
- **Порог тревоги:** $\ge 50$ измененных сущностей за сутки от одного пользователя / вебхука.
- **Расписание на VPS (UTC):**
  - `0 11 * * *` (14:00 МСК — дневной срез);
  - `0 16 * * *` (19:00 МСК — вечерний срез окончания рабочего дня);
  - `0 20 * * *` (23:00 МСК — ночной контрольный срез).
- **Каналы оповещения:**
  1. Чат Битрикс24 Артема;
  2. Почта `salman@longwang.ru`;
  3. Почта `artem9119130838@gmail.com`.
- **Действие при тревоге:** Немедленное обращение в техподдержку Битрикс24 с запросом суточного отката / восстановления из резервной копии.

---

## 13. Регламент полного автономного бэкапа VPS и план восстановления

- **Локальное аварийное хранилище:** `C:\Codex\vps_backups\20261125_safeguard\`.
- **Содержимое бэкапа:**
  1. `marketing_db_backup.dump` (290 МБ) — PostgreSQL база маркетинга, лидов и поставщиков;
  2. `vector_db_backup.dump` (127 МБ) — PostgreSQL pgvector база Tender RAG;
  3. `metabase.db.mv.db` (47 МБ) — H2 база дашбордов, карт и настроек Metabase;
  4. `n8n_database.sqlite` (2 МБ) — SQLite база рабочих сценариев n8n;
  5. `tender_rag_api_src.tar.gz` (91 МБ) — полный архив исходного кода Tender RAG;
  6. `wecom_gateway_full.tar.gz` (50 КБ) — шлюз WeCom-Bitrix (на `:8002` развёрнут Спринт 2 `192258d` от `2026-12-10` с бэкапами `.env.bak_20261210` и `wecom_gateway.db.bak_20261210`; упаковка выполняется через `projects/server_ops/scripts/pack_wecom_gateway.py`; в upstream Михаила правки `Optional` и `"3.3"` уже внесены в `5c47553`, актуальный `HEAD` на `2026-12-20` — `ef9568b` с авто-поллером Группы 14);
  7. `envs/` — все боевые файлы переменных окружения (`tender-rag-api`, `email_ai`, `metabase`, `n8n`).
- **Протокол восстановления (Disaster Recovery):**
  1. Базы PostgreSQL: `pg_restore -U <user> -d <dbname> --clean --if-exists <dump_file>`.
  2. Metabase: копирование `metabase.db.mv.db` в каталог данных контейнера с перезапуском `docker restart metabase`.
  3. n8n: копирование `n8n_database.sqlite` в `/home/mikhail/.n8n/` с перезапуском n8n.
  4. Сервисы: распаковка tar.gz и `docker-compose up -d --build`.

---

## 14. Защита памяти 1С (cgroup + Watchdog), Swap и сетевые таймауты

1. **Swap-инвариант:** Файл подкачки `/Storage/swap0` (10 ГБ, права `0600`) смонтирован в `/etc/fstab` без посторонних символов (`swapon --show` обязан показывать `10G`).
2. **Аппаратные лимиты `srv1cv8-8.5.1.1150.service`:** В `/etc/systemd/system/srv1cv8-8.5.1.1150.service.d/override.conf` закреплены `MemoryHigh=4.0G`, `MemoryMax=5.0G`, `Restart=always`.
3. **Автономный сторож и ночная гигиена:**
   * `projects/server_ops/scripts/watchdog_1c.sh` ➔ `/Storage/watchdog_1c.sh` запускается каждые 5 минут (`*/5 * * * *` с `flock`), используя явный `PATH` и `/sbin/swapon`. При `rphost > 3.2 ГБ` или `available RAM < 500 МБ` перезапускает 1С и шлёт алерт. Дополнительно через `rac` (данные доступа на VPS в `/etc/1c_watchdog.env`, права `600`) каждые 5 минут завершает забытые пользовательские сеансы 1С с простоем >30 мин (`IDLE_LIMIT_SEC=1800`), не затрагивая фоновые задания (`BackgroundJob`, `JobScheduler`).
   * Ежедневная плановая ротация 1С в `04:30 МСК` (`30 1 * * *` UTC).
4. **Сетевой таймаут и GeoIP-блокировки (KZ VPS):**
   * В `/etc/sysctl.d/99-1c-network.conf` закреплено `net.ipv4.tcp_syn_retries=3` (~15 сек вместо 127 сек), исключая многоминутное зависание `rphost` при сбросе пакетов внешними серверами.
   * При диагностике зависаний 1С обязательно проверять зависшие сокеты `ss -tapn | grep rphost` на статус `SYN-SENT` (известные недоступные из КЗ домены: `oauth.bitrix.info`, `1c-edo.ru`, `npchk.nalog.gov.ru`).
5. **Прокси платформы 1С на Linux (`inetcfg.xml` и `ConfLocation`):**
   * В `8.5.1.1150` файл `/opt/1cv8/x86_64/8.5.1.1150/conf/conf.cfg` задаёт `ConfLocation=/opt/1cv8/conf`. Поэтому `inetcfg.xml` обязан находиться именно в `/opt/1cv8/conf/inetcfg.xml` (а не только в каталоге версии).
   * Для работы 1С:Диалог (`1cdialog.com`) и облака `1c.ru` в `/etc/systemd/system/srv1cv8-8.5.1.1150.service.d/override.conf` дополнительно задаются `HTTP_PROXY=http://127.0.0.1:3129`, `HTTPS_PROXY=http://127.0.0.1:3129`, `NO_PROXY=localhost,127.0.0.1,10.10.0.0/16,192.168.0.0/16,109.248.213.211`.
6. **Резервный канал сотрудников (`3x-ui` VLESS-Reality, `2053/tcp`):**
   * При ТСПУ-троттлинге UDP `51820` (WireGuard) у удалённых сотрудников используется канонический скрипт `projects/server_ops/scripts/manage_3xui_vless.py` (`--dry-run` / `--apply`, автоматический бэкап `x-ui.db`) и инструкция `projects/server_ops/VLESS_HAPP_INSTRUCTION.md`. В клиенте Happ ссылки `vless://` добавляются через `Ctrl+V` / «Вставить из буфера обмена» (не в «URL подписки»).
7. **Локальный маршрутизатор Squid (`:3129`) и обратимый туннель `mail.hostland.ru`:**
   * **Squid (`:3129`):** `/etc/squid/squid.conf` (`cache deny all`, `cache_mem 8 MB`, защищён `iptables` от внешнего мира, только `127.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) перенаправляет через `195.239.140.59:3128` исключительно `.bitrix24.ru`, `.1c.ru`, `.1cdialog.com`, оставляя зарубежные API (Gemini, OpenAI, Telegram) на прямом канале VPS. Подключён в `n8n`, `n8n-eng`, `wecom-bitrix-gateway`, `onec_sync_daemon` и `crontab`.
   * **Инвариант `NO_PROXY` для Node.js (`n8n` / `n8n-eng`):** Библиотека `axios` в Node.js не распознаёт CIDR-маски (`10.0.0.0/8`) и чувствительна к регистру. Для локальных сервисов (например, парсера `10.10.0.1:8000`) обязательно указывать точные IP-адреса (`10.10.0.1`) и дублировать `NO_PROXY` в `no_proxy` (в нижнем регистре), иначе Squid отбивает внутренние запросы с `403 ERR_ACCESS_DENIED`.
   * **Почтовый туннель (`hostland-mail-tunnel.service`):** `/usr/local/bin/hostland_mail_tunnel.py` слушает `127.0.0.1` и `172.17.0.1` на портах `465, 587, 993, 995` и пробрасывает TCP через `CONNECT` на `195.239.140.59:3128` (`mail.hostland.ru` привязан в `/etc/hosts` с маркером `# hostland-tunnel-temp` и в `extra_hosts` у `n8n`/`n8n-eng`).
   * **Откат почтового туннеля (при восстановлении прямого маршрута хостингом):**
     `systemctl disable --now hostland-mail-tunnel.service && sed -i '/hostland-tunnel-temp/d' /etc/hosts && sed -i '/mail\.hostland\.ru/d' /Storage/docker/n8n/docker-compose.yml /Storage/docker/n8n-eng/docker-compose.yml` и пересоздать `n8n` / `n8n-eng` (`docker-compose up -d`).
8. **Быстрая локализация внешней блокировки IP через VNC (`tcpdump`):**
   * При массовой недоступности 1С (`tcp://server:1541`) и `Connection timed out during banner exchange` по SSH после ребута ВМ в VNC-консоли проверяются 3 пункта:
     1. Ресурсы и порты: `free -h`, `ss -tln | grep -E "22|443|1541"`, `curl -Isk https://127.0.0.1 | head -n 3`;
     2. Исходящий канал и файрвол: `ping -c2 8.8.8.8`, `iptables -L INPUT -n | head -n 10`;
     3. Приход пакетов извне: `tcpdump -c 3 -ni eth0 port 1541` во время попытки входа в 1С.
   * Если внутри ВМ всё работает, а `tcpdump` не видит входящих пакетов при доступности по `check-host.net` извне РФ — это внешний бан/фильтрация IP (требуется смена IP или перенаправление трафика).
   * **Статус (05.12.2026):** Туннель штатно откачен после восстановления прямого маршрута до `185.26.123.233`; служба и конфиги сохранены в резерве ([hostland_mail_tunnel.py](file:///C:/Codex/scripts/vps/hostland_mail_tunnel.py), [hostland-mail-tunnel.service](file:///C:/Codex/scripts/vps/hostland-mail-tunnel.service), `*.bak_hostland_tunnel` на VPS).

---

## 15. Автодеплой Tender RAG (`/home/mikhail/tender-rag-api`)

* **Боевой каталог:** `/home/mikhail/tender-rag-api` (симлинк на `/Storage/home/mikhail/tender-rag-api`), ветка `mikhail-origin/main`.
* **Единый скрипт деплоя:** `/usr/local/bin/deploy-tender.sh` (бэкап: `/usr/local/bin/deploy-tender.sh.bak`), лог: `/var/log/tender-deploy.log`.
  * Сверяет `HEAD` с `mikhail-origin/main`; при отсутствии новых коммитов сразу завершается без рестарта.
  * Подтягивает изменения через `git pull --ff-only mikhail-origin main` и проверяет синтаксис (`python3 -m py_compile app/main.py app/services/*.py`).
  * Если изменились `requirements*`, `Dockerfile*` или `docker-compose*` — выполняет `docker-compose -f docker-compose.prod.yml up -d --build --no-deps api worker`; иначе — быстрый `docker restart tender-rag-api-prod tender-worker-prod`.
* **Каналы запуска:**
  1. **Cron (`*/2 * * * *`):** `/usr/bin/flock -n /tmp/auto_deploy.lock /usr/bin/timeout -k 10 300 /usr/local/bin/deploy-tender.sh > /dev/null 2>&1` (старый путь `/root/tender-rag-api/scripts/auto_deploy.sh` отключён 28.12.2026).
  2. **Webhook (`:9876`):** `tender-webhook-deploy.service` (`/opt/scripts/tender_webhook_deploy.py`) принимает POST с токеном и вызывает `/usr/local/bin/deploy-tender.sh`. При зависании в `CLOSE-WAIT` перезапускается через `systemctl restart tender-webhook-deploy.service`.



