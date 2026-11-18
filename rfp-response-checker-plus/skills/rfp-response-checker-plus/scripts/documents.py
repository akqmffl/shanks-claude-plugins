"""Local document ingestion; original bytes remain outside generated text."""
import csv
import hashlib
import io
from html.parser import HTMLParser
from pathlib import Path


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []; self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'noscript'): self.hidden += 1
        if tag in ('p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3'): self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'noscript'): self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden: self.parts.append(data)


def extract(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    if len(raw) > 100 * 1024 * 1024: raise ValueError('Document exceeds 100 MiB; split it explicitly.')
    ext = path.suffix.lower()
    units, warnings = [], []
    if ext == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted: raise ValueError('Encrypted PDF: provide an unlocked copy.')
        for i, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ''
            units.append({'location': f'page:{i}', 'text': text})
            if not text.strip(): warnings.append(f'page:{i}:needs_visual_ocr')
    elif ext == '.docx':
        from docx import Document
        document = Document(io.BytesIO(raw))
        from docx.oxml.ns import qn
        for i, block in enumerate(document.element.body, 1):
            if block.tag == qn('w:tbl'):
                text = '\n'.join(' | '.join(''.join(c.itertext()) for c in row) for row in block if row.tag == qn('w:tr'))
                # python-docx cell.text avoids XML itertext's duplicated runs.
                from docx.table import Table
                text = '\n'.join(' | '.join(c.text for c in row.cells) for row in Table(block,document).rows)
            else:
                from docx.text.paragraph import Paragraph
                text = Paragraph(block, document).text if block.tag == qn('w:p') else ''
            if text.strip(): units.append({'location': f'block:{i}', 'text': text})
    elif ext == '.xlsx':
        from openpyxl import load_workbook
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
        try:
            for sheet in book:
                for i, row in enumerate(sheet.iter_rows(values_only=True), 1):
                    values = [str(x) if x is not None else '' for x in row]
                    if any(values): units.append({'location':f'sheet:{sheet.title}:row:{i}', 'text':' | '.join(values)})
        finally: book.close()
    elif ext == '.xls':
        import xlrd
        book = xlrd.open_workbook(file_contents=raw)
        for sheet in book.sheets():
            for i in range(sheet.nrows):
                units.append({'location':f'sheet:{sheet.name}:row:{i+1}', 'text':' | '.join(str(v) for v in sheet.row_values(i))})
    elif ext in ('.txt', '.md', '.csv', '.html', '.htm', '.json'):
        text = raw.decode('utf-8-sig')
        if ext in ('.html', '.htm'):
            parser = PlainHTML(); parser.feed(text); text = ''.join(parser.parts)
        if ext == '.csv':
            units = [{'location':f'row:{i}', 'text':' | '.join(row)} for i,row in enumerate(csv.reader(io.StringIO(text)),1)]
        else:
            units = [{'location':f'line:{i}', 'text':line} for i,line in enumerate(text.splitlines(),1)]
    else: raise ValueError(f'Unsupported extension: {ext}')
    return {'path':str(path), 'name':path.name, 'sha256':hashlib.sha256(raw).hexdigest(), 'bytes':len(raw), 'units':units, 'warnings':warnings}


def chunks(units, size=6000):
    result = []
    for unit in units:
        text = unit['text']
        for start in range(0, len(text), size):
            value = text[start:start+size]
            if value.strip(): result.append({'location':unit['location'], 'offset':start, 'text':value})
    # Retain every character within nonempty units; never silently cap long RFPs.
    return result


def render_pdf(path, output, pages=None):
    import pypdfium2 as pdfium
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    document = pdfium.PdfDocument(str(path))
    results = []
    try:
        for i in (pages if pages is not None else range(len(document))):
            if type(i) is not int or not 0 <= i < len(document): raise ValueError('Invalid zero-based page index')
            page = document[i]; bitmap = page.render(scale=1.5)
            filename = output / f'page-{i+1}.png'
            bitmap.to_pil().save(filename)
            results.append(str(filename)); bitmap.close(); page.close()
    finally: document.close()
    return results
