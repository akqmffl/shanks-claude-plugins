"""Targeted OOXML edits preserve every untouched ZIP entry byte-for-byte.

Accepts stable named objects, writes a new deck, and never asserts that an edit
has passed source or visual review. Re-ingest the changed deck before delivery.
"""
from pathlib import Path
from io import BytesIO
import posixpath
import re
import math
import zipfile
from lxml import etree as E
from openpyxl import load_workbook
from common import file_hash,save
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def replace_text(container,value):
    nodes=container.xpath('.//a:t',namespaces=NS)
    if not nodes: raise ValueError('Target has no editable text runs')
    nodes[0].text=str(value)
    for n in nodes[1:]: n.text=''


def patch(w,data):
    source=Path(data['input_pptx']).resolve();dest=w/'patched.pptx'
    if file_hash(source)!=data['expected_input_hash']: raise ValueError('Edited PPTX source hash changed')
    if dest.exists() or dest==source: raise ValueError('Use a fresh patch workspace; never overwrite an existing deck')
    if not data.get('reason') or not data.get('edits'): raise ValueError('Targeted edits need a reason and explicit operations')
    with zipfile.ZipFile(source) as z:files={n:z.read(n) for n in z.namelist()}
    original=dict(files);touched=set()
    for edit in data['edits']:
        page=int(edit['slide']);name=f'ppt/slides/slide{page}.xml';tree=E.fromstring(files[name])
        objects=[pr.getparent().getparent() for pr in tree.xpath('//p:cNvPr',namespaces=NS) if pr.get('name')==edit['component_id']]
        if len(objects)!=1: raise ValueError('Stable object name is missing or ambiguous')
        obj=objects[0];kind=edit['kind']
        if kind=='text': replace_text(obj,edit['text'])
        elif kind=='table-cell':
            if int(edit['row'])<0 or int(edit['column'])<0:raise ValueError('Cell indices must be nonnegative')
            rows=obj.xpath('.//a:tbl/a:tr',namespaces=NS);cell=rows[int(edit['row'])].findall('a:tc',NS)[int(edit['column'])]
            if cell.get('hMerge')=='1' or cell.get('vMerge')=='1':raise ValueError('Edit the merged cell origin')
            replace_text(cell,edit['text'])
        elif kind=='geometry':
            xf=obj.find('p:spPr/a:xfrm',NS) if obj.tag.endswith('sp') else obj.find('p:xfrm',NS)
            if xf is None: raise ValueError('This object has no direct editable geometry')
            for tag,fields in [('off',['x','y']),('ext',['cx','cy'])]:
                n=xf.find('a:'+tag,NS)
                for field in fields:
                    if field in edit:
                        value=float(edit[field])
                        if not math.isfinite(value) or (field in ('cx','cy') and value<=0):raise ValueError('Invalid patched geometry')
                        n.set(field,str(round(value*914400)))
        elif kind=='chart-values':
            rid=obj.xpath('.//c:chart/@r:id',namespaces=NS)[0];rels=E.fromstring(files[f'ppt/slides/_rels/slide{page}.xml.rels']);target=next(r.get('Target') for r in rels if r.get('Id')==rid)
            chartpath=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('ppt/slides',target));chart=E.fromstring(files[chartpath]);ser=chart.xpath('//c:ser',namespaces=NS)[int(edit['series'])]
            values=edit['values'];points=ser.xpath('./c:val/c:numRef/c:numCache/c:pt/c:v|./c:yVal/c:numRef/c:numCache/c:pt/c:v',namespaces=NS)
            if len(points)!=len(values):raise ValueError('Chart point count must stay unchanged in a targeted patch')
            for node,value in zip(points,values):
                if not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value):raise ValueError('Chart edit values must be finite numeric values')
                node.text=str(value)
            formula=ser.xpath('./c:val/c:numRef/c:f/text()|./c:yVal/c:numRef/c:f/text()',namespaces=NS)[0]
            match=re.fullmatch(r"'?([^']+?)'?!(\$?[A-Z]+)\$?(\d+):(\$?[A-Z]+)\$?(\d+)",formula)
            if not match or match[2]!=match[4]:raise ValueError('Unsupported workbook data range; replan chart')
            ext=chart.xpath('//c:externalData/@r:id',namespaces=NS)[0];crels=E.fromstring(files[posixpath.dirname(chartpath)+'/_rels/'+posixpath.basename(chartpath)+'.rels']);target=next(r.get('Target') for r in crels if r.get('Id')==ext);bookpath=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(chartpath),target))
            book=load_workbook(BytesIO(files[bookpath]));sheet=book[match[1]]
            for row,value in enumerate(values,int(match[3])):sheet[f'{match[2].replace("$","")}{row}']=value
            stream=BytesIO();book.save(stream);book.close();files[bookpath]=stream.getvalue();touched.add(bookpath)
            files[chartpath]=E.tostring(chart,xml_declaration=True,encoding='UTF-8',standalone=True);touched.add(chartpath)
        else: raise ValueError('Unsupported patch kind')
        if kind!='chart-values':files[name]=E.tostring(tree,xml_declaration=True,encoding='UTF-8',standalone=True);touched.add(name)
    temp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in files.items():z.writestr(name,content)
    temp.replace(dest)
    unchanged=all(files[n]==original[n] for n in original if n not in touched)
    if not unchanged:raise AssertionError('Unrelated package entry changed')
    receipt=dict(status='patched-needs-source-and-office-review',input=str(source),input_hash=file_hash(source),output=str(dest),output_hash=file_hash(dest),modified_entries=sorted(touched),unchanged_entries=len(files)-len(touched),reason=data['reason'],edits=data['edits'])
    save(w/'patch-receipt.json',receipt);return receipt
