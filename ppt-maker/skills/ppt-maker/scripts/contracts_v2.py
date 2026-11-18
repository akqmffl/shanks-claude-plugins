"""Executable source, geometry and workflow contracts. No LLM assertions count as proof."""
from pathlib import Path
import math
import re
from decimal import Decimal, ROUND_HALF_UP
from common import digest, file_hash, load
import zipfile

CORE = {'roles','quality','outline','state','assets.mapping'}


def office_evidence(receipt, deck):
    """Reject obsolete/empty edit checks and unrelated or reordered review images."""
    validator=Path(__file__).with_name('verify_office.ps1')
    if receipt.get('status')!='passed' or receipt.get('input_hash')!=file_hash(deck):raise ValueError('Office evidence failed or stale')
    if receipt.get('script_hash')!=file_hash(validator):raise ValueError('Office evidence uses an obsolete validator')
    checks=receipt.get('checks',{});inventory=receipt.get('inventory',{});tests=receipt.get('tests',[])
    if not checks.get('geometry') or not checks.get('edit_reopen') or receipt.get('geometry_issues'):raise ValueError('Office geometry/edit verification incomplete')
    if not tests or not inventory or not any(inventory.values()):raise ValueError('Office native edit test is empty')
    for kind,count in inventory.items():
        if kind not in ('text','table','chart','position') or not isinstance(count,int) or count<0:raise ValueError('Invalid Office object inventory')
        if count and (not checks.get('diagram_move' if kind=='position' else kind) or not any(t.get('type')==kind and t.get('path') for t in tests)):raise ValueError('Missing native edit proof: '+kind)
    with zipfile.ZipFile(deck) as z:count=sum(bool(re.fullmatch(r'ppt/slides/slide\d+\.xml',n)) for n in z.namelist())
    pages=receipt.get('rendered_pages',[])
    if [p.get('slide') for p in pages]!=list(range(1,count+1)):raise ValueError('Office rendered-page count or order mismatch')
    if receipt.get('rendered')!=[p.get('path') for p in pages]:raise ValueError('Office rendered paths mismatch')
    for page in pages:
        path=Path(page.get('path',''))
        if not path.is_file() or page.get('sha256')!=file_hash(path):raise ValueError('Office review image missing or changed')
    return pages
CHARTS = {'column','bar','line','area','pie','doughnut','scatter','radar','stacked','combo'}
CAPACITY = {'rollout-ladder':('cells',8), 'balanced-quadrants':('cards',4),
            'momentum-cascade':('events',4), 'closing-grid':('pillars',4),
            'cover-horizon-signal':('signals',4)}


def text(value):
    return str(value.get('text','') if isinstance(value,dict) else value if value is not None else '')


def nonempty(value, label):
    if not isinstance(value,str) or not value.strip(): raise ValueError(label+' must be nonempty text')


def at(obj, pointer):
    if not isinstance(pointer,str) or not pointer.startswith('/'): raise ValueError('Binding path must be a JSON pointer')
    for key in pointer[1:].split('/'):
        key=key.replace('~1','/').replace('~0','~')
        obj=obj[int(key)] if isinstance(obj,list) else obj[key]
    return obj


def table_grid(c):
    """Return occupied grid; spans are explicit, never filled with guessed data."""
    rows=c.get('rows',[])
    if not rows or any(not r for r in rows): raise ValueError('Table needs nonempty rows')
    used={}; origins=[]
    for ri,row in enumerate(rows):
        col=0
        for ci,v in enumerate(row):
            while (ri,col) in used: col+=1
            opt=v.get('options',{}) if isinstance(v,dict) else {}
            if not set(opt)<={'colspan','rowspan','bold','fill','color','align'}:raise ValueError('Unsupported cell option; use explicit native table contract')
            cs=opt.get('colspan',1); rs=opt.get('rowspan',1)
            if any(not isinstance(n,int) or isinstance(n,bool) or n<1 for n in [cs,rs]): raise ValueError('Invalid table span')
            if ri+rs>len(rows): raise ValueError('Table rowspan exceeds rows')
            for y in range(ri,ri+rs):
                for x in range(col,col+cs):
                    if (y,x) in used: raise ValueError('Overlapping table spans')
                    used[y,x]=(ri,ci)
            origins.append((ri,ci,col,cs,rs)); col+=cs
    columns=max(x for y,x in used)+1
    if len(used)!=len(rows)*columns: raise ValueError('Table grid has holes; use explicit colspan/rowspan')
    widths=c.get('columnWidths')
    if widths and (len(widths)!=columns or any(not isinstance(v,(int,float)) or v<=0 for v in widths)):
        raise ValueError('columnWidths must give one positive pixel width per grid column')
    if widths and c.get('bbox') and abs(sum(widths)-c['bbox'][2])>2: raise ValueError('columnWidths must sum to the table bbox width')
    return dict(columns=columns,origins=origins,used=used)


