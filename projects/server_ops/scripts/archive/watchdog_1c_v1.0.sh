#!/bin/bash
# 1C:Enterprise & Memory Health Watchdog
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

WEBHOOK_URL="https://n8n.3develop.ru/webhook/tender-security-alerts"
HOSTNAME=$(hostname)

# 1. Защита Swap: если своп отключен, включаем немедленно
swap_count=$(/sbin/swapon --show | wc -l)
if [ "$swap_count" -le 1 ]; then
    /sbin/swapon /Storage/swap0 2>/dev/null
    echo "$(date) [SWAP-FIX] Reactivated /Storage/swap0" >> /var/log/1c_watchdog.log
fi

# 2. Проверка памяти и зависания rphost
avail_mem=$(free -m | awk '/Mem:/ {print $7}')
rphost_pid=$(pgrep -f "1cv8.*rphost" | head -n 1)
rphost_mem_mb=0
if [ -n "$rphost_pid" ]; then
    rphost_kb=$(ps -p "$rphost_pid" -o rss= 2>/dev/null | tr -d ' ')
    if [ -n "$rphost_kb" ]; then
        rphost_mem_mb=$(( rphost_kb / 1024 ))
    fi
fi

avail_mem=${avail_mem:-1000}

# Триггер аварии: rphost больше 3.2 ГБ ИЛИ общая доступная память сервера меньше 500 МБ
if [ "$rphost_mem_mb" -gt 3200 ] || [ "$avail_mem" -lt 500 ]; then
    echo "$(date) [1C-WATCHDOG] Triggered! rphost: ${rphost_mem_mb}MB, Available RAM: ${avail_mem}MB. Restarting 1C..." >> /var/log/1c_watchdog.log
    systemctl restart srv1cv8-8.5.1.1150.service
    curl -s -X POST -H "Content-Type: application/json" \
      -d "{\"text\":\"🔄 [VPS Auto-Recovery] Сторож перезапустил службу 1С на $HOSTNAME (rphost: ${rphost_mem_mb}MB, свободная RAM: ${avail_mem}MB). Работа баз восстановлена.\"}" \
      "$WEBHOOK_URL" > /dev/null 2>&1 || true
fi
