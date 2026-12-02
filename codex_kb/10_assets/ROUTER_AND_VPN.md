# Asset: Router, VPN and Home Devices Network

Дата обновления: 2026-12-01 (Аудит через Keenetic RCI API, расширение `domain-list5`)

## 1. Роутер Keenetic Hero 4G

- **Модель**: Keenetic Hero 4G (KN-2310), KeeneticOS 5.x / 4.x
- **Локальный IP**: `192.168.1.1`
- **Основной WAN**: `PPPoE0` (Российский провайдер Ростелеком / проводной интернет)
- **Резервный WAN / Модем**: `UsbQmi0` (4G LTE)
- **Боевой канонический скрипт управления**: `[keenetic_manager.py](file:///C:/Codex/scripts/keenetic_manager.py)` (RCI API: статус интерфейсов, инвентаризация хостов, аудит политик маршрутизации и DoH/DoT DNS, пинг через туннели).

---

## 2. Политики маршрутизации (Connection Priorities / Policies)

| Политика | Описание | Шлюз по умолчанию (`0.0.0.0/0`) | Особенности и назначение |
|---|---|---|---|
| **Основная (Default)** | Провайдер РФ (PPPoE0) | `PPPoE0` (Россия) | Выборочная маршрутизация по FQDN (`domain-list0`–`domain-list7`) через `Wireguard1` |
| **Policy1** | «Казахстан» | `Wireguard1` (`keenetic-kz`) | **Полный туннель (Full-Tunnel)** всего трафика через сервер в Казахстане (`109.248.170.181`) |
| **Policy0** | «Amnezia VPN» | `PPPoE0` + точечные маршруты | Резервный туннель Amnezia / Wireguard |
| **Policy2** | «VPN» | `PPPoE0` + точечные маршруты | Служебная политика |

---

## 3. VPN-интерфейсы

### Wireguard1 (`keenetic-kz`) — Боевой туннель Казахстан
- **Удаленный эндпоинт**: `109.248.170.181:51820` (VPS в Казахстане)
- **Внутренний IP клиента**: `10.10.0.3/32`
- **Шлюз / Сервер VPN**: `10.10.0.1`
- **Статус**: Up (online, handshake активен)
- **MTU**: `1324` (MSS clamping: `ip tcp adjust-mss pmtu`)
- **DNS на интерфейсе**: `10.10.0.1` (Unbound на VPS; указание `10.10.0.3` — ошибка зацикливания на локальном пире)

