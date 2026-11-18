from pathlib import Path
import csv
import json
import re
from common import file_hash


def script_sections(text):
    """Parse explicit Slide N / 슬라이드 N sections; never guess ambiguous mapping."""
    headings=list(re.finditer(r'(?im)^\s*#{0,6}\s*(?:slide|슬라이드)\s+(\d+)(?:\s*\[([A-Za-z0-9_-]+)\])?[^\n]*\n',text))
    sections=[];seen=set()
    for i,m in enumerate(headings):
        number=int(m[1]);sid=m[2]
        if number in seen:raise ValueError('Duplicate script slide number')
        seen.add(number);body=text[m.end():headings[i+1].start() if i+1<len(headings) else len(text)].strip()
        if not body:raise ValueError('Empty speaker-script section')
        sections.append(dict(number=number,slide_id=sid,text=body))
    return sections


def extract(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError(f'Source not found: {path}')
    suffix = path.suffix.lower()
    records, tables, assets, sections = [], [], [], []
    if suffix in ('.txt','.md','.html','.htm','.log'):
        text = path.read_text(encoding='utf-8-sig')
        sections=script_sections(text)
        records = [dict(locator=f'line:{i}', text=line) for i,line in enumerate(text.splitlines(),1)]
    elif suffix in ('.csv','.tsv'):
        with path.open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.reader(stream, delimiter='\t' if suffix=='.tsv' else ','))
        tables = [dict(locator='table:1', rows=rows)]
        records = [dict(locator=f'row:{i}',text=json.dumps(row,ensure_ascii=False)) for i,row in enumerate(rows,1)]
    elif suffix=='.json':
        value=json.loads(path.read_text(encoding='utf-8-sig'))
        records=[dict(locator='$',text=json.dumps(value,ensure_ascii=False,indent=2))]
    elif suffix=='.pdf':
        import pdfplumber
        with pdfplumber.open(path) as document:
            for i,page in enumerate(document.pages,1):
                text=page.extract_text() or ''
                records.append(dict(locator=f'page:{i}',text=text,requires_visual_inspection=not bool(text.strip()),image_count=len(page.images)))
                for j,rows in enumerate(page.extract_tables(),1):
                    tables.append(dict(locator=f'page:{i}/table:{j}',rows=rows))
        if not any(r['text'].strip() for r in records):
            raise ValueError('PDF has no extractable text; inspect/OCR the supplied pages before semantic analysis')
    elif suffix=='.docx':
        from docx import Document
        doc=Document(path)
        assets=[dict(locator=f'image:{i}',kind='embedded-image',requires_visual_inspection=True) for i,_ in enumerate(doc.inline_shapes,1)]
        records=[dict(locator=f'paragraph:{i}',text=p.text) for i,p in enumerate(doc.paragraphs,1)]
        for i,table in enumerate(doc.tables,1):
            rows=[[cell.text for cell in row.cells] for row in table.rows]
            tables.append(dict(locator=f'table:{i}',rows=rows))
            records.append(dict(locator=f'table:{i}',text=json.dumps(rows,ensure_ascii=False)))
    elif suffix=='.xlsx':
        from openpyxl import load_workbook
        book=load_workbook(path,read_only=False,data_only=False)
        cached=load_workbook(path,read_only=True,data_only=True)
        try:
            for sheet in book:
                rows=[];formats=[]
                for row in sheet:
                    vals=[]
                    for cell in row:
                        value=cell.value
                        if isinstance(value,str) and value.startswith('='):
                            result=cached[sheet.title][cell.coordinate].value
                            vals.append(dict(formula=value,cached=result))
                        else:
                            vals.append(value.isoformat() if hasattr(value,'isoformat') else value)
                    if any(x is not None for x in vals):
                        rows.append(vals)
                        formats.append([dict(cell=cell.coordinate,number_format=cell.number_format) for cell in row])
                        records.append(dict(locator=f'{sheet.title}!{row[0].row}',text=json.dumps(vals,ensure_ascii=False,default=str)))
                tables.append(dict(locator=sheet.title,rows=rows,cell_formats=formats,merged_ranges=[str(r) for r in sheet.merged_cells.ranges]))
        finally:
            book.close(); cached.close()
    elif suffix=='.pptx':
        from pptx import Presentation
        doc=Presentation(path)
        def all_shapes(shapes):
            for shape in shapes:
                yield shape
                if hasattr(shape,'shapes'):yield from all_shapes(shape.shapes)
        for i,slide in enumerate(doc.slides,1):
            if slide.has_notes_slide:
                records.append(dict(locator=f'slide:{i}/notes',text=slide.notes_slide.notes_text_frame.text))
            for shape in all_shapes(slide.shapes):
                locator=f'slide:{i}/shape:{shape.shape_id}'
                if shape.shape_type==13:
                    assets.append(dict(locator=locator,name=shape.name,kind='embedded-image',sha256=__import__('hashlib').sha256(shape.image.blob).hexdigest(),bbox_emu=[shape.left,shape.top,shape.width,shape.height],requires_visual_inspection=True))
                if shape.has_text_frame:
                    records.append(dict(locator=locator,text=shape.text))
                if shape.has_table:
                    rows=[[c.text for c in row.cells] for row in shape.table.rows]
                    tables.append(dict(locator=locator,rows=rows))
                    records.append(dict(locator=locator,text=json.dumps(rows,ensure_ascii=False)))
                if shape.has_chart:
                    series=[dict(name=s.name,values=list(s.values)) for s in shape.chart.series]
                    try:categories=[c.label for c in shape.chart.plots[0].categories]
                    except (AttributeError,ValueError):categories=[]
                    records.append(dict(locator=locator,text=json.dumps(dict(categories=categories,series=series),ensure_ascii=False)))
    elif suffix in ('.png','.jpg','.jpeg','.webp','.svg'):
        records=[dict(locator='image',text='',requires_visual_inspection=True)]
    else:
        raise ValueError(f'Unsupported source type {suffix}; convert to TXT/MD/CSV/JSON/PDF/DOCX/XLSX/PPTX or an image')
    return dict(path=str(path),sha256=file_hash(path),format=suffix,records=records,tables=tables,assets=assets,script_sections=sections)


def check_evidence(evidence, sources):
    if not isinstance(evidence,list) or not evidence:
        raise ValueError('A factual item needs source evidence')
    for ref in evidence:
        source=next((s for s in sources if s['id']==ref.get('source_id')),None)
        if not source:
            raise ValueError('Unknown source in evidence')
        records=[r for r in source['records'] if r['locator']==ref.get('locator')]
        quote=ref.get('quote','').strip()
        if not quote or not any(quote in r['text'] for r in records):
            raise ValueError(f'Evidence quote not present at {ref.get("source_id")}:{ref.get("locator")}')


def current_sources(sources):
    for source in sources:
        if source.get('path') and file_hash(source['path'])!=source['sha256']:
            raise ValueError(f'Source changed; repeat analysis: {source["path"]}')
