"""Real Office/PDF exports and self-contained, escaped review HTML."""
import csv
from datetime import datetime
import hashlib
import html
import json
import os
from pathlib import Path
import re
import uuid
import zipfile


def blocks(markdown):
    lines=markdown.splitlines(); i=0
    while i<len(lines):
        line=lines[i].strip()
        if not line: i+=1; continue
        if line.startswith('|') and i+1<len(lines) and re.match(r'^\s*\|?[\s:|-]+\|\s*$',lines[i+1]):
            rows=[[v.strip().replace('\\|','|') for v in re.split(r'(?<!\\)\|',line.strip('|'))]]; i+=2
            while i<len(lines) and lines[i].strip().startswith('|'):
                rows.append([v.strip().replace('\\|','|') for v in re.split(r'(?<!\\)\|',lines[i].strip().strip('|'))]); i+=1
            yield ('table',rows); continue
        heading=re.match(r'^(#{1,6})\s+(.+)',line)
        if heading: yield ('heading',(len(heading[1]),heading[2]))
        elif re.match(r'^[-*]\s+|^\d+\.\s+',line): yield ('list',re.sub(r'^[-*]\s+|^\d+\.\s+','',line))
        else: yield ('paragraph',line)
        i+=1


def inline(text):
    value=html.escape(text)
    value=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',value)
    value=re.sub(r'\[([^\]]+)\]\((https?://[^\s)]+)\)',r'<a href="\2" rel="noreferrer">\1</a>',value)
    value=re.sub(r'(\[(?:CUSTOMIZE|확인 필요)[^\]]*\])',r'<mark>\1</mark>',value,flags=re.I)
    return value


def body_html(markdown):
    output=[]
    for kind,value in blocks(markdown):
        if kind=='heading':
            level,title=value; output.append(f'<h{level}>{inline(title)}</h{level}>')
        elif kind=='table':
            rows=[]
            for i,row in enumerate(value):
                tag='th' if i==0 else 'td'; rows.append('<tr>'+''.join(f'<{tag}>{inline(cell)}</{tag}>' for cell in row)+'</tr>')
            output.append('<div class="table-wrap"><table>'+''.join(rows)+'</table></div>')
        elif kind=='list': output.append('<p class="bullet">• '+inline(value)+'</p>')
        else: output.append('<p>'+inline(value)+'</p>')
    return '\n'.join(output)


