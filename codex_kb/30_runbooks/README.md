# Runbooks Index

Дата обновления: 2026-05-10

Этот раздел хранит повторяемые процедуры.

## Files

- `VPS_DISASTER_RECOVERY_RUNBOOK.md` - полное аварийное резервное копирование и пошаговый разворот VPS за 20–30 минут (Postgres Pro 14, 1С, Docker, WireGuard, OpenVPN, AI-проекты).
- `CUDY_WR1300_VPN_SETUP.md` - настройка роутера Cudy WR1300 с VPS WireGuard (`109.248.170.181:51820`) и раздельным туннелированием `VPN Policy`.
- `SERVER_OPS_RUNBOOK.md` - safe VPS checks and server operations.
- `N8N_1C_ODATA_RUNBOOK.md` - n8n access to 1C through OData.
- `RAG_SYNC_RUNBOOK.md` - sync markdown Single Source of Truth into `marketing_db.knowledge_base`.
- `TENDER_DATA_RUNBOOK.md` - tender data, AST GOZ, PDF/Excel workflows.
- `LOCAL_INVENTORY_RUNBOOK.md` - local computer inventory workflow.
- `MIKHAIL_VPS_MIGRATION_PREP.md` - ТЗ и чек-лист подготовки проектов Михаила к смене IP / переезду VPS (вынос адресов, аудит БД/cron, smoke-check).

## Rule

Runbooks may include commands, but commands must use placeholders for secrets and follow `SECURITY_POLICY.md`.