### Роутер Cudy WR1300 (новый роутер, куплен 2026-11)
- **Модель**: Cudy WR1300 (Wi-Fi 5 AC1200, MediaTek MT7621AT 880 МГц 2c/4t, 128 МБ RAM, 1× WAN + 4× LAN 1 Гбит/с, USB 3.0)
- **Локальный IP (сток)**: `192.168.10.1` (`http://cudy.net`)
- **VPN-клиент**: Встроенный WireGuard + `VPN Policy` (домены / устройства); резерв пира на VPS `10.10.0.13/32` (ожидает генерации ключей в `/etc/wireguard/wg0.conf`)
- **Ожидаемая скорость**: ~70–130 Мбит/с внутри WireGuard, до ~900+ Мбит/с мимо VPN
- **Инструкция настройки**: [CUDY_WR1300_VPN_SETUP.md](file:///C:/Codex/codex_kb/30_runbooks/CUDY_WR1300_VPN_SETUP.md)

---

## 4. DNS-архитектура, Интернет-фильтры и Инварианты изоляции

### Инварианты DNS и изоляции профилей (Learning Guard):
1. **Категорический запрет специализированных DoH в системном профиле:**
   - Публичные серверы обхода игровых блокировок (`xbox-dns.ru`) **СТРОГО ЗАПРЕЩЕНО** добавлять в профиль «Системный».
   - Сервис `xbox-dns.ru` намеренно подменяет A-записи не только Xbox, но и доменов AI (`gemini.google.com`, `chatgpt.com`) на адреса собственных прокси-серверов в Санкт-Петербурге (`188.68.214.130`). При падении или блокировке этих прокси доступ к AI-сервисам полностью прекращается.
   - Любые специализированные игровые DNS настраиваются **СТРОГО в выделенном профиле DNS** (например, «Xbox-Profile») и назначаются точечно на конкретный MAC-адрес консоли (`3c:fa:06:7a:ce:fc`).
2. **Семантика параметра «Интерфейс» в KeeneticOS:**
   - Привязка DNS-сервера к интерфейсу (`on UsbQmi0` или `on PPPoE0`) определяет исключительно **транспорт отправки DoH-пакетов** (исходящий маршрут), но НЕ фильтрует клиентов домашней сети. Будучи добавленным в «Системный» профиль, такой DNS обслуживает все устройства роутера (включая ПК Victus).
3. **DNS в туннелях WireGuard:**
   - Для интерфейса `keenetic-kz` DNS-сервер обязан указывать на шлюз VPS (`10.10.0.1`), а не на локальный IP клиента (`10.10.0.3`).

### Глобальные апстримы роутера (`dns-proxy`):
- Рекомендуемые системные апстримы: `https://dns.google/dns-query` (Google DoH) или системный провайдер.
- Изолированный DoH для консоли XBOX: `https://xbox-dns.ru/dns-query dnsm` (строго в отдельном профиле «Xbox»).

### Пресеты фильтрации AdGuard DNS:
- Профиль: `dns.adguard-dns.com` (порт 853 DoT / DoH).
- *Назначение*: блокировка рекламы и трекеров.
- *Нюанс*: на Android TV блокирует служебные телеметрические маяки YouTube и вызовы `/videoplayback`.

---

## 5. Карта домашних устройств (Hotspot Registry)

| Устройство | MAC-адрес | Локальный IP | Политика | Фильтр DNS | Примечания |
|---|---|---|---|---|---|
| **HP Victus 16** (Ноутбук) | `5c:60:ba:ca:f2:4f` | `192.168.1.48` | **Основная** | Стандартный | Рабочая станция, Ethernet/Wi-Fi. YouTube работает через FQDN-списки роутера + BotGuard в Chrome |
| **MateBook** | `38:18:68:de:16:f6` | `192.168.1.119` | **Основная** | Стандартный | Ноутбук (`Artem`), SSH `matebook`, WG пир `10.10.0.10/32` (дома выкл.) |
| **Cudy WR1300** | — (куплен) | `192.168.10.1` (сток) | — | — | Новый роутер (MT7621AT, 1 Гбит/с, резерв пира `10.10.0.13/32`) |
| **Haier TV 55"** | `58:fd:be:1f:4d:9e` | `192.168.1.47` | **Policy1 (Казахстан)** | Без фильтрации | Китайская AOSP-прошивка. SmartTube Beta, FTP порт 2235 |
| **Haier TV 65T11** | `d0:58:c0:c1:e1:f6` | `192.168.1.127` | **Основная** | Без фильтрации | Китайская AOSP-прошивка, провод Ethernet 1G. Нуждается в переносе в Policy1 |
| **XBOX Console** | `3c:fa:06:7a:ce:fc` | Динамический | **Policy1 (Казахстан)** | Стандартный | Консоль в туннеле КЗ (санкции MS сняты нативно) |
| **iPad** | `1e:4b:51:ae:e3:8f` | Динамический | **Policy1 (Казахстан)** | adguard-default | Планшет |
| **iPad 5G** | `1a:4f:61:99:1a:5c` | Динамический | **Policy1 (Казахстан)** | Стандартный | Планшет |
| **OnePlus 5 Ghz KZ** | `78:ed:bc:30:f5:e9` | `192.168.1.50` | **Policy1 (Казахстан)** | Стандартный | Смартфон |
| **iPhone 17 Pro 5GHz** | `e2:78:5a:09:74:10` | `192.168.1.41` | **Основная** | Стандартный | Смартфон |
| **iPhone 13 Pro** | `0e:bc:ca:7b:a4:89` | Динамический | **Основная** | Стандартный | Смартфон |
| **XVR (Видеонаблюдение)**| `08:ed:ed:1b:00:65` | `192.168.1.38` | **Основная** | Стандартный | Камеры |
| **Kyocera KM321CF4** | `00:17:c8:32:1c:f4` | `192.168.1.94` | **Основная** | Стандартный | МФУ / Принтер |
| **Xiaomi Vacuum C102CN**| `70:c9:32:2b:1e:47` | `192.168.1.72` | **Основная** | Стандартный | Робот-пылесос |
| **Холодильник Haier** | `68:e4:78:02:97:7c` | `192.168.1.85` | **Основная** | Стандартный | Умный дом UPlus |

---

## 6. FQDN Списки доменов (Выборочный обход на Основной политике)

- `domain-list0` (**OpenAI / ChatGPT**): `openai.com`, `chatgpt.com`, `oaistatic.com`, `oaiusercontent.com`
- `domain-list1` (**Прямой доступ РФ**): `gosuslugi.ru`, `rutube.ru`, `novofon.ru`, `wechat.com` -> `PPPoE0`
- `domain-list2` (**YouTube**): `youtube.com`, `youtu.be`, `ytimg.com`, `googlevideo.com`, `yt3.ggpht.com`, `redirector.googlevideo.com` -> `Wireguard1`
- `domain-list3` (**WhatsApp / Meta**): `whatsapp.com`, `whatsapp.net`, `fbcdn.net`, `facebook.com` -> `Wireguard1`
- `domain-list4` (**Unsorted**): `rutracker.org`, `binance.com`, `proton.me`, `github.com` -> `Wireguard1`
- `domain-list5` (**Gemini KZ**): `gemini.google.com`, `aistudio.google.com`, `generativelanguage.googleapis.com`, `ai.google.dev`, `alkalimakersuite-pa.clients6.google.com`, `makersuite.google.com`, `bard.google.com`, `clients6.google.com`, `clients4.google.com`, `waa-pa.clients6.google.com`, `people-pa.clients6.google.com`, `signaler-pa.clients6.google.com`, `proactivebackend-pa.googleapis.com`, `ogs.google.com`, `onegoogle.com`, `labs.google`, `content.googleapis.com`, `apis.google.com`, `lh3.googleusercontent.com` -> `Wireguard1`
- *(Примечание от 2026-12-01: системный DNS в профиле `System` работает через `8.8.8.8` по UDP 53; при блокировке IP `109.248.170.181` со стороны Google Gemini требуется либо доп. IP на VPS через `SNAT`, либо Happ EU).*
- `domain-list6` (**Google direct**): `google.com`, `accounts.google.com`, `gstatic.com` -> `PPPoE0`
- `domain-list7` (**Telegram**): `telegram.org`, `t.me`, `telegram-cdn.org`, подсети `91.108.0.0/16`, `149.154.0.0/16`

---

## 7. Разница между воспроизведением YouTube на ПК и SmartTube на Android TV

### Почему ПК (Victus) работает:
1. **Полноценный Chromium:** Браузер исполняет защитный JavaScript-код Google (BotGuard VM) и генерирует валидный криптографический токен **`po_token` (Proof of Origin Token)**.
2. **MSE Video Engine:** Видеопоток запрашивается через стандартизированный Media Source Extensions плеер HTML5.
3. **Согласованность:** YouTube считает запросы из Chrome легитимными, даже если трафик идет с IP хостинга.

### Почему SmartTube на китайском Haier TV зависает («Fixing stalled client»):
1. **Блокировка сторонних клиентов без PoToken:** SmartTube обращается к InnerTube API напрямую без браузерного JS-движка. Google определяет неофициальный плеер и выдает HTTP 403 Forbidden или глушит видеопоток на серверах `googlevideo.com`.
2. **Теневой бан аккаунта:** Если в SmartTube выполнен вход в Google-аккаунт, YouTube привязывает сессию к аккаунту и блокирует стриминг с серверных IP без аттестации клиента.
3. **Решение в SmartTube:**
   - **Смена клиента (Client Spoofing):** В `Настройки -> Плеер -> Разработчик` (или `Видео`) сменить клиент плеера с *Android TV* на **`iOS`** или **`Web`**. Клиенты iOS не требуют столь жесткого PoToken.
   - **Выход из аккаунта / Инкогнито:** Запуск в режиме Инкогнито убирает аккаунтную блокировку.
   - **Кодеки:** В `Настройки -> Плеер -> Видео` отключить AV1 и VP9, принудительно выбрать **AVC (H.264)** для совместимости с китайским аппаратным чипом Haier.
