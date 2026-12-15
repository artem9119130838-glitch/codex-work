#!/bin/bash
# 1C:Enterprise, Idle Session Cleanup & Memory Health Watchdog
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

DRY_RUN=0
if [ "$1" = "--dry-run" ]; then
    DRY_RUN=1
fi

ENV_FILE="/etc/1c_watchdog.env"
if [ -f "$ENV_FILE" ]; then
    # shellcheck disable=SC1090
    . "$ENV_FILE"
fi

WEBHOOK_URL="${WEBHOOK_URL:-https://n8n.3develop.ru/webhook/tender-security-alerts}"
HOSTNAME=$(hostname)
LOG_FILE="/var/log/1c_watchdog.log"
RAC_BIN="/opt/1cv8/x86_64/8.5.1.1150/rac"
RAS_BIN="/opt/1cv8/x86_64/8.5.1.1150/ras"
RAS_ADDR="127.0.0.1:1545"
IDLE_LIMIT_SEC="${IDLE_LIMIT_SEC:-1800}"

# 1. Защита Swap: если своп отключен, включаем немедленно
swap_count=$(/sbin/swapon --show | wc -l)
if [ "$swap_count" -le 1 ] && [ "$DRY_RUN" -eq 0 ]; then
    /sbin/swapon /Storage/swap0 2>/dev/null
    echo "$(date) [SWAP-FIX] Reactivated /Storage/swap0" >> "$LOG_FILE"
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

if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] rphost_mem=${rphost_mem_mb}MB, avail_ram=${avail_mem}MB, idle_limit=${IDLE_LIMIT_SEC}s"
fi

# Триггер аварии: rphost больше 3.2 ГБ ИЛИ общая доступная память сервера меньше 500 МБ
if [ "$rphost_mem_mb" -gt 3200 ] || [ "$avail_mem" -lt 500 ]; then
    if [ "$DRY_RUN" -eq 1 ]; then
        echo "[DRY-RUN] Would restart srv1cv8-8.5.1.1150.service (rphost: ${rphost_mem_mb}MB, avail: ${avail_mem}MB)"
    else
        echo "$(date) [1C-WATCHDOG] Triggered! rphost: ${rphost_mem_mb}MB, Available RAM: ${avail_mem}MB. Restarting 1C..." >> "$LOG_FILE"
        systemctl restart srv1cv8-8.5.1.1150.service
        curl -s -X POST -H "Content-Type: application/json" \
          -d "{\"text\":\"🔄 [VPS Auto-Recovery] Сторож перезапустил службу 1С на $HOSTNAME (rphost: ${rphost_mem_mb}MB, свободная RAM: ${avail_mem}MB). Работа баз восстановлена.\"}" \
          "$WEBHOOK_URL" > /dev/null 2>&1 || true
        exit 0
    fi
fi

# 3. Автоматическое завершение забытых неактивных клиентских сеансов (> IDLE_LIMIT_SEC)
if [ -x "$RAC_BIN" ] && [ -n "${CLUSTER_PWD:-}" ]; then
    if ! ss -tln | grep -q ":1545 "; then
        if [ -x "$RAS_BIN" ] && [ "$DRY_RUN" -eq 0 ]; then
            nohup "$RAS_BIN" cluster --port=1545 127.0.0.1:1540 >/tmp/ras_1c.log 2>&1 &
            sleep 2
        fi
    fi

    if ss -tln | grep -q ":1545 "; then
        CLID=$("$RAC_BIN" cluster list "$RAS_ADDR" 2>/dev/null | awk '/^cluster[[:space:]]*:/{print $3; exit}')
        if [ -n "$CLID" ]; then
            CLUSTER_USER="${CLUSTER_USER:-admin}"
            SESSIONS_OUT=$("$RAC_BIN" session list --cluster="$CLID" --cluster-user="$CLUSTER_USER" --cluster-pwd="$CLUSTER_PWD" "$RAS_ADDR" 2>/dev/null)
            if [ -n "$SESSIONS_OUT" ]; then
                printf '%s\n' "$SESSIONS_OUT" | python3 - "$IDLE_LIMIT_SEC" <<'PYEOF' | while IFS='|' read -r sid uname app idle_min; do
import sys
from datetime import datetime

limit_sec = int(sys.argv[1])
skip_apps = {"BackgroundJob", "JobScheduler", "SystemBackgroundJob", "SrvrConsole", "RAS", "COMConnection", ""}
now = datetime.now()

blocks = sys.stdin.read().strip().split("\n\n")
for block in blocks:
    if not block.strip():
        continue
    data = {}
    for line in block.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            data[k.strip()] = v.strip()
    sid = data.get("session", "")
    app = data.get("app-id", "")
    uname = data.get("user-name", "")
    last_active = data.get("last-active-at", "")
    if not sid or app in skip_apps or not last_active:
        continue
    try:
        dt = datetime.fromisoformat(last_active)
        idle_sec = (now - dt).total_seconds()
    except Exception:
        continue
    if idle_sec > limit_sec:
        print(f"{sid}|{uname}|{app}|{int(idle_sec // 60)}")
PYEOF
                    if [ "$DRY_RUN" -eq 1 ]; then
                        echo "[DRY-RUN] Would terminate idle session $sid (user=$uname, app=$app, idle=${idle_min}m)"
                    else
                        "$RAC_BIN" session terminate --cluster="$CLID" --cluster-user="$CLUSTER_USER" --cluster-pwd="$CLUSTER_PWD" --session="$sid" --error-message="Сеанс завершен автоматически из-за неактивности (более $((IDLE_LIMIT_SEC / 60)) мин)." "$RAS_ADDR" >/dev/null 2>&1
                        echo "$(date) [SESSION-CLEANUP] Terminated idle session $sid (user=$uname, app=$app, idle=${idle_min}m)" >> "$LOG_FILE"
                    fi
                done
            fi
        fi
    fi
fi
