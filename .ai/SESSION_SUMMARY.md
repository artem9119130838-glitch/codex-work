# SESSION SUMMARY — Итоги сессии и handoff-контекст

**Дата и время сжатия (DT):** 2026-12-01 10:55:00

---

## 🔍 Итог сессии в один абзац
В ходе сессии настроен безопасный беспарольный доступ по OpenSSH (`matebook`) с Victus на второй ноутбук MateBook (`192.168.1.119`), диагностирована и устранена причина сбоя агента Antigravity на MateBook (исправлены сырые пути `C:\Codex` на URI `file:///c%3A/Codex` в `conversation_summaries.db` и `app_storage.json`) и конфликт клиентского WireGuard с домашним роутером Keenetic; кроме того, экстренно перезапущен залипший процесс 1С `rphost` на VPS (`109.248.170.181`), подготовлена пошаговая инструкция по настройке купленного роутера `Cudy WR1300` на Рабочий стол и в репозиторий, а новый роутер зафиксирован в реестрах личной техники. Проведён аудит раздувания личного Git-репозитория (`.git` занимает ~1.08 ГБ, из них 320.94 МБ в `HEAD` и ~700 МБ в истории).

---

## 1. Выполненные задачи (Успехи)
- Поднят OpenSSH Server на MateBook (`192.168.1.119`, пользователь `Artem`) и настроен беспарольный вход с Victus через ключ `id_ed25519` (алиас `matebook` в `~/.ssh/config`).
- Подготовлен исправленный WireGuard-профиль [Matebook_Fixed.conf](file:///C:/Codex/projects/server_ops/clients%20configs/Matebook_Fixed.conf) (`MTU = 1240`, `DNS = 10.10.0.1, 1.1.1.1`) и подтверждено, что в домашней сети за Keenetic доступ к Google/Gemini (`HTTP 200 OK`) работает напрямую через роутер без клиентского VPN.
- Устранена ошибка `Error Unknown: Agent execution terminated (unknown uri scheme: "C:\\Codex")` на MateBook путём патча 4 записей в `conversation_summaries.db` и сброса `project_id` в `app_storage.json` на `4f8ae0c9-2fcb-4a9c-9ac9-f55919bffc8f` (с созданием `.bak_fix`).
- Выполнена стабилизация VPS 23.11.2026 (перезапуск `srv1cv8-8.5.1.1150.service` и разгрузка Swap, впоследствии дополненная в параллельной сессии лимитами cgroup и сторожем `INC-2026-11-30-02`).
- Подготовлена инструкция по настройке `Cudy WR1300` на Рабочий стол Victus (`Инструкция_настройка_Cudy_WR1300_VPS.txt`) и в runbook репозитория; устройство внесено в реестры [VICTUS_HARDWARE_POLICY.md](file:///C:/Codex/codex_kb/20_domains/hardware_victus/VICTUS_HARDWARE_POLICY.md) и [ROUTER_AND_VPN.md](file:///C:/Codex/codex_kb/10_assets/ROUTER_AND_VPN.md).

---

## 2. Измененные и новые файлы
- [VICTUS_HARDWARE_POLICY.md](file:///C:/Codex/codex_kb/20_domains/hardware_victus/VICTUS_HARDWARE_POLICY.md)
- [ROUTER_AND_VPN.md](file:///C:/Codex/codex_kb/10_assets/ROUTER_AND_VPN.md)
- [CUDY_WR1300_VPN_SETUP.md](file:///C:/Codex/codex_kb/30_runbooks/CUDY_WR1300_VPN_SETUP.md)
- [README.md](file:///C:/Codex/codex_kb/30_runbooks/README.md)
- `C:\Users\Артем\Desktop\Инструкция_настройка_Cudy_WR1300_VPS.txt` (локально на Рабочем столе)
- `C:\Codex\projects\server_ops\clients configs\Matebook_Fixed.conf` (в `.gitignore`)

---

## 3. Критические ошибки и извлеченные уроки (Lessons Learned)
- При переносе/открытии рабочей папки в Antigravity запись сырого Windows-пути `C:\Codex` вместо URI `file:///c%3A/Codex` ломает движок агента с ошибкой `unknown uri scheme`.
- Внутри домашней сети за роутером Keenetic с активным `Wireguard1` включать второй клиентский WireGuard на ноутбуке нельзя: возникает конфликт маршрутов и полная потеря связи.
- Перед коммитом в монорепозитории обязателен аудит `git status` (`Cross-Session Differential Audit`): в рабочем дереве присутствовали сторонние картинки (`contract_page_*.png`, `invoice_page_img_0.png`) и параллельные правки `lead_reactivation`, которые исключены из коммита.

---

## 4. Открытые вопросы и следующие шаги
- После подключения роутера `Cudy WR1300` — сгенерировать на VPS (`109.248.170.181`) ключи для зарезервированного пира `10.10.0.13/32` и обновить MAC/IP роутера в [ROUTER_AND_VPN.md](file:///C:/Codex/codex_kb/10_assets/ROUTER_AND_VPN.md).
- При необходимости — провести целенаправленную очистку тяжёлых бинарников в `C:\Codex` (в `HEAD` 320.94 МБ, включая `.doc` на 67.82 МБ и архивы `.zip`/`.csv`/`.pdf`; весь `.git` занимает ~1.08 ГБ).
- Служба `sshd` на MateBook (`192.168.1.119`) временно оставлена включённой по решению пользователя.

---

## 🚀 Промпт для быстрого старта нового чата (Скопируйте в новый чат)

```text
Начни с входного аудита `AGENTS.md` (<23 КБ) и актуальных регламентов [ROUTER_AND_VPN.md](file:///C:/Codex/codex_kb/10_assets/ROUTER_AND_VPN.md) и [VICTUS_HARDWARE_POLICY.md](file:///C:/Codex/codex_kb/20_domains/hardware_victus/VICTUS_HARDWARE_POLICY.md). Для настройки купленного роутера `Cudy WR1300` (пир `10.10.0.13/32`) или чистки тяжёлых файлов в Git (`C:\Codex`) сначала согласуй команды и изменения с VPS/Git в режиме `--dry-run` перед записью.
```
