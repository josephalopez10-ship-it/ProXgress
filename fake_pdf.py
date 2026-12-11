"""Builds small MADE-UP PDFs for the checks (check_import.py and check_menu.py).

Each page is drawn as a grid table of rows, plus a note outside the table. Written by
hand, so no extra packages are needed. Real drawings are never used in the checks.
"""

from pathlib import Path


def _escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(rows, note):
    col_w, row_h, left, top = 58, 14, 20, 560
    ops = ["0.5 w"]
    if rows:
        cols = len(rows[0])
        bottom = top - row_h * len(rows)
        for i in range(len(rows) + 1):                       # horizontal lines
            y = top - i * row_h
            ops.append(f"{left} {y} m {left + col_w * cols} {y} l S")
        for j in range(cols + 1):                            # vertical lines
            x = left + j * col_w
            ops.append(f"{x} {top} m {x} {bottom} l S")
        for i, row in enumerate(rows):
            for j, cell in enumerate(row):
                if cell:
                    x, y = left + j * col_w + 2, top - (i + 1) * row_h + 4
                    ops.append(f"BT /F1 5 Tf {x} {y} Td ({_escape(cell.replace(chr(10), ' '))}) Tj ET")
    ops.append(f"BT /F1 8 Tf {left} 40 Td ({_escape(note)}) Tj ET")
    return "\n".join(ops).encode("latin-1")


def make_test_pdf(path, pages, note="NOTE: THIS LINE IS NOT IN THE TABLE"):
    """Write a PDF with one page per item in pages. Each item is a list of rows (a table),
    or [] for a page with no table.
        make_test_pdf("t.pdf", [[HEADER, ROW1, ROW2], [], [HEADER, ROW3]])   -> 3 pages
    """
    width = 58 * 15 + 40
    page_ids = [3 + 2 * i for i in range(len(pages))]        # each page + its content stream
    font_id = 3 + 2 * len(pages)
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in page_ids)}] "
           f"/Count {len(pages)} >>".encode(),
        font_id: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for page_id, rows in zip(page_ids, pages):
        stream = _page_stream(rows, note)
        objects[page_id] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} 612] "
                            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                            f"/Contents {page_id + 1} 0 R >>").encode()
        objects[page_id + 1] = (b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
                                + stream + b"\nendstream")

    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for number in sorted(objects):
        offsets[number] = len(out)
        out += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    xref = len(out)
    count = max(objects) + 1
    out += f"xref\n0 {count}\n0000000000 65535 f \n".encode()
    for number in range(1, count):
        out += f"{offsets[number]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    Path(path).write_bytes(bytes(out))