def visible_values(s):
    """Authored semantic leaves, independent of any renderer truncation."""
    yield '/title',s.get('title','')
    yield '/message',s.get('message','')
    def walk(o,p):
        if isinstance(o,dict):
            for k,v in o.items(): yield from walk(v,p+'/'+k)
        elif isinstance(o,list):
            for i,v in enumerate(o): yield from walk(v,p+'/'+str(i))
        elif o is not None: yield p,str(o)
    yield from walk(s.get('layout_data',{}),'/layout_data')
    for i,c in enumerate(s.get('components',[])):
        base=f'/components/{i}'
        if c['type'] in ('text','code'): yield base+'/text',c.get('text',''.join(r['text'] for r in c.get('runs',[])))
        elif c['type']=='table':
            for y,row in enumerate(c['rows']):
                for x,v in enumerate(row): yield f'{base}/rows/{y}/{x}'+('/text' if isinstance(v,dict) else ''),text(v)
        elif c['type']=='chart':
            for j,v in enumerate(c['categories']): yield base+'/categories/'+str(j),str(v)
            for j,ser in enumerate(c['series']):
                yield f'{base}/series/{j}/name',ser['name']
                for k,v in enumerate(ser['values']): yield f'{base}/series/{j}/values/{k}',str(v)
            for k in ['title','category_title','value_title','unit']:
                if c.get(k): yield base+'/'+k,c[k]
        elif c['type']=='diagram':
            for j,n in enumerate(c.get('nodes',[])): yield f'{base}/nodes/{j}/label',n['label']


def validate_analysis(a):
    for k in ['purpose','audience','decision','language','story_strategy']: nonempty(a[k],k)
    for k in ['success_criteria','content_structure']:
        if not isinstance(a[k],list) or not a[k]: raise ValueError(k+' must be a nonempty list')
    for fact in a['facts']:
        for field in ['category','unit','series_name']:
            if field in fact and not any(str(fact[field]) in e['quote'] for e in fact['evidence']):
                raise ValueError(f'Fact {field} absent from evidence: '+fact['id'])


def derived_value(fact,all_facts):
    d=fact['derivation'];lookup={f['id']:f for f in all_facts};ids=d.get('inputs',[])
    if not ids or fact['id'] in ids or any(i not in lookup or 'derivation' in lookup[i] or 'value' not in lookup[i] for i in ids): raise ValueError('Derived facts need explicit primary numeric fact inputs')
    values=[Decimal(str(lookup[i]['value'])) for i in ids];op=d['operation']
    if op=='sum':value=sum(values)
    elif op=='difference' and len(values)==2:value=values[1]-values[0]
    elif op=='ratio' and len(values)==2:value=values[1]/values[0]
    elif op=='percent_change' and len(values)==2:value=(values[1]-values[0])/values[0]*100
    else:raise ValueError('Unsupported derived fact operation')
    precision=d.get('precision',2)
    if not isinstance(precision,int) or not 0<=precision<=8:raise ValueError('Derived precision must be 0..8')
    return value.quantize(Decimal(10)**-precision,rounding=ROUND_HALF_UP)