def html_document(title, markdown, stats=None):
    badge='Not assessed'
    if stats and stats['weighted_coverage_score'] is not None: badge=f'{stats["weighted_coverage_score"]:g} / 100 coverage'
    stats=stats or {}; counts=stats.get('coverage',{})
    cards=''.join(f'<div class="metric"><strong>{counts.get(key,0)}</strong><span>{label}</span></div>' for key,label in [('addressed','Addressed'),('partially_addressed','Partial'),('not_addressed','Missing')])
    if stats: cards+=f'<div class="metric"><strong>{stats.get("unassessed",0)}</strong><span>Not assessed</span></div>'
    return '<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+f'<title>{html.escape(title)}</title>'+'''<style>
    :root{color-scheme:light dark;--paper:#fff;--ink:#203146;--muted:#637187;--line:#dbe2eb;--bg:#eef2f6;--accent:#176c69}
    *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 "Malgun Gothic","Segoe UI",sans-serif}
    header{background:#183245;color:white;padding:42px max(6vw,24px)}header p{color:#b7d5da;margin:4px 0}h1{font-size:30px;margin:8px 0}header .eyebrow{letter-spacing:2px;font-size:12px}
    .score{display:inline-block;border:1px solid #72b5b2;padding:6px 16px;border-radius:4px;margin-top:16px}
    main{max-width:1120px;margin:28px auto;padding:0 24px}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:24px}
    .metric,article{background:var(--paper);border:1px solid var(--line);border-radius:8px}.metric{padding:18px}.metric strong{display:block;font-size:26px;color:var(--accent)}.metric span{font-size:13px;color:var(--muted)}
    article{padding:28px 38px}h2{margin-top:34px;border-bottom:2px solid var(--accent);padding-bottom:8px;font-size:22px}h3{font-size:18px;margin-top:26px}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;margin:18px 0}td,th{border:1px solid var(--line);padding:10px;text-align:left;vertical-align:top}th{background:#e9f2f3;color:#183245}a{color:#087a94;overflow-wrap:anywhere}mark{background:#fff0b5;color:#654b00;padding:1px 4px}p{overflow-wrap:anywhere}.bullet{padding-left:18px}footer{color:var(--muted);font-size:12px;margin:22px 0 40px}
    @media(prefers-color-scheme:dark){:root{--paper:#1d2835;--ink:#e1e7ee;--muted:#acb7c7;--line:#3a495b;--bg:#141d29;--accent:#78c7be}th{background:#29434a;color:#eef7f7}a{color:#79c9e4}}
    @media(max-width:700px){.metrics{grid-template-columns:repeat(2,1fr)}article{padding:18px}h1{font-size:24px}main{padding:0 12px}}
    @media print{body{background:white;color:#111}header{padding:20px}main{max-width:none;margin:0;padding:0}article{border:0;padding:12px}.metrics{break-inside:avoid}h2,h3{break-after:avoid}tr{break-inside:avoid}a{color:#111}}
    </style>'''+f'<header><p class="eyebrow">RFP RESPONSE CHECKER PLUS</p><h1>{html.escape(title)}</h1><p>Evidence-linked proposal · Review draft</p><span class="score">{badge}</span></header><main><section class="metrics">{cards}</section><article>{body_html(markdown)}</article><footer>Coverage measures response completeness, not independently verified capability or probability of winning. Missing evidence remains visible.</footer></main></html>'


def write_docx(path,title,markdown):
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    doc=Document(); section=doc.sections[0]
    section.top_margin=section.bottom_margin=Inches(.7)
    normal=doc.styles['Normal']; normal.font.name='Malgun Gothic'; normal.font.size=Pt(10)
    normal.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'맑은 고딕')
    doc.add_heading(title,0); doc.add_paragraph('검토용 초안 · Evidence-linked review draft')
    for kind,value in blocks(markdown):
        if kind=='heading': doc.add_heading(value[1],min(value[0],4))
        elif kind=='table':
            width=max(len(row) for row in value); table=doc.add_table(rows=0,cols=width); table.style='Table Grid'
            for i,row in enumerate(value):
                cells=table.add_row().cells
                for j,text in enumerate(row): cells[j].text=re.sub(r'\*\*(.+?)\*\*',r'\1',text)
                if i==0:
                    props=table.rows[0]._tr.get_or_add_trPr(); repeat=OxmlElement('w:tblHeader'); props.append(repeat)
        else: doc.add_paragraph(re.sub(r'\*\*(.+?)\*\*',r'\1',value),style='List Bullet' if kind=='list' else None)
    doc.save(path)


def korean_font():
    """Malgun Gothic on Windows, otherwise the Noto Sans KR that run.py setup puts in the runtime folder."""
    home=Path(os.environ.get('RFP_CHECKER_HOME') or Path.home()/'.claude'/'skill-runtimes'/'rfp-response-checker-plus')
    for path in (Path('C:/Windows/Fonts/malgun.ttf'),home/'fonts'/'NotoSansKR-Regular.ttf'):
        if path.is_file(): return path
    raise ValueError('PDF export needs a Korean font; run "run.py setup" again to install Noto Sans KR')


def write_pdf(path,title,markdown):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
    font='RFP-Korean'; pdfmetrics.registerFont(TTFont(font,str(korean_font())))
    style=ParagraphStyle('body',fontName=font,fontSize=9,leading=15,wordWrap='CJK',alignment=TA_LEFT,spaceAfter=7)
    heading=ParagraphStyle('heading',parent=style,fontSize=15,leading=22,spaceBefore=16,keepWithNext=True,textColor=colors.HexColor('#176c69'))
    cell=ParagraphStyle('cell',parent=style,fontSize=7.2,leading=11)
    flow=[Paragraph(html.escape(title),heading),Paragraph('검토용 초안 / Review draft',style),Spacer(1,10)]
    for kind,value in blocks(markdown):
        if kind=='table':
            count=max(len(row) for row in value)
            rows=[[Paragraph(html.escape(re.sub(r'\*\*(.+?)\*\*',r'\1',v)),cell) for v in row]+['']*(count-len(row)) for row in value]
            table=LongTable(rows,colWidths=[495/count]*count,repeatRows=1,hAlign='LEFT',splitByRow=1,splitInRow=1)
            table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e9f2f3')),('GRID',(0,0),(-1,-1),.3,colors.HexColor('#bbc9d3')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5)]))
            flow.extend([table,Spacer(1,10)])
        else:
            text=value[1] if kind=='heading' else value
            text=re.sub(r'\*\*(.+?)\*\*',r'\1',text)
            flow.append(Paragraph(html.escape(('• ' if kind=='list' else '')+text),heading if kind=='heading' else style))
    def footer(canvas,doc):
        canvas.setFont(font,8); canvas.drawRightString(548,25,str(doc.page))
    SimpleDocTemplate(str(path),pagesize=(595,842),leftMargin=50,rightMargin=50,topMargin=40,bottomMargin=40).build(flow,onFirstPage=footer,onLaterPages=footer)


def safe_cell(value):
    text=str(value)
    return "'"+text if text.lstrip().startswith(('=','+','-','@')) else text


def comparison_charts(state):
    from workbench import active_requirements
    requirements=active_requirements(state); entities=sorted({a['entity'] for a in state['assessments']})
    categories=sorted({r['category'] for r in requirements})
    charts=['<section aria-label="Comparison charts"><h2>Category comparison</h2><p>Met / partial / not met / unknown. Unknown evidence remains unscored.</p>']
    colors={'met':'#238b79','partial':'#dba64e','not_met':'#cb6372','unknown':'#adb8c7'}
    for category in categories:
        ids={r['id'] for r in requirements if r['category']==category}
        charts.append('<h3>'+html.escape(category)+'</h3>')
        for entity in entities:
            decisions={a['requirement_id']:a['status'] for a in state['assessments'] if a['entity']==entity}
            counts={status:sum(decisions.get(rid,'unknown')==status for rid in ids) for status in colors}
            label=entity+': '+', '.join(f'{status} {count}' for status,count in counts.items())
            charts.append('<p>'+html.escape(label)+'</p><div role="img" aria-label="'+html.escape(label,quote=True)+'" style="display:flex;height:18px;border-radius:4px;overflow:hidden;background:#eee">')
            for status,count in counts.items():
                if count: charts.append(f'<span style="width:{100*count/max(len(ids),1):.4f}%;background:{colors[status]}"></span>')
            charts.append('</div>')
    charts.append('</section>')
    return ''.join(charts)


def export_package(workspace,state,data):
    from workbench import active_requirements,response_text,statistics,digest,review
    formats=data.get('formats',['md','html','docx','pdf','csv','xlsx','json'])
    if not formats or set(formats)-{'md','html','docx','pdf','csv','xlsx','json'}: raise ValueError('Unsupported export format')
    if not state['sections']: raise ValueError('Cannot export an empty proposal')
    target=Path(workspace)/'output'/('rfp-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]); target.mkdir(parents=True,exist_ok=False)
    text=response_text(state); stats=statistics(state); checked=review(state)
    coverage={c['requirement_id']:c for c in state['coverage']}
    rows=[['ID','Requirement','Category','Priority','Coverage','Response evidence','Gap','RFP source']]
    for r in active_requirements(state):
        c=coverage.get(r['id'],{})
        rows.append([r['id'],r['text'],r['category'],r['priority'],c.get('status','unassessed'),c.get('response_evidence',''),c.get('gap',''),r['evidence']['document_id']+' / '+str(r['evidence'].get('location') or '')+' / '+r['evidence']['quote']])
    def table_md(table): return '\n'.join('| '+' | '.join(str(c).replace('|','\\|').replace('\n',' ') for c in row)+' |' for row in [table[0],['---']*len(table[0])]+table[1:])
    matrix='# Compliance Matrix\n\n'+table_md(rows)
    entities=sorted({a['entity'] for a in state['assessments']})
    comp_rows=[['Requirement']+entities]
    for r in active_requirements(state):
        comp_rows.append([r['id']+' '+r['text']]+[next((a['status']+' — '+a['explanation'] for a in state['assessments'] if a['entity']==entity and a['requirement_id']==r['id']),'unknown — no evidence') for entity in entities])
    comp='# Competitive Analysis\n\n'+(table_md(comp_rows) if entities else 'No competitor assessments supplied. No competitive score is inferred.')
    for a in state['assessments']:
        comp+='\n\n## '+a['entity']+' / '+a['requirement_id']+'\n'+a['explanation']
        for e in a['evidence']: comp+='\n- '+e['document_id']+': '+e['quote']
    scores=[]
    for entity in entities:
        assessments=[a for a in state['assessments'] if a['entity']==entity]
        denom=len(active_requirements(state)); known=sum(a['status']!='unknown' for a in assessments)
        scores.append({'entity':entity,'evaluated':known,'total':denom,'score':round(100*sum({'met':1,'partial':.5}.get(a['status'],0) for a in assessments)/denom,2) if denom and known==denom else None})
    try:
        for label,content in [('proposal',text),('compliance-matrix',matrix),('competitive-analysis',comp)]:
            if 'md' in formats: (target/f'{label}.md').write_text(content,encoding='utf-8')
            if 'html' in formats: (target/f'{label}.html').write_text(html_document(state['title']+' / '+label,content,stats),encoding='utf-8')
            if 'docx' in formats: write_docx(target/f'{label}.docx',state['title']+' / '+label,content)
        if 'html' in formats:
            dashboard=html_document(state['title']+' / Review dashboard',matrix+'\n\n'+comp,stats)
            dashboard=dashboard.replace('<article>','<article>'+comparison_charts(state),1)
            (target/'dashboard.html').write_text(dashboard,encoding='utf-8')
        if 'pdf' in formats: write_pdf(target/'proposal.pdf',state['title'],text)
        if 'csv' in formats:
            with (target/'compliance-matrix.csv').open('w',encoding='utf-8-sig',newline='') as f: csv.writer(f).writerows([[safe_cell(c) for c in row] for row in rows])
        if 'xlsx' in formats:
            from openpyxl import Workbook
            from openpyxl.styles import Font,PatternFill,Alignment
            book=Workbook(); sheet=book.active; sheet.title='Compliance'
            for row in rows: sheet.append([safe_cell(c) for c in row])
            sheet.freeze_panes='A2'; sheet.auto_filter.ref=sheet.dimensions
            for cell in sheet[1]: cell.font=Font(bold=True,color='FFFFFF'); cell.fill=PatternFill('solid',fgColor='183245')
            for col,width in zip('ABCDEFGH',[18,70,18,14,23,70,45,75]): sheet.column_dimensions[col].width=width
            for row in sheet:
                for cell in row: cell.alignment=Alignment(vertical='top',wrap_text=True)
            book.save(target/'compliance-matrix.xlsx')
        (target/'analysis.json').write_text(json.dumps({'revision':state['revision'],'statistics':stats,'review':checked,'competitive_scores':scores,'assessments':state['assessments']},ensure_ascii=False,indent=2),encoding='utf-8')
        (target/'snapshot.json').write_text(json.dumps({'state':state,'sha256':digest(state)},ensure_ascii=False,indent=2),encoding='utf-8')
        manifest={'input_revision':state['revision'],'input_sha256':digest(state),'review_passed':checked['passed'],'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(target.iterdir())]}
        (target/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        with zipfile.ZipFile(target/'submission-draft.zip','x',zipfile.ZIP_DEFLATED) as archive:
            for p in sorted(target.iterdir()):
                if p.name!='submission-draft.zip': archive.write(p,p.name)
        return {'directory':str(target),'files':[str(p) for p in sorted(target.iterdir())],'review':checked,'warning':'Draft only; unresolved findings are retained in analysis.json'}
    except Exception as exc:
        (target/'EXPORT_FAILED.txt').write_text(str(exc),encoding='utf-8'); raise
