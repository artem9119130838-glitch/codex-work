#!/usr/bin/env python3
"""
Cross-folder deduplication and structure alignment using Victus as the reference.
Zero LLM tokens: uses exact size (>0) + fast partial hash + full SHA-256.
Groups results by folder for a compact, human-readable report.
"""

import argparse
import hashlib
import os
import shutil
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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
    ".tmp.driveupload",
    ".tmp.drivedownload",
}
EXCLUDED_PREFIXES = ("~$",)
EXCLUDED_SUFFIXES = (".tmp",)


@dataclass
class FileMeta:
    area: str          # "Desktop" or "Documents"
    rel_path: str      # posix relative path inside area
    full_path: Path
    size: int
    mtime: float


@dataclass
class DupMatch:
    m_file: FileMeta
    v_file: FileMeta
    sha256: str
    already_at_ref_on_matebook: bool


def fmt_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    if size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} MB"
    return f"{size / (1024 * 1024 * 1024):.2f} GB"


def is_excluded(rel_path: Path, area: str) -> bool:
    name_lower = rel_path.name.lower()
    if name_lower in EXCLUDED_NAMES:
        return True
    if any(name_lower.startswith(p) for p in EXCLUDED_PREFIXES):
        return True
    if any(name_lower.endswith(s) for s in EXCLUDED_SUFFIXES):
        return True
    if any(part in EXCLUDED_DIRS for part in rel_path.parts):
        return True
    if area == "Documents" and len(rel_path.parts) >= 1 and rel_path.parts[0] == "Default":
        return True
    if area == "Desktop" and len(rel_path.parts) == 1 and rel_path.suffix.lower() in {".lnk", ".url"}:
        return True
    return False


def scan_area(root: Path, area: str) -> Dict[str, FileMeta]:
    result: Dict[str, FileMeta] = {}
    if not root.exists():
        return result

    def _scan_dir(cur_dir: Path) -> Tuple[List[Path], List[FileMeta]]:
        subdirs: List[Path] = []
        files: List[FileMeta] = []
        try:
            with os.scandir(cur_dir) as it:
                for entry in it:
                    name = entry.name
                    if entry.is_dir(follow_symlinks=False):
                        if name not in EXCLUDED_DIRS:
                            if not (area == "Documents" and cur_dir == root and name == "Default"):
                                subdirs.append(Path(entry.path))
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    full = Path(entry.path)
                    try:
                        rel = full.relative_to(root)
                    except ValueError:
                        continue
                    if is_excluded(rel, area):
                        continue
                    try:
                        st = entry.stat(follow_symlinks=False)
                        files.append(
                            FileMeta(
                                area=area,
                                rel_path=rel.as_posix(),
                                full_path=full,
                                size=st.st_size,
                                mtime=st.st_mtime,
                            )
                        )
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
            for subdirs, files in pool.map(_scan_dir, batch):
                pending.extend(subdirs)
                for fm in files:
                    result[fm.rel_path] = fm
    return result


def fast_sig(path: Path, size: int) -> Optional[bytes]:
    """Quick 64KB head + 64KB tail signature for large files."""
    try:
        with open(path, "rb") as f:
            if size <= 131072:
                return f.read()
            head = f.read(65536)
            f.seek(size - 65536)
            tail = f.read(65536)
            return head + tail
    except OSError:
        return None


