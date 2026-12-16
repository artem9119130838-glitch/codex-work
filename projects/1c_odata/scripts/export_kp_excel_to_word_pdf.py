# -*- coding: utf-8 -*-
r"""
export_kp_excel_to_word_pdf.py
Канонический скрипт второго этапа: берет проверенный пользователем Excel-файл КП
(с уже выставленными наценками на листе 'Конечное'), извлекает клиентскую таблицу
(колонки A, B, C, D, J, K и итог K24), формирует Word (.docx) на бланке ООО «ЦИ ЛИНЬ»
и экспортирует в PDF (.pdf) через нативный Microsoft Word.

Использование:
    py projects/1c_odata/scripts/export_kp_excel_to_word_pdf.py --excel "D:\...\ОРИГИНАЛ ...xlsx"
"""
import argparse
from copy import deepcopy
from datetime import datetime
import os
import re
import subprocess
import sys
import openpyxl
from docx import Document

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_WORD_TEMPLATE = (
    r"D:\Документы Sync E\Рабочее\КП\Готовые КП\Word"
    r"\АНАЛОГ Упругий элемент Flender 250 (2 шт.) и пальцы Rupex 320 (48 шт.) (Аналог) — ООО «ЭНТЕЛ» -  LongWang ООО Ци Линь.docx"
)
DEFAULT_WORD_DIR = r"D:\Документы Sync E\Рабочее\КП\Готовые КП\Word"
DEFAULT_PDF_DIR = r"D:\Документы Sync E\Рабочее\КП\Готовые КП\PDF"


def fmt_rub(val: float) -> str:
    """Format float as '23 195,36 ₽'."""
    s = f"{float(val):,.2f}".replace(",", " ").replace(".", ",")
    return f"{s} ₽"


def extract_customer_from_filename(excel_path: str) -> str:
    """Extract customer name between '— ' and ' -  LongWang' if present."""
    base = os.path.splitext(os.path.basename(excel_path))[0]
    m = re.search(r"—\s*(.+?)\s*-\s*LongWang", base, re.I)
    if m:
        return m.group(1).strip()
    return ""


def read_excel_kp_table(excel_path: str) -> dict:
    """Read visible positions (rows 3..23) and total from sheet 'Конечное' (columns A, B, C, D, J, K)."""
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb.worksheets[0]

    items = []
    for r in range(3, 24):
        if ws.row_dimensions[r].hidden:
            continue
        name = ws.cell(r, 2).value
        qty = ws.cell(r, 4).value
        if name is None or str(name).strip() == "":
            continue
        if qty is None or qty == 0:
            continue
        idx_val = ws.cell(r, 1).value or (len(items) + 1)
        art_val = ws.cell(r, 3).value or ""
        unit_rub = ws.cell(r, 10).value or 0
        sum_rub = ws.cell(r, 11).value or 0

        qty_fmt = int(qty) if isinstance(qty, (int, float)) and float(qty).is_integer() else qty
        items.append(
            {
                "num": str(idx_val),
                "name": str(name).strip(),
                "article": str(art_val).strip(),
                "qty": str(qty_fmt),
                "unit_rub": fmt_rub(unit_rub),
                "sum_rub": fmt_rub(sum_rub),
            }
        )

    total_rub = ws.cell(24, 11).value
    if total_rub is None:
        # Fallback sum if K24 wasn't cached
        total_rub = sum(float(ws.cell(r, 11).value or 0) for r in range(3, 24) if ws.cell(r, 2).value)

    return {"items": items, "total_rub": fmt_rub(total_rub)}


def set_cell_text_preserve_style(cell, text: str) -> None:
    """Replace cell text while preserving the first paragraph and first run formatting."""
    if not cell.paragraphs:
        cell.text = text
        return
    p = cell.paragraphs[0]
    if p.runs:
        p.runs[0].text = text
        for extra_run in p.runs[1:]:
            extra_run.text = ""
    else:
        p.text = text
    for extra_p in cell.paragraphs[1:]:
        extra_p._element.getparent().remove(extra_p._element)


