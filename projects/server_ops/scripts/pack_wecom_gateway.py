#!/usr/bin/env python3
"""
Упаковщик релиза wecom-bitrix-gateway для безопасного деплоя на VPS (109.248.170.181:8002).

Функции:
- Исключает .git, .env, data/, logs/, __pycache__, .pytest_cache.
- Адаптирует docker-compose.yml под серверный docker-compose v1.25.0 (version: "3.8" -> "3.3") и Unix LF.
- Конвертирует .sh скрипты в Unix LF с правами 0755.
- По умолчанию работает в режиме --dry-run (показывает список файлов без создания архива).
"""

import argparse
import io
import os
import sys
import tarfile
from pathlib import Path

SKIP_NAMES = {".git", ".env", "data", "logs", "__pycache__", ".pytest_cache"}


def collect_files(repo_dir: Path) -> list[tuple[Path, str]]:
    """Собирает список (абсолютный_путь, относительный_posix_путь) для упаковки."""
    items: list[tuple[Path, str]] = []
    for root, dirs, files in os.walk(repo_dir):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_NAMES)
        for fname in sorted(files):
            if fname in SKIP_NAMES or fname.endswith(".pyc"):
                continue
            full_path = Path(root) / fname
            rel_path = full_path.relative_to(repo_dir).as_posix()
            items.append((full_path, rel_path))
    return items


def pack_release(repo_dir: Path, output_path: Path, apply: bool) -> int:
    """Упаковывает репозиторий в tar.gz или выводит dry-run сводку."""
    if not repo_dir.is_dir():
        print(f"[ERROR] Каталог репозитория не найден: {repo_dir}", file=sys.stderr)
        return 1

    items = collect_files(repo_dir)
    if not items:
        print(f"[ERROR] Нет файлов для упаковки в: {repo_dir}", file=sys.stderr)
        return 1

    if not apply:
        print(f"[DRY-RUN] Источник: {repo_dir}")
        print(f"[DRY-RUN] Целевой архив: {output_path}")
        print(f"[DRY-RUN] Будет упаковано файлов: {len(items)}")
        for _, rel in items[:15]:
            note = " (compose 3.8->3.3, LF)" if rel == "docker-compose.yml" else ""
            print(f"  - {rel}{note}")
        if len(items) > 15:
            print(f"  ... и ещё {len(items) - 15} файлов")
        print("[DRY-RUN] Для создания архива передайте --apply.")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output_path, "w:gz") as tf:
        for full_path, rel in items:
            if rel == "docker-compose.yml":
                data = (
                    full_path.read_bytes()
                    .replace(b'version: "3.8"', b'version: "3.3"')
                    .replace(b"version: '3.8'", b"version: '3.3'")
                    .replace(b"\r\n", b"\n")
                )
                ti = tarfile.TarInfo(rel)
                ti.size = len(data)
                ti.mode = 0o644
                tf.addfile(ti, io.BytesIO(data))
            elif rel.endswith(".sh"):
                data = full_path.read_bytes().replace(b"\r\n", b"\n")
                ti = tarfile.TarInfo(rel)
                ti.size = len(data)
                ti.mode = 0o755
                tf.addfile(ti, io.BytesIO(data))
            else:
                tf.add(full_path, arcname=rel)

    print(f"[OK] Упаковано файлов: {len(items)} -> {output_path} ({output_path.stat().st_size} байт)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Упаковщик релиза wecom-bitrix-gateway для VPS")
    parser.add_argument("--repo-dir", required=True, help="Путь к локальному клону wecom-bitrix-gateway")
    parser.add_argument("--output", default="wecom_gateway_release.tar.gz", help="Путь к итоговому .tar.gz")
    parser.add_argument("--apply", action="store_true", help="Создать архив (без флага — режим --dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="Явный режим предпросмотра (по умолчанию)")
    args = parser.parse_args()

    apply = bool(args.apply and not args.dry_run)
    return pack_release(Path(args.repo_dir).resolve(), Path(args.output).resolve(), apply=apply)


if __name__ == "__main__":
    raise SystemExit(main())