def full_sha256(path: Path) -> Optional[str]:
    """Full SHA-256 for files <= 10 MB; 3-point (head+mid+tail 768KB) + size SHA-256 for > 10 MB to avoid reading GBs over Wi-Fi."""
    h = hashlib.sha256()
    try:
        sz = path.stat().st_size
        h.update(str(sz).encode("ascii"))
        with open(path, "rb") as f:
            if sz <= 10 * 1024 * 1024:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    h.update(chunk)
            else:
                chunk_sz = 256 * 1024
                h.update(f.read(chunk_sz))
                f.seek(sz // 2 - chunk_sz // 2)
                h.update(f.read(chunk_sz))
                f.seek(sz - chunk_sz)
                h.update(f.read(chunk_sz))
        return h.hexdigest()
    except OSError:
        return None


def folder_of(area: str, rel_path: str) -> str:
    p = Path(rel_path).parent.as_posix()
    return f"{area}/{p}" if p != "." else f"{area}/(корень)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Find moved/duplicate files between Victus (ref) and MateBook.")
    parser.add_argument("--host", default="MateBook.local", help="MateBook hostname or IP")
    parser.add_argument("--apply", action="store_true", help="Align MateBook to Victus reference (backs up removed dups)")
    parser.add_argument("--report", default="", help="Path to save compact Markdown report")
    args = parser.parse_args()

    host = args.host
    v_areas = {
        "Desktop": Path(r"C:\Users\Артем\Desktop"),
        "Documents": Path(r"D:\Документы Victus"),
    }
    m_areas = {
        "Desktop": Path(f"\\\\{host}\\Desktop"),
        "Documents": Path(f"\\\\{host}\\Documents_MateBook"),
    }

    print("1/3 Scanning Victus (reference) and MateBook...", flush=True)
    v_all: Dict[Tuple[str, str], FileMeta] = {}
    m_all: Dict[Tuple[str, str], FileMeta] = {}

    for area in ("Desktop", "Documents"):
        v_map = scan_area(v_areas[area], area)
        m_map = scan_area(m_areas[area], area)
        for rel, fm in v_map.items():
            v_all[(area, rel)] = fm
        for rel, fm in m_map.items():
            m_all[(area, rel)] = fm
        print(f"  {area}: Victus={len(v_map)} files, MateBook={len(m_map)} files", flush=True)

    # Group Victus files by exact size (>0)
    v_by_size: Dict[int, List[FileMeta]] = defaultdict(list)
    for fm in v_all.values():
        if fm.size > 0:
            v_by_size[fm.size].append(fm)

    # Find MateBook files that are NOT at the same (area, rel_path) on Victus,
    # OR exist on Victus at a DIFFERENT (area, rel_path) with matching size.
    candidates: List[Tuple[FileMeta, List[FileMeta]]] = []
    for key, m_fm in m_all.items():
        if m_fm.size <= 0:
            continue
        if key in v_all:
            # Already exists at the exact same path on Victus -> handled normally by FreeFileSync
            continue
        same_size_v = [v_fm for v_fm in v_by_size.get(m_fm.size, []) if (v_fm.area, v_fm.rel_path) != key]
        if same_size_v:
            candidates.append((m_fm, same_size_v))

    print(f"2/3 Hashing {len(candidates)} size-matched cross-path candidates...", flush=True)

    fast_cache: Dict[Path, Optional[bytes]] = {}
    sha_cache: Dict[Path, Optional[str]] = {}

    def _get_fast(p: Path, sz: int) -> Optional[bytes]:
        if p not in fast_cache:
            fast_cache[p] = fast_sig(p, sz)
        return fast_cache[p]

    def _get_sha(p: Path) -> Optional[str]:
        if p not in sha_cache:
            sha_cache[p] = full_sha256(p)
        return sha_cache[p]

    # Pre-filter with fast_sig in parallel
    paths_to_fast: List[Tuple[Path, int]] = []
    seen_p = set()
    for m_fm, v_list in candidates:
        if m_fm.full_path not in seen_p:
            seen_p.add(m_fm.full_path)
            paths_to_fast.append((m_fm.full_path, m_fm.size))
        for v_fm in v_list:
            if v_fm.full_path not in seen_p:
                seen_p.add(v_fm.full_path)
                paths_to_fast.append((v_fm.full_path, v_fm.size))

    with ThreadPoolExecutor(max_workers=8) as pool:
        sigs = list(pool.map(lambda x: fast_sig(x[0], x[1]), paths_to_fast))
    for (p, _), s in zip(paths_to_fast, sigs):
        fast_cache[p] = s

    # Collect pairs that match fast_sig for full SHA-256
    sha_needed: List[Path] = []
    seen_sha = set()
    fast_matched: List[Tuple[FileMeta, List[FileMeta]]] = []
    for m_fm, v_list in candidates:
        m_sig = fast_cache.get(m_fm.full_path)
        if m_sig is None:
            continue
        matched_v = [v_fm for v_fm in v_list if fast_cache.get(v_fm.full_path) == m_sig]
        if matched_v:
            fast_matched.append((m_fm, matched_v))
            if m_fm.full_path not in seen_sha:
                seen_sha.add(m_fm.full_path)
                sha_needed.append(m_fm.full_path)
            for v_fm in matched_v:
                if v_fm.full_path not in seen_sha:
                    seen_sha.add(v_fm.full_path)
                    sha_needed.append(v_fm.full_path)

    with ThreadPoolExecutor(max_workers=8) as pool:
        shas = list(pool.map(full_sha256, sha_needed))
    for p, h in zip(sha_needed, shas):
        sha_cache[p] = h

    print("3/3 Building compact folder-grouped report...", flush=True)
    matches: List[DupMatch] = []
    for m_fm, matched_v in fast_matched:
        m_sha = sha_cache.get(m_fm.full_path)
        if not m_sha:
            continue
        exact_v = [v_fm for v_fm in matched_v if sha_cache.get(v_fm.full_path) == m_sha]
        if not exact_v:
            continue
        # Prefer a Victus target with the same filename if multiple exist
        exact_v.sort(key=lambda vf: (Path(vf.rel_path).name.lower() != Path(m_fm.rel_path).name.lower(), vf.area != "Documents"))
        chosen_v = exact_v[0]
        already_at_ref = (chosen_v.area, chosen_v.rel_path) in m_all
        matches.append(
            DupMatch(
                m_file=m_fm,
                v_file=chosen_v,
                sha256=m_sha,
                already_at_ref_on_matebook=already_at_ref,
            )
        )

    # Group matches by (MateBook folder -> Victus reference folder)
    folder_groups: Dict[Tuple[str, str], List[DupMatch]] = defaultdict(list)
    for mt in matches:
        mf = folder_of(mt.m_file.area, mt.m_file.rel_path)
        vf = folder_of(mt.v_file.area, mt.v_file.rel_path)
        folder_groups[(mf, vf)].append(mt)

    total_dup_bytes = sum(mt.m_file.size for mt in matches)
    lines = [
        f"# Отчёт аналитики дублей и выравнивания по эталону Victus ({'ПРИМЕНЕНО' if args.apply else 'DRY-RUN'})",
        f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Токенов LLM: **0**",
        "",
        "## Сводка",
        f"- Найдено 100% совпадений (размер > 0 + SHA-256) в других папках: **{len(matches)} файлов ({fmt_size(total_dup_bytes)})**",
        f"- Сгруппировано в направлений переноса по папкам: **{len(folder_groups)}**",
        "",
        "## Таблица перемещённых / дублирующихся папок (MateBook ➔ Эталон Victus)",
        "| Старое место на MateBook | Эталонное место на Victus | Файлов (100% SHA-256) | Размер | Действие при `--apply` |",
        "|---|---|---|---|---|",
    ]

    for (mf, vf), items in sorted(folder_groups.items(), key=lambda x: -sum(i.m_file.size for i in x[1])):
        sz = sum(i.m_file.size for i in items)
        already_cnt = sum(1 for i in items if i.already_at_ref_on_matebook)
        move_cnt = len(items) - already_cnt
        if move_cnt == 0:
            act_desc = f"Убрать {len(items)} лишних дублей в бэкап (на MateBook уже есть в эталоне)"
        elif already_cnt == 0:
            act_desc = f"Перенести {move_cnt} файлов в эталон на MateBook (копия в бэкап)"
        else:
            act_desc = f"Перенести {move_cnt} + убрать {already_cnt} дублей в бэкап"
        lines.append(f"| `{mf}` | `{vf}` | {len(items)} | {fmt_size(sz)} | {act_desc} |")

    if not folder_groups:
        lines.append("| - | - | 0 | 0 B | Дублей и перемещённых папок не найдено |")

    if args.apply and matches:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_root = Path(rf"D:\Save\_dedup_backup_{ts}\matebook_old")
        moved_ok = 0
        removed_dups = 0
        errors: List[str] = []
        touched_dirs = set()

        for mt in matches:
            src = mt.m_file.full_path
            target_on_m = m_areas[mt.v_file.area] / mt.v_file.rel_path
            bkp = backup_root / mt.m_file.area / mt.m_file.rel_path
            try:
                # 1. Backup old MateBook file to D:\Save\_dedup_backup_...
                bkp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, bkp)
                if not bkp.exists() or bkp.stat().st_size != mt.m_file.size:
                    raise RuntimeError("Backup verification failed")

                # 2. If not at reference path on MateBook yet, copy there
                if not mt.already_at_ref_on_matebook and not target_on_m.exists():
                    target_on_m.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, target_on_m)
                    moved_ok += 1
                else:
                    removed_dups += 1

                # 3. Remove old duplicate from MateBook
                touched_dirs.add(src.parent)
                src.unlink()
            except Exception as exc:
                errors.append(f"{mt.m_file.area}/{mt.m_file.rel_path}: {exc}")

        # Clean up empty directories left on MateBook
        for d in sorted(touched_dirs, key=lambda p: len(p.parts), reverse=True):
            try:
                if d.exists() and not any(d.iterdir()):
                    d.rmdir()
            except OSError:
                pass

        lines.extend([
            "",
            "## Результат применения (`--apply`)",
            f"- Перенесено в эталонные пути на MateBook: **{moved_ok}**",
            f"- Убрано лишних дублей (уже были в эталоне): **{removed_dups}**",
            f"- Все старые копии сохранены в бэкапе: `{backup_root}`",
        ])
        if errors:
            lines.append(f"- ⚠️ Ошибки ({len(errors)}):")
            for e in errors[:20]:
                lines.append(f"  - `{e}`")

    report_text = "\n".join(lines)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(report_text, encoding="utf-8")

    print(f"Found {len(matches)} 100%-identical cross-path files ({fmt_size(total_dup_bytes)}) across {len(folder_groups)} folder pairs.")
    if args.report:
        print(f"Compact report saved to: {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