def build_word_kp(
    template_docx: str,
    output_docx: str,
    kp_data: dict,
    customer: str = "",
    kp_number: str = "",
    delivery_text: str = "",
) -> None:
    """Populate Word template with KP items, customer, delivery terms, and today's date."""
    doc = Document(template_docx)
    today_str = datetime.now().strftime("%d.%m.%Y")

    # Update date, delivery terms (and optional KP number) in paragraphs while preserving run styles
    for p in doc.paragraphs:
        txt = p.text
        if "Коммерческое предложение №" in txt:
            new_txt = re.sub(r"от\s+\d{2}\.\d{2}\.\d{4}", f"от {today_str}", txt)
            if kp_number:
                new_txt = re.sub(r"№\s*[^\s]+", f"№ {kp_number}", new_txt)
            set_cell_text_preserve_style_paragraph(p, new_txt)
        elif delivery_text and "Срок поставки" in txt:
            set_cell_text_preserve_style_paragraph(p, f"Срок поставки {delivery_text}")
        elif "Расчет сделан по курсу руб/юань на" in txt:
            new_txt = re.sub(r"\d{2}\.\d{2}\.\d{4}", today_str, txt)
            set_cell_text_preserve_style_paragraph(p, new_txt)

    # Update Table 0: Заказчик
    if customer and len(doc.tables) >= 1:
        t0 = doc.tables[0]
        if len(t0.rows) >= 2:
            set_cell_text_preserve_style(t0.rows[1].cells[1], customer)

    # Update Table 1: Позиции и Итого с НДС
    if len(doc.tables) >= 2:
        t1 = doc.tables[1]
        # t1 has: row 0 = header, rows 1..-2 = sample item rows, row -1 = total row
        if len(t1.rows) < 3:
            raise ValueError("В шаблоне Word таблица позиций должна содержать минимум 3 строки")

        sample_tr = deepcopy(t1.rows[1]._tr)
        # Remove all existing item rows (between header and total row)
        for idx in range(len(t1.rows) - 2, 0, -1):
            tr = t1.rows[idx]._tr
            tr.getparent().remove(tr)

        total_tr = t1.rows[-1]._tr
        # Insert one cloned row per item right before total_tr
        for item in kp_data["items"]:
            new_tr = deepcopy(sample_tr)
            total_tr.addprevious(new_tr)

        # Now populate item rows (indices 1..len(items))
        for i, item in enumerate(kp_data["items"], start=1):
            row = t1.rows[i]
            set_cell_text_preserve_style(row.cells[0], item["num"])
            set_cell_text_preserve_style(row.cells[1], item["name"])
            set_cell_text_preserve_style(row.cells[2], item["article"])
            set_cell_text_preserve_style(row.cells[3], item["qty"])
            set_cell_text_preserve_style(row.cells[4], item["unit_rub"])
            set_cell_text_preserve_style(row.cells[5], item["sum_rub"])

        # Populate total row
        total_row = t1.rows[-1]
        set_cell_text_preserve_style(total_row.cells[5], kp_data["total_rub"])

    os.makedirs(os.path.dirname(output_docx), exist_ok=True)
    doc.save(output_docx)


def set_cell_text_preserve_style_paragraph(p, text: str) -> None:
    if p.runs:
        p.runs[0].text = text
        for extra_run in p.runs[1:]:
            extra_run.text = ""
    else:
        p.text = text


def convert_docx_to_pdf(docx_path: str, pdf_path: str) -> None:
    """Convert .docx to .pdf via native Microsoft Word COM (ExportAsFixedFormat = 17)."""
    os.makedirs(os.path.dirname(pdf_path), exist_ok=True)
    ps_script = r'''
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($env:KP_DOCX_PATH, $false, $true)
    if (Test-Path $env:KP_PDF_PATH) { Remove-Item -Force $env:KP_PDF_PATH }
    $doc.ExportAsFixedFormat($env:KP_PDF_PATH, 17)
    $doc.Close($false)
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}
'''
    env = os.environ.copy()
    env["KP_DOCX_PATH"] = docx_path
    env["KP_PDF_PATH"] = pdf_path
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Word COM PDF error: {res.stderr}\n{res.stdout}")


def main():
    parser = argparse.ArgumentParser(description="Экспорт проверенного Excel КП в Word и PDF")
    parser.add_argument("--excel", required=True, help="Путь к проверенному Excel-файлу КП")
    parser.add_argument("--word-template", default=DEFAULT_WORD_TEMPLATE, help="Путь к эталонному шаблону Word")
    parser.add_argument("--word-dir", default=DEFAULT_WORD_DIR, help="Папка сохранения Word")
    parser.add_argument("--pdf-dir", default=DEFAULT_PDF_DIR, help="Папка сохранения PDF")
    parser.add_argument("--customer", default="", help="Наименование заказчика (если не извлекается из имени файла)")
    parser.add_argument("--kp-number", default="", help="Номер КП (опционально, например 118/26)")
    parser.add_argument("--delivery-text", default="", help="Срок поставки (например: '85-95 календарных дней с момента оплаты')")
    args = parser.parse_args()

    kp_data = read_excel_kp_table(args.excel)
    if not kp_data["items"]:
        raise RuntimeError("На листе 'Конечное' не найдено видимых позиций для экспорта")

    customer = args.customer or extract_customer_from_filename(args.excel)
    base_name = os.path.splitext(os.path.basename(args.excel))[0]
    output_docx = os.path.join(args.word_dir, f"{base_name}.docx")
    output_pdf = os.path.join(args.pdf_dir, f"{base_name}.pdf")

    print(f"Позиций из Excel: {len(kp_data['items'])}, Итого с НДС: {kp_data['total_rub']}")
    print(f"Заказчик: {customer}")

    build_word_kp(
        args.word_template,
        output_docx,
        kp_data,
        customer=customer,
        kp_number=args.kp_number,
        delivery_text=args.delivery_text,
    )
    print(f"[OK] Word сохранен: {output_docx}")

    convert_docx_to_pdf(output_docx, output_pdf)
    print(f"[OK] PDF сохранен:  {output_pdf}")


if __name__ == "__main__":
    main()