def validate_plan(p,a):
    ratio=p.get('aspect_ratio','16:9')
    if ratio not in ('16:9','4:3'): raise ValueError('Supported aspect_ratio: 16:9 or 4:3')
    nonempty(p['narrative'],'narrative')
    if len(p['design_recommendations'])<2: raise ValueError('Provide at least two distinct design recommendations')
    if len({r['style_id'] for r in p['design_recommendations']})!=len(p['design_recommendations']): raise ValueError('Duplicate design recommendations')
    enabled={d['id'] for d in p['feature_decisions'] if d['use']}
    required=CORE|{'intake.'+m for m in a['input_modes']}
    if required-enabled: raise ValueError('Required features cannot be disabled: '+','.join(sorted(required-enabled)))
    facts={f['id']:f for f in a['facts']}; present=set()
    for s in p['slides']:
        for k in ['title','message','why_layout']: nonempty(s[k],s['id']+'.'+k)
        if not isinstance(s['timing_seconds'],(int,float)) or isinstance(s['timing_seconds'],bool) or not math.isfinite(s['timing_seconds']) or s['timing_seconds']<=0:
            raise ValueError('timing_seconds must be finite and positive')
        if 'notes' in enabled: nonempty(s['notes'],'notes')
        elif s['notes'].strip(): raise ValueError('Enable notes when speaker notes are authored')
        if ratio=='4:3' and not s.get('components'): raise ValueError('4:3 needs native component geometry; reflow the source composition explicitly')
        data=s.get('layout_data',{}); layout=s['layout']
        if layout in CAPACITY:
            key,maximum=CAPACITY[layout]
            if len(data.get(key,data.get('items',[])))>maximum: raise ValueError(f'{layout} capacity {maximum}; split/replan without dropping content')
        if layout in ('cover-swiss-rail','cover-horizon-signal') and len(data.get('notes',data.get('items',[])))>3: raise ValueError('This cover has three note slots; split/replan')
        bindings=s.get('bindings',[]); bound={}
        for b in bindings:
            actual=at(s,b['path']); fid=b['fact_id']; field=b.get('field','value')
            if fid not in facts or fid not in s['evidence_ids']: raise ValueError('Binding needs a fact mapped to this slide')
            f=facts[fid]
            if field=='quote':
                expected=b.get('quote','')
                if not expected or not any(expected in e['quote'] for e in f['evidence']): raise ValueError('Binding quote not in source evidence')
            else:
                if field not in ('value','statement','category','unit','series_name') or field not in f: raise ValueError('Unknown/missing fact field')
                expected=f[field]
            expected=str(expected)
            if b.get('format')=='comma':
                if field!='value' or not isinstance(f[field],(int,float)): raise ValueError('Comma format requires numeric fact')
                expected=format(f[field],',')
            actual=str(actual)
            if b.get('mode','exact')=='contains':
                if expected not in actual: raise ValueError('Bound fact missing from authored text: '+b['path'])
                # Numeric token boundaries prevent 120 from matching 1200.
                if field=='value' and not re.search(r'(?<![\d.])'+re.escape(expected)+r'(?![\d.])',actual): raise ValueError('Bound number is only a substring')
            elif actual!=expected: raise ValueError('Source binding mismatch: '+b['path'])
            bound.setdefault(b['path'],[]).append(expected)
            if field in ('value','statement'): present.add(fid)
        for ci,c in enumerate(s.get('components',[])):
            if c['type']=='chart':
                if c['chart_type'] not in CHARTS: raise ValueError('Unsupported chart type: '+c['chart_type'])
                if c['chart_type'] in ('pie','doughnut') and (len(c['series'])!=1 or any(v<0 for v in c['series'][0]['values']) or sum(c['series'][0]['values'])<=0): raise ValueError('Pie/doughnut needs one nonnegative, nonzero series')
                for j,v in enumerate(c['categories']):
                    if f'/components/{ci}/categories/{j}' not in bound: raise ValueError('Every chart category needs an exact source binding')
                for j,ser in enumerate(c['series']):
                    if f'/components/{ci}/series/{j}/name' not in bound: raise ValueError('Every series name needs an exact source binding')
                    present.update(ser['fact_ids'])
                for field in ('unit','category_title','value_title'):
                    if c.get(field) and f'/components/{ci}/{field}' not in bound: raise ValueError('Chart unit/axis label needs source binding')
            if c['type']=='table': table_grid(c)
            if c['type'] in ('table','diagram') and 'geometry' not in enabled: raise ValueError('Enable geometry for tables/diagrams')
            if c['type']=='image' and 'image.assets' not in enabled: raise ValueError('Enable image.assets for images')
            if c.get('runs') and ''.join(r['text'] for r in c['runs'])!=c.get('text'): raise ValueError('Rich runs must reconstruct exact text')
            if c.get('bbox'):
                x,y,w,h=c['bbox']; cw=1200 if ratio=='4:3' else 1600
                if x<0 or y<0 or x+w>cw or y+h>900: raise ValueError('Native component outside canvas')
        # Data-like numbers cannot bypass provenance via text/table fields.
        for pointer,value in visible_values(s):
            if '/series/' in pointer and '/values/' in pointer: continue
            if re.search(r'\d',str(value)) and pointer not in bound:
                raise ValueError('Numeric content needs an explicit source binding: '+s['id']+pointer)
            if re.search(r'\d',str(value)) and pointer in bound:
                remaining=str(value)
                for expected in sorted(bound[pointer],key=len,reverse=True):remaining=remaining.replace(expected,'')
                if re.search(r'\d',remaining):raise ValueError('Unbound numeric claim mixed into bound text: '+s['id']+pointer)
        if s.get('blueprint_id'):
            from catalog import catalog
            bp=next((b for b in catalog()['blueprints'] if b['id']==s['blueprint_id']),None)
            if not bp: raise ValueError('Unknown blueprint')
            if not s.get('blueprint_mapping'): raise ValueError('Map every chosen blueprint section to native component IDs')
            ids={c['id'] for c in s.get('components',[])}
            if len(s['blueprint_mapping'])!=len(bp['sections']): raise ValueError('Blueprint section coverage incomplete')
            for i,m in enumerate(s['blueprint_mapping']):
                if m.get('section')!=i or not m.get('component_ids') or not set(m['component_ids'])<=ids or not m.get('reason'): raise ValueError('Invalid blueprint mapping')
        if s.get('style_rule_applications') is not None:
            for rule in s['style_rule_applications']:
                if not rule.get('rule') or not rule.get('implementation'): raise ValueError('Style rules need concrete implementations')
    omitted={x['id'] for x in p['excluded_facts'] if x.get('reason')}
    missing={f['id'] for f in a['facts'] if f['protected']}-present-omitted
    if missing: raise ValueError('Protected facts have no visible source-bound output: '+','.join(sorted(missing)))


