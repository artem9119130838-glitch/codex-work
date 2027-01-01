#!/usr/bin/env python3
"""
Two-way dry-run & safe sync between Victus (local) and MateBook (via SMB \\MateBook.local).
Preserves mtime, never deletes files, backs up overwritten files to D:\\Save\\_sync_backup_*.
"""

import argparse
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MTIME_TOLERANCE_SEC = 2.0
CUTOFF_DATE = datetime(2026, 12, 7, 0, 0, 0).timestamp()

EXCLUDED_NAMES = {
    "desktop.ini",
    "thumbs.db",
    ".ds_store",
    "setup_lan_sync_shares.bat",
    "setup_lan_sync_shares.ps1",
}
EXCLUDED_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    ".tmp.driveupload",
    ".tmp.drivedownload",
}
EXCLUDED_PREFIXES = ("~$",)
EXCLUDED_SUFFIXES = (".tmp",)


@dataclass
class FileAction:
    pair_name: str
    rel_path: str
    action: str  # TO_MATEBOOK, TO_VICTUS, UPDATE_MATEBOOK, UPDATE_VICTUS
    src_path: Path
    dst_path: Path
    src_size: int
    dst_size: Optional[int]
    src_mtime: float
    dst_mtime: Optional[float]
    note: str = ""


def fmt_dt(ts: Optional[float]) -> str:
    if ts is None:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def fmt_size(size: Optional[int]) -> str:
    if size is None:
        return "-"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


def is_excluded(rel_path: Path, is_desktop_root_check: bool) -> bool:
    name_lower = rel_path.name.lower()
    if name_lower in EXCLUDED_NAMES:
        return True
    if any(name_lower.startswith(p) for p in EXCLUDED_PREFIXES):
        return True
    if any(name_lower.endswith(s) for s in EXCLUDED_SUFFIXES):
        return True
    if any(part in EXCLUDED_DIRS for part in rel_path.parts):
        return True
    # Exclude .lnk / .url shortcuts only in the root of Desktop
    if is_desktop_root_check and len(rel_path.parts) == 1:
        if rel_path.suffix.lower() in {".lnk", ".url"}:
            return True
    return False


def scan_tree(root: Path, is_desktop: bool) -> Dict[str, Tuple[Path, int, float]]:
    result: Dict[str, Tuple[Path, int, float]] = {}
    if not root.exists():
        return result

    def _scan_one_dir(cur_dir: Path) -> Tuple[List[Path], List[Tuple[str, Path, int, float]]]:
        subdirs: List[Path] = []
        files: List[Tuple[str, Path, int, float]] = []
        try:
            with os.scandir(cur_dir) as it:
                for entry in it:
                    name = entry.name
                    if entry.is_dir(follow_symlinks=False):
                        if name not in EXCLUDED_DIRS:
                            subdirs.append(Path(entry.path))
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    full = Path(entry.path)
                    try:
                        rel = full.relative_to(root)
                    except ValueError:
                        continue
                    if is_excluded(rel, is_desktop):
                        continue
                    try:
                        st = entry.stat(follow_symlinks=False)
                        files.append((rel.as_posix(), full, st.st_size, st.st_mtime))
                    except OSError:
                        continue
        except OSError:
            pass
        return subdirs, files

    pending = [root]
    with ThreadPoolExecutor(max_workers=16) as pool:
        while pending:
            batch = pending[:64]
            pending = pending[64:]
            for subdirs, files in pool.map(_scan_one_dir, batch):
                pending.extend(subdirs)
                for k, full, sz, mt in files:
                    result[k] = (full, sz, mt)
    return result


