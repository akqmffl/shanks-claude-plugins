from pathlib import Path
import re
import zipfile
import posixpath
from io import BytesIO
from openpyxl import load_workbook
from lxml import etree as E
from common import file_hash

NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def verify(path,scenes,plan=None,analysis=None):
    issues=[];pages=[]
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist());slidefiles=sorted((n for n in names if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)),key=lambda x:int(re.search(r'(\d+)\.xml',x).group(1)))
        if plan:
            from contracts_v2 import visible_values,validate_plan
            if analysis: validate_plan(plan,analysis)
            size=E.fromstring(z.read('ppt/presentation.xml')).find('p:sldSz',NS)
            ratio=int(size.get('cx'))/int(size.get('cy'))
            if abs(ratio-({'16:9':16/9,'4:3':4/3}[plan.get('aspect_ratio','16:9')]))>.001:issues.append('Canvas aspect ratio differs from plan')
        if len(slidefiles)!=len(scenes):issues.append('slide-count mismatch')
        for i,(name,scene) in enumerate(zip(slidefiles,scenes),1):
            tree=E.fromstring(z.read(name));objects={};all_text=tree.xpath('//a:t/text()',namespaces=NS)
            for pr in tree.xpath('//p:cNvPr',namespaces=NS):
                obj=pr.getparent().getparent();objects[pr.get('name')]=obj
            numeric=tree.xpath('//p:cNvPr/@id',namespaces=NS)
            if tree.xpath('//a:ext[number(@cx)<0 or number(@cy)<0]',namespaces=NS):issues.append(f'{i}:negative shape extent')
            for anchor in tree.xpath('//a:tcPr/@anchor|//a:bodyPr/@anchor',namespaces=NS):
                if anchor not in ('t','ctr','b','just','dist'):issues.append(f'{i}:invalid text anchor {anchor}')
            if len(numeric)!=len(set(numeric)):issues.append(f'{i}:duplicate OOXML IDs')
            for obj in scene['objects']:
                if obj['type']=='diagram':
                    for node in obj.get('nodes',[]):
                        if obj['id']+'.'+node['id'] not in objects:issues.append(f'{i}:diagram node missing')
                    continue
                actual=objects.get(obj['id'])
                if actual is None:issues.append(f'{i}:missing {obj["id"]}');continue
                if obj['type'] in ('text','code'):
                    text=''.join(actual.xpath('.//a:t/text()',namespaces=NS));expected=str(obj.get('text',''))
                    clean=lambda s:re.sub(r'\s+','',s)
                    if clean(text)!=clean(expected):issues.append(f'{i}:text mismatch {obj["id"]}')
                if obj['type']=='table':
                    cells=actual.xpath('.//a:tbl/a:tr/a:tc[not(@hMerge="1") and not(@vMerge="1")]',namespaces=NS)
                    if len(cells)!=sum(len(r) for r in obj['rows']):issues.append(f'{i}:table cell mismatch')
                    expected=[str(v.get('text','') if isinstance(v,dict) else v if v is not None else '') for row in obj['rows'] for v in row]
                    actual_cells=[''.join(cell.xpath('.//a:t/text()',namespaces=NS)) for cell in cells]
                    if expected!=actual_cells:issues.append(f'{i}:table values changed')
                if obj['type']=='chart':
                    chart_refs=actual.xpath('.//c:chart/@r:id',namespaces=NS)
                    if not chart_refs:issues.append(f'{i}:chart was flattened');continue
                    rels=E.fromstring(z.read(f'ppt/slides/_rels/slide{i}.xml.rels'))
                    relationship=next((r for r in rels if r.get('Id')==chart_refs[0]),None)
                    if relationship is None:issues.append(f'{i}:missing chart relationship');continue
                    target=relationship.get('Target');chart_path=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt/slides',target))
                    chart=E.fromstring(z.read(chart_path));series=chart.xpath('//c:ser',namespaces=NS)
                    all_text+=chart.xpath('//c:v/text()|//a:t/text()',namespaces=NS)
                    if len(series)!=len(obj['series']):issues.append(f'{i}:chart series count changed')
                    for actual_series,expected_series in zip(series,obj['series']):
                        series_name=actual_series.xpath('./c:tx//c:v/text()',namespaces=NS)
                        if series_name!=[expected_series['name']]:issues.append(f'{i}:chart series name changed or missing')
                        values=actual_series.xpath('./c:val/c:numRef/c:numCache/c:pt/c:v/text()|./c:yVal/c:numRef/c:numCache/c:pt/c:v/text()',namespaces=NS)
                        if [float(v) for v in values]!=expected_series['values']:issues.append(f'{i}:chart numeric data changed')
                        labels=actual_series.xpath('./c:cat//c:lvl/c:pt/c:v/text()|./c:cat/c:strRef/c:strCache/c:pt/c:v/text()',namespaces=NS)
                        if obj['chart_type']!='scatter' and labels!=[str(v) for v in obj['categories']]:issues.append(f'{i}:chart categories changed or missing')
                        xs=actual_series.xpath('./c:xVal/c:numRef/c:numCache/c:pt/c:v/text()',namespaces=NS)
                        if obj['chart_type']=='scatter' and [float(v) for v in xs]!=obj['categories']:issues.append(f'{i}:scatter categories changed or missing')
                    chart_rels=E.fromstring(z.read(posixpath.dirname(chart_path)+'/_rels/'+posixpath.basename(chart_path)+'.rels'))
                    workbook_ref=chart.xpath('//c:externalData/@r:id',namespaces=NS)
                    bookrel=next((r for r in chart_rels if r.get('Id') in workbook_ref),None)
                    if bookrel is None:issues.append(f'{i}:missing chart workbook');continue
                    dest=bookrel.get('Target');bookpath=dest.lstrip('/') if dest.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(chart_path),dest))
                    book=load_workbook(BytesIO(z.read(bookpath)),data_only=True,read_only=True)
                    try:
                        sheet=book.active
                        categories=[sheet.cell(row,1).value for row in range(2,len(obj['categories'])+2)]
                        if [str(v) for v in categories]!=[str(v) for v in obj['categories']]:issues.append(f'{i}:embedded workbook categories changed')
                        for col,expected_series in enumerate(obj['series'],2):
                            if sheet.cell(1,col).value!=expected_series['name']:issues.append(f'{i}:embedded workbook series name changed')
                            cells=[sheet.cell(row,col).value for row in range(2,len(obj['categories'])+2)]
                            if cells!=expected_series['values']:issues.append(f'{i}:embedded workbook differs from planned chart values')
                    finally:book.close()
            if plan:
                content=re.sub(r'\s+','',''.join(all_text))
                for pointer,value in visible_values(plan['slides'][i-1]):
                    if str(value).strip() and re.sub(r'\s+','',str(value)) not in content:issues.append(f'{i}:authored content absent from PPTX {pointer}')
            texts=tree.xpath('//p:sp[p:txBody]',namespaces=NS);tables=tree.xpath('//a:tbl',namespaces=NS);charts=tree.xpath('//c:chart',namespaces=NS)
            pages.append(dict(slide_id=scene['id'],text_objects=len(texts),tables=len(tables),charts=len(charts),images=len(tree.xpath('//p:pic',namespaces=NS)),connections=len(tree.xpath('//p:cxnSp',namespaces=NS))))
            if not texts and not tables and not charts:issues.append(f'{i}:no native semantic objects')
            for connection in tree.xpath('//p:cxnSp/p:nvCxnSpPr/p:cNvCxnSpPr/*',namespaces=NS):
                if connection.get('id') not in numeric:issues.append(f'{i}:broken connection')
            if scene.get('notes'):
                note_path=f'ppt/notesSlides/notesSlide{i}.xml'
                if note_path not in names or re.sub(r'\s+','',scene['notes']) not in re.sub(r'\s+','',''.join(E.fromstring(z.read(note_path)).xpath('//a:t/text()',namespaces=NS))):issues.append(f'{i}:speaker notes changed or missing')
        chartfiles=[n for n in names if re.fullmatch(r'ppt/charts/chart\d+\.xml',n)]
        for name in chartfiles:
            chart=E.fromstring(z.read(name))
            if not chart.xpath('//c:externalData',namespaces=NS):issues.append(name+':no editable workbook relationship')
        if chartfiles and not any(n.startswith('ppt/embeddings/') and n.endswith('.xlsx') for n in names):issues.append('No embedded chart workbook')
        for name in names:
            if name.endswith('.xml') or name.endswith('.rels'):
                try:E.fromstring(z.read(name))
                except E.XMLSyntaxError:issues.append('Invalid XML: '+name)
    return dict(passed=not issues,pptx_hash=file_hash(path),pages=pages,issues=issues,scope='native package structure and exact semantic content; visual/Office review is separate')