def dependencies(p,choice=None):
    paths={c['path'] for s in p['slides'] for c in s.get('components',[]) if c['type']=='image'}
    if choice and choice.get('style_id','').startswith('custom:'):
        from common import STYLES
        paths.add(str(STYLES/(choice['style_id'][7:]+'.json')))
    from common import ROOT,UPSTREAM
    code=[f for f in (ROOT/'scripts').iterdir() if f.suffix in ('.py','.mjs')]
    refs=[f for f in UPSTREAM.rglob('*') if f.is_file() and '.git' not in f.parts and 'node_modules' not in f.parts and f.suffix in ('.md','.mjs','.html','.json','.css')]
    signature=digest({str(f):file_hash(f) for f in sorted(code+refs)})
    return {**{str(Path(f).resolve()):file_hash(f) for f in sorted(paths)},'renderer_and_reference_signature':signature}


def rubric(report):
    scores=report.get('rubric',{})
    maxima={'narrative':20,'scenario':15,'brand':15,'hierarchy':15,'readability':15,'data':10,'pacing':5,'delivery':5}
    if set(scores)!=set(maxima): raise ValueError('Review needs all eight original quality rubric categories')
    total=0
    for key,maximum in maxima.items():
        row=scores[key]; score=row.get('score')
        if not isinstance(score,(int,float)) or not math.isfinite(score) or not maximum*.6<=score<=maximum or not row.get('evidence'): raise ValueError('Each rubric category needs evidence and >=60%')
        total+=score
    if total<85 or not isinstance(report.get('hard_failures'),list) or report['hard_failures']: raise ValueError('Quality rubric needs >=85/100 and an explicit empty hard_failures list')