def get_git_summary(repo_path: Path, label: str) -> List[str]:
    lines = [f"### Git-статус: {label} (`{repo_path}`)"]
    if not (repo_path / ".git").exists():
        lines.append("- ⚠️ Не найден `.git` или папка недоступна по сети.")
        return lines
    try:
        status = subprocess.check_output(
            ["git", "-C", str(repo_path), "status", "--short", "--branch"],
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        ).strip()
        log_out = subprocess.check_output(
            ["git", "-C", str(repo_path), "log", "-n", "3", "--oneline"],
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        ).strip()
        lines.append("```text")
        lines.append(status)
        lines.append("--- Последние 3 коммита ---")
        lines.append(log_out)
        lines.append("```")
    except Exception as exc:
        lines.append(f"- ⚠️ Ошибка чтения Git: `{exc}`")
    return lines


def get_git_untracked_or_ignored(repo_path: Path) -> set[str]:
    """Return set of relative posix paths tracked by Git so we don't duplicate Git-managed files."""
    tracked: set[str] = set()
    if not (repo_path / ".git").exists():
        return tracked
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_path), "ls-files"],
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        for line in out.splitlines():
            line = line.strip()
            if line:
                tracked.add(line)
    except Exception:
        pass
    return tracked


def compare_pair(
    pair_name: str,
    victus_root: Path,
    matebook_root: Path,
    is_desktop: bool = False,
    ignore_rel_set: Optional[set[str]] = None,
) -> Tuple[List[FileAction], Optional[str]]:
    if not victus_root.exists():
        return [], f"Локальная папка не найдена: `{victus_root}`"
    if not matebook_root.exists():
        return [], f"Сетевая папка MateBook недоступна: `{matebook_root}`"

    v_files = scan_tree(victus_root, is_desktop)
    m_files = scan_tree(matebook_root, is_desktop)

    all_keys = sorted(set(v_files.keys()) | set(m_files.keys()))
    actions: List[FileAction] = []

    for key in all_keys:
        if ignore_rel_set and key in ignore_rel_set:
            continue
        in_v = key in v_files
        in_m = key in m_files

        if in_v and not in_m:
            v_path, v_size, v_mtime = v_files[key]
            actions.append(
                FileAction(
                    pair_name=pair_name,
                    rel_path=key,
                    action="TO_MATEBOOK",
                    src_path=v_path,
                    dst_path=matebook_root / key,
                    src_size=v_size,
                    dst_size=None,
                    src_mtime=v_mtime,
                    dst_mtime=None,
                )
            )
        elif in_m and not in_v:
            m_path, m_size, m_mtime = m_files[key]
            actions.append(
                FileAction(
                    pair_name=pair_name,
                    rel_path=key,
                    action="TO_VICTUS",
                    src_path=m_path,
                    dst_path=victus_root / key,
                    src_size=m_size,
                    dst_size=None,
                    src_mtime=m_mtime,
                    dst_mtime=None,
                )
            )
        else:
            v_path, v_size, v_mtime = v_files[key]
            m_path, m_size, m_mtime = m_files[key]
            diff = v_mtime - m_mtime
            if abs(diff) <= MTIME_TOLERANCE_SEC:
                if v_size != m_size:
                    actions.append(
                        FileAction(
                            pair_name=pair_name,
                            rel_path=key,
                            action="UPDATE_VICTUS" if m_mtime > v_mtime else "UPDATE_MATEBOOK",
                            src_path=m_path if m_mtime > v_mtime else v_path,
                            dst_path=v_path if m_mtime > v_mtime else m_path,
                            src_size=m_size if m_mtime > v_mtime else v_size,
                            dst_size=v_size if m_mtime > v_mtime else m_size,
                            src_mtime=m_mtime if m_mtime > v_mtime else v_mtime,
                            dst_mtime=v_mtime if m_mtime > v_mtime else m_mtime,
                            note="⚠️ РАЗНЫЙ РАЗМЕР при почти одинаковой дате",
                        )
                    )
                continue

            both_recent = v_mtime >= CUTOFF_DATE and m_mtime >= CUTOFF_DATE
            note = "⚠️ Оба изменялись после 07.12" if both_recent else ""
            if diff > MTIME_TOLERANCE_SEC:
                actions.append(
                    FileAction(
                        pair_name=pair_name,
                        rel_path=key,
                        action="UPDATE_MATEBOOK",
                        src_path=v_path,
                        dst_path=m_path,
                        src_size=v_size,
                        dst_size=m_size,
                        src_mtime=v_mtime,
                        dst_mtime=m_mtime,
                        note=note,
                    )
                )
            else:
                actions.append(
                    FileAction(
                        pair_name=pair_name,
                        rel_path=key,
                        action="UPDATE_VICTUS",
                        src_path=m_path,
                        dst_path=v_path,
                        src_size=m_size,
                        dst_size=v_size,
                        src_mtime=m_mtime,
                        dst_mtime=v_mtime,
                        note=note,
                    )
                )

    return actions, None


