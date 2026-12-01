# Runbook: Настройка роутера Cudy WR1300 / WR1300S с VPS (Казахстан)

Дата: 2026-12-01  
Связанные реестры: [ROUTER_AND_VPN.md](file:///C:/Codex/codex_kb/10_assets/ROUTER_AND_VPN.md), [VICTUS_HARDWARE_POLICY.md](file:///C:/Codex/codex_kb/20_domains/hardware_victus/VICTUS_HARDWARE_POLICY.md)  
Копия на Рабочем столе Victus: `C:\Users\Артем\Desktop\Инструкция_настройка_Cudy_WR1300_VPS.txt`

---

## 1. Аппаратная база и ожидания по скорости
- **Платформа:** MediaTek MT7621AT (MIPS 1004Kc, 2 ядра / 4 потока, 880 МГц), 128 МБ RAM, порты `1× WAN + 4× LAN` (1 Гбит/с), `USB 3.0`, Wi-Fi 5 (AC1200: 2.4 ГГц + 5 ГГц).
- **Оптимальный протокол:** **WireGuard** (работает в ядре Linux; быстрее, чем OpenVPN и user-space VLESS на MT7621AT).
- **Реальная скорость:**
  - Внутри WireGuard до VPS: **~70–130 Мбит/с** (по паспорту Cudy v3.0 до 233.9 / 142 Мбит/с).
  - Трафик мимо VPN (через `VPN Policy`): по кабелю **до ~900+ Мбит/с** (на ширину тарифа провайдера).

---

## 2. Параметры подключения к VPS (`109.248.170.181`)
- **Endpoint:** `109.248.170.181:51820`
- **PublicKey сервера (`wg0`):** `RL0dKV7TqTfyiMd61AHleaMvad/jPXvmg54D3rIt0gU=`
- **DNS внутри туннеля:** `10.10.0.1` (локальный Unbound на VPS; резерв `1.1.1.1`)
- **Свободный адрес клиента на VPS:** `10.10.0.13/32` *(адреса `.1`–`.12` уже заняты)*

> Перед настройкой роутера необходимо сгенерировать новую пару ключей на VPS и добавить пир `10.10.0.13/32` в `/etc/wireguard/wg0.conf` (после согласования).

Шаблон клиентского `.conf` для импорта в Cudy:
```ini
[Interface]
PrivateKey = <PRIVATE_KEY_КЛИЕНТА>
Address = 10.10.0.13/32
DNS = 10.10.0.1, 1.1.1.1
MTU = 1280

[Peer]
PublicKey = RL0dKV7TqTfyiMd61AHleaMvad/jPXvmg54D3rIt0gU=
Endpoint = 109.248.170.181:51820
AllowedIPs = 0.0.0.0/0
PersistentKeepalive = 25
```

---

## 3. Первичное подключение и WireGuard-клиент в веб-интерфейсе Cudy
1. Подключите кабель провайдера в порт **WAN**, ПК — в порт **LAN** или к Wi-Fi роутера.
2. Откройте в браузере `http://cudy.net` или `http://192.168.10.1`, пройдите **Quick Setup** (тип WAN, имена Wi-Fi 2.4G/5G, пароль администратора).
3. Перейдите в **General Settings ➔ VPN**:
   - Переключите тумблер **VPN** в **Enable**.
   - В поле **Protocol** выберите **WireGuard**.
   - Нажмите **Browse** и импортируйте готовый `.conf` файл (проверьте `DNS = 10.10.0.1`, `MTU = 1280`, `PersistentKeepalive = 25`).
   - Нажмите **Save & Apply**.

---

## 4. Раздельное туннелирование (`VPN Policy`)
В разделе **General Settings ➔ VPN ➔ VPN Policy**:
- **Режим `Domain` (по доменам — рекомендуется):** добавьте целевые домены (`youtube.com`, `youtu.be`, `googlevideo.com`, `ytimg.com`, `gemini.google.com`, `aistudio.google.com`, `generativelanguage.googleapis.com`, `openai.com`, `chatgpt.com`, `whatsapp.com`, `whatsapp.net`, `github.com`), чтобы весь остальной трафик РФ шёл напрямую без потери скорости.
- **Режим по устройствам:** установите **Default Rule** (`Ban all devices` или `Allow all devices`) и в **System Status ➔ Devices ➔ VPN** включите туннель только нужным клиентам.
- **VPN Kill Switch:** оставляйте **выключенным** при использовании выборочной маршрутизации.

---

## 5. Проверка работы
1. В **System Status** должен отобразиться активный статус WireGuard и обмен пакетами.
2. На устройстве за VPN проверьте внешний IP (`109.248.170.181`, Казахстан), на обычных ресурсах РФ — прямой провайдерский канал.