def apply_actions(actions: List[FileAction], backup_root: Path) -> Tuple[int, List[str]]:
    copied = 0
    errors: List[str] = []
    for act in actions:
        try:
            act.dst_path.parent.mkdir(parents=True, exist_ok=True)
            if act.dst_path.exists():
                side = "matebook_old" if act.action == "UPDATE_MATEBOOK" else "victus_old"
                bkp_path = backup_root / side / act.pair_name / act.rel_path
                bkp_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(act.dst_path, bkp_path)
            shutil.copy2(act.src_path, act.dst_path)
            copied += 1
        except Exception as exc:
            errors.append(f"[{act.pair_name}] {act.rel_path}: {exc}")
    return copied, errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Two-way sync between Victus and MateBook via Wi-Fi SMB.")
    parser.add_argument("--host", default="MateBook.local", help="MateBook hostname or IP (default: MateBook.local)")
    parser.add_argument("--apply", action="store_true", help="Actually copy files (default is dry-run)")
    parser.add_argument("--report", default="", help="Path to save Markdown report")
    args = parser.parse_args()

    host = args.host
    skills_matebook = Path(f"\\\\{host}\\GeminiConfig\\skills")
    if not skills_matebook.exists():
        skills_matebook = Path(f"\\\\{host}\\Users\\Artem\\.gemini\\config\\skills")

    pairs = [
        ("Desktop", Path(r"C:\Users\Артем\Desktop"), Path(f"\\\\{host}\\Desktop"), True, None),
        ("Documents", Path(r"D:\Документы Victus"), Path(f"\\\\{host}\\Documents_MateBook"), False, None),
        ("Codex_Personal", Path(r"C:\Codex\codex_personal"), Path(f"\\\\{host}\\Codex\\codex_personal"), False, None),
        ("Gemini_Skills", Path(r"C:\Users\Артем\.gemini\config\skills"), skills_matebook, False, None),
    ]

    # Check untracked/ignored files in C:\Codex (excluding codex_personal and .git)
    codex_v = Path(r"C:\Codex")
    codex_m = Path(f"\\\\{host}\\Codex")
    tracked_files = get_git_untracked_or_ignored(codex_v)

    all_actions: List[FileAction] = []
    warnings: List[str] = []

    for name, v_root, m_root, is_desk, ig in pairs:
        print(f"Scanning {name}...", flush=True)
        acts, warn = compare_pair(name, v_root, m_root, is_desktop=is_desk, ignore_rel_set=ig)
        if warn:
            warnings.append(f"- **{name}:** {warn}")
        all_actions.extend(acts)

    # Also check non-Git files in C:\Codex (excluding codex_personal which is already covered)
    if codex_m.exists():
        tracked_plus_personal = set(tracked_files)
        acts_codex_extra, warn_c = compare_pair(
            "Codex_Extra_NonGit",
            codex_v,
            codex_m,
            is_desktop=False,
            ignore_rel_set=tracked_plus_personal,
        )
        if warn_c:
            warnings.append(f"- **Codex_Extra_NonGit:** {warn_c}")
        # Filter out codex_personal prefix since it's already in Codex_Personal pair
        acts_codex_extra = [a for a in acts_codex_extra if not a.rel_path.startswith("codex_personal/")]
        all_actions.extend(acts_codex_extra)
    else:
        warnings.append(f"- **Codex_Extra_NonGit:** Сетевая папка MateBook недоступна: `{codex_m}`")

    # Build report
    report_lines = [
        f"# Отчёт {'ПРИМЕНЕНИЯ' if args.apply else 'ПРЕДПРОСМОТРА (--dry-run)'} синхронизации Victus ⮂ {host}",
        f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]

    if warnings:
        report_lines.append("## ⚠️ Предупреждения (недоступные папки)")
        report_lines.extend(warnings)
        report_lines.append("")

    report_lines.append("## Сверка Git-репозитория `C:\\Codex`")
    report_lines.extend(get_git_summary(codex_v, "Victus"))
    if codex_m.exists():
        report_lines.extend(get_git_summary(codex_m, "MateBook"))
    report_lines.append("")

    # Summary stats
    to_m = [a for a in all_actions if a.action in ("TO_MATEBOOK", "UPDATE_MATEBOOK")]
    to_v = [a for a in all_actions if a.action in ("TO_VICTUS", "UPDATE_VICTUS")]
    conflicts = [a for a in all_actions if a.note]

    report_lines.append("## Сводка по файлам")
    report_lines.append(f"- **Victus ➔ MateBook:** {len(to_m)} файлов ({fmt_size(sum(a.src_size for a in to_m))})")
    report_lines.append(f"- **MateBook ➔ Victus:** {len(to_v)} файлов ({fmt_size(sum(a.src_size for a in to_v))})")
    report_lines.append(f"- **Требуют внимания (оба изменялись / разный размер):** {len(conflicts)}")
    report_lines.append("")

    if all_actions:
        report_lines.append("## Детальный список изменений")
        report_lines.append("| Раздел | Действие | Файл | Источник (дата / размер) | Приёмник (дата / размер) | Примечание |")
        report_lines.append("|---|---|---|---|---|---|")
        for a in all_actions:
            arrow = "Victus ➔ MateBook (новый)" if a.action == "TO_MATEBOOK" else (
                "MateBook ➔ Victus (новый)" if a.action == "TO_VICTUS" else (
                    "Victus ➔ MateBook (обновить)" if a.action == "UPDATE_MATEBOOK" else "MateBook ➔ Victus (обновить)"
                )
            )
            report_lines.append(
                f"| {a.pair_name} | {arrow} | `{a.rel_path}` | {fmt_dt(a.src_mtime)} / {fmt_size(a.src_size)} | {fmt_dt(a.dst_mtime)} / {fmt_size(a.dst_size)} | {a.note} |"
            )
    else:
        report_lines.append("✅ Все доступные пары полностью синхронизированы, расхождений нет.")

    if args.apply and all_actions:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_root = Path(rf"D:\Save\_sync_backup_{ts}")
        copied, errors = apply_actions(all_actions, backup_root)
        report_lines.append("")
        report_lines.append("## Результат выполнения (`--apply`)")
        report_lines.append(f"- Скопировано/обновлено файлов: **{copied}** из {len(all_actions)}")
        report_lines.append(f"- Бэкапы заменённых файлов: `{backup_root}`")
        if errors:
            report_lines.append("- Ошибки:")
            for err in errors:
                report_lines.append(f"  - `{err}`")

    report_text = "\n".join(report_lines)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(report_text, encoding="utf-8")

    # Print concise summary to stdout
    print(f"Victus -> MateBook: {len(to_m)} files ({fmt_size(sum(a.src_size for a in to_m))})")
    print(f"MateBook -> Victus: {len(to_v)} files ({fmt_size(sum(a.src_size for a in to_v))})")
    print(f"Warnings: {len(warnings)}, Attention items: {len(conflicts)}")
    if args.report:
        print(f"Full report saved to: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
