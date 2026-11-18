from pathlib import Path
import json
import re
import subprocess
import sys
import uuid
import math
from common import ROOT, RUNTIME, UPSTREAM, STYLES, load, save, digest, file_hash, now, workspace, locked, required, write_text
from catalog import catalog, style_by_id, FEATURES, LAYOUTS, MAKE_LAYOUTS, ROLES, TEMPLATES
from intake import extract, check_evidence, current_sources
import contracts_v2 as contract

READ_ACTIONS=['capabilities','catalog','status','read','doctor']
WRITE_ACTIONS=['prepare','save_analysis','save_plan','recommend_layouts','gallery','select_design','sample','sample_review','build','verify','review','revise','save_style','patch_existing']


def state_at(w):
    path=w/'state.json'
    if not path.is_file():
        raise ValueError('Run prepare first')
    return load(path)


def bump(w,s,status,action,extra=None):
    s['revision']+=1
    s['status']=status
    s.setdefault('history',[]).append(dict(at=now(),action=action,status=status,revision=s['revision']))
    if extra: s.update(extra)
    save(w/'state.json',s)
    return s


def check_rev(s,data):
    if data.get('expected_revision')!=s['revision']:
        raise ValueError(f'Stale revision; expected_revision must be {s["revision"]}')


def need(s,key):
    if not s.get(key):
        raise ValueError(f'Missing prerequisite: {key}')


def analysis_validate(a,sources):
    required(a,['purpose','audience','decision','language','input_modes','success_criteria','constraints','content_structure','data_assessment','story_strategy','requirements','facts','contradictions','gaps'], 'analysis')
    if not a['requirements'] or not a['success_criteria']:
        raise ValueError('Analysis needs requirements and observable success criteria')
    if not set(a['input_modes']) <= {'topic','material','script'} or not a['input_modes']:
        raise ValueError('input_modes must identify topic/material/script')
    ids=set()
    source_ids={x['id'] for x in sources}
    for req in a['requirements']:
        required(req,['id','text','priority','source_refs'],'requirement')
        if req['id'] in ids: raise ValueError('Duplicate requirement id')
        ids.add(req['id'])
        if not req['source_refs'] or not set(req['source_refs']) <= source_ids:
            raise ValueError('Requirements must refer to provided prompt/source IDs')
    ids=set()
    for fact in a['facts']:
        required(fact,['id','statement','evidence','protected'],'fact')
        if fact['id'] in ids: raise ValueError('Duplicate fact id')
        ids.add(fact['id']); check_evidence(fact['evidence'],sources)
        if 'value' in fact:
            if 'derivation' in fact:
                if contract.derived_value(fact,a['facts'])!=contract.Decimal(str(fact['value'])):raise ValueError('Derived fact does not match its reproducible calculation')
                continue
            val=str(fact['value']).replace(',','')
            if not any(re.search(r'(?<![\d.])'+re.escape(val)+r'(?![\d.])',e['quote'].replace(',','')) for e in fact['evidence']):
                raise ValueError(f'Numeric value is absent from evidence: {fact["id"]}')
    for item in a['contradictions']+a['gaps']:
        required(item,['description','blocking'],'gap/contradiction')
        if item['blocking'] and not item.get('resolution'):
            raise ValueError('Resolve blocking data gaps before a final plan')
    contract.validate_analysis(a)


def plan_validate(p,a):
    required(p,['title','narrative','analysis_hash','slides','feature_decisions','excluded_facts','design_recommendations','acceptance_checks'],'plan')
    if p['analysis_hash']!=digest(a): raise ValueError('Plan references stale analysis')
    if not p['slides'] or not p['acceptance_checks']: raise ValueError('Plan requires slides and acceptance checks')
    facts={x['id'] for x in a['facts']}; reqs={x['id'] for x in a['requirements']}
    slides=set(); component_ids=set(); covered=set(); used_facts=set()
    for slide in p['slides']:
        required(slide,['id','title','message','role','layout','why_layout','notes','requirement_ids','evidence_ids','timing_seconds'],'slide')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',slide['id']) or slide['id'] in slides: raise ValueError('Invalid or duplicate slide ID')
        slides.add(slide['id'])
        if slide['role'] not in ROLES: raise ValueError('Unknown page role')
        if slide['layout'] not in LAYOUTS+MAKE_LAYOUTS+['data-wide','diagram','freeform']: raise ValueError('Unknown layout')
        if not set(slide['evidence_ids']) <= facts or not set(slide['requirement_ids'])<=reqs: raise ValueError('Slide evidence/requirement reference not found')
        covered.update(slide['requirement_ids']); used_facts.update(slide['evidence_ids'])
        if not slide.get('components') and not slide.get('layout_data'):
            raise ValueError('Each slide needs native components or explicit layout_data')
        for c in slide.get('components',[]):
            required(c,['id','type'],'component')
            if c['id'] in component_ids: raise ValueError('Duplicate component ID')
            component_ids.add(c['id'])
            if c['type'] not in ('text','table','chart','shape','line','diagram','image','code'): raise ValueError('Unsupported native component')
            if c['type']=='chart':
                required(c,['chart_type','categories','series'],'chart')
                if c['chart_type']=='scatter' and any(not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) for v in c['categories']): raise ValueError('Scatter x coordinates must be finite numbers')
                if not c['series']: raise ValueError('Chart needs actual data')
                for series in c['series']:
                    if len(series.get('values',[]))!=len(c['categories']): raise ValueError('Chart category/value count mismatch')
                    if any(not isinstance(v,(float,int)) or isinstance(v,bool) or not math.isfinite(v) for v in series['values']): raise ValueError('Chart values must be finite numbers')
                    references=series.get('fact_ids',[])
                    if len(references)!=len(series['values']): raise ValueError('Each chart value needs a fact_id with its numeric value')
                    fact_map={f['id']:f for f in a['facts']}
                    for value,fid in zip(series['values'],references):
                        if fid not in fact_map or fact_map[fid].get('value')!=value: raise ValueError('Chart value does not match its evidence fact')
                        if fid not in slide['evidence_ids']: raise ValueError('Chart evidence must be mapped to its slide')
            if c['type']=='table':
                required(c,['rows'],'table')
                contract.table_grid(c)
            if 'bbox' in c:
                if len(c['bbox'])!=4 or any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in c['bbox']) or min(c['bbox'][2:])<=0: raise ValueError('Invalid component bounds')
            if c['type']=='image' and not Path(c.get('path','')).is_file(): raise ValueError('Image asset does not exist')
    uncovered=reqs-covered
    excluded={x['id'] for x in p['excluded_facts'] if x.get('reason')}
    protected={x['id'] for x in a['facts'] if x['protected']}
    if uncovered: raise ValueError('Unmapped requirements: '+','.join(sorted(uncovered)))
    if protected-used_facts-excluded: raise ValueError('Protected facts omitted without explanation')
    decisions=p['feature_decisions']
    known={x[0] for x in FEATURES}
    if len(decisions)!=len(known) or {x.get('id') for x in decisions}!=known: raise ValueError('Decide use/skip for every catalog feature')
    for item in decisions:
        required(item,['id','use','reason','slide_ids'],'feature decision')
        if not isinstance(item['use'],bool) or not item['reason'].strip(): raise ValueError('Feature decisions need boolean use and rationale')
        if not set(item['slide_ids']) <= slides: raise ValueError('Feature maps to unknown slide')
        if item['use'] and not item['slide_ids']: raise ValueError('Used feature needs slide mapping')
    for rec in p['design_recommendations']:
        required(rec,['style_id','reason'],'design recommendation'); style_by_id(rec['style_id'])
    if not p['design_recommendations']: raise ValueError('Plan must recommend designs with rationale')
    contract.validate_plan(p,a)


def render_plan(w,p,a):
    lines=['# PPT 제작 계획', '', f'**{p["title"]}**', '', f'목적: {a["purpose"]}',f'청중: {a["audience"]}',f'필요한 결정: {a["decision"]}', '', '## 이야기 구조',p['narrative'],'','## 페이지 계획','| 페이지 | 핵심 메시지 | 구성 | 근거 |','|---|---|---|---|']
    for s in p['slides']:
        lines.append(f'| {s["id"]} {s["title"]} | {s["message"]} | {s["layout"]}: {s["why_layout"]} | {", ".join(s["evidence_ids"])} |')
    lines+=['','## 기능 선택과 매핑','| 기능 | 채택 | 적용 페이지 | 이유 |','|---|---|---|---|']
    for d in p['feature_decisions']:
        lines.append(f'| {d["id"]} | {"사용" if d["use"] else "제외"} | {", ".join(d["slide_ids"])} | {d["reason"]} |')
    lines+=['','## 디자인 추천']+[f'- {d["style_id"]}: {d["reason"]}' for d in p['design_recommendations']]
    lines+=['','## 완료 기준']+['- '+x for x in p['acceptance_checks']]
    write_text(w/'PLAN.md','\n'.join(lines))


def node_run(w,command,job):
    save(w/'job.json',job)
    try:
        result=subprocess.run([RUNTIME['node'],str(ROOT/'scripts'/'engine.mjs'),command,str(w/'job.json')],capture_output=True,text=True,encoding='utf-8',timeout=300)
    except Exception as exc:
        if (w/'state.json').exists():
            state=state_at(w); bump(w,state,'blocked',command,dict(failure=dict(stage=command,message=str(exc))))
        raise
    write_text(w/f'{command}.stdout.log',result.stdout)
    write_text(w/f'{command}.stderr.log',result.stderr)
    if result.returncode:
        if (w/'state.json').exists():
            state=state_at(w); bump(w,state,'blocked',command,dict(failure=dict(stage=command,message=result.stderr[-2500:])))
        raise ValueError(f'{command} failed: {result.stderr[-2500:]}')
    return json.loads(result.stdout.strip().splitlines()[-1])


def execute(workspace_path,action,data=None):
    data=data or {}
    if action=='capabilities':
        return dict(actions=READ_ACTIONS+WRITE_ACTIONS,workflow=['prepare','save_analysis','save_plan','gallery','select_design','build','verify','review'],catalog=catalog(),contracts=str(ROOT/'references'/'contracts.md'))
    if action=='catalog': return catalog()
    if action=='doctor':
        return {key:dict(path=value,exists=Path(value).exists()) for key,value in RUNTIME.items() if key in ('python','node','node_modules','upstream','chromium') and value}
    w=workspace(workspace_path)
    if action=='status': return state_at(w)
    if action=='read':
        allowed=['intake.json','analysis.json','plan.json','selection.json','verification.json','state.json','catalog.json','page-state.json','sample-receipt.json','content-ledger.json']
        if data.get('file') not in allowed: raise ValueError('Unsupported read target')
        return load(w/data['file'])
    with locked(w):
        if action=='patch_existing':
            from patch_existing import patch
            return patch(w,data)
        if action=='prepare':
            if (w/'state.json').exists(): raise ValueError('Workspace already initialized; use a new deck directory or revise')
            required(data,['prompt'],'prepare')
            sources=[dict(id='prompt',sha256=digest(data['prompt']),records=[dict(locator='prompt',text=data['prompt'])],tables=[])]
            for i,p in enumerate(data.get('sources',[]),1):
                sources.append(dict(id=f'src{i}',**extract(p)))
            intake=dict(prompt=data['prompt'],sources=sources,prepared_at=now())
            save(w/'intake.json',intake)
            s=dict(schema_version=1,revision=0,status='prepared',intake_hash=digest(intake),history=[])
            bump(w,s,'prepared','prepare')
            return dict(revision=s['revision'],intake=str(w/'intake.json'),sources=sources,next='Read source records and write semantic analysis using contracts.md')
        s=state_at(w); check_rev(s,data)
        intake=load(w/'intake.json')
        if digest(intake)!=s['intake_hash']:raise ValueError('Intake changed outside the workflow; prepare a new source revision')
        sources=intake['sources']; current_sources(sources)
        if action=='recommend_layouts':
            need(s,'analysis_hash')
            for style in data['style_ids']: style_by_id(style)
            result=node_run(w,'recommend',dict(workspace=str(w),style_ids=data['style_ids'],slides=data.get('slides') or load(w/'plan.json')['slides']))
            bump(w,s,s['status'],action)
            return dict(revision=s['revision'],**result)
        if action=='save_analysis':
            a=data['analysis']; analysis_validate(a,sources)
            save(w/'analysis.json',a)
            for key in ('plan_hash','gallery_hash','selection_hash','build_hash','verification_hash','review_hash'): s.pop(key,None)
            bump(w,s,'analyzed',action,dict(analysis_hash=digest(a)))
            return dict(revision=s['revision'],analysis_hash=s['analysis_hash'])
        if action=='save_plan':
            need(s,'analysis_hash'); a=load(w/'analysis.json'); p=data['plan']; plan_validate(p,a)
            if digest(a)!=s['analysis_hash']:raise ValueError('Analysis changed outside the workflow')
            save(w/'plan.json',p); render_plan(w,p,a)
            save(w/'content-ledger.json',{page['id']:[dict(path=k,value=v) for k,v in contract.visible_values(page) if str(v).strip()] for page in p['slides']})
            save(w/'page-state.json',{page['id']:dict(status='pending',attempts=0) for page in p['slides']})
            for key in ('gallery_hash','selection_hash','build_hash','verification_hash','review_hash'): s.pop(key,None)
            bump(w,s,'planned',action,dict(plan_hash=digest(p)))
            return dict(revision=s['revision'],plan_hash=s['plan_hash'],plan=str(w/'PLAN.md'))
        if action=='gallery':
            need(s,'plan_hash'); p=load(w/'plan.json'); c=catalog(); save(w/'catalog.json',c)
            if digest(p)!=s['plan_hash']:raise ValueError('Plan changed outside the workflow')
            result=node_run(w,'gallery',dict(workspace=str(w),plan=p,catalog=c,plan_hash=s['plan_hash']))
            receipt=dict(plan_hash=s['plan_hash'],catalog_hash=digest(c),dependencies=contract.dependencies(p),gallery_file_hash=file_hash(result['gallery']),styles=[x['id'] for x in c['styles']],layouts=c['layouts']+c['make_layouts'],templates=[x['id'] for x in TEMPLATES])
            save(w/'gallery-receipt.json',receipt)
            s.pop('selection_hash',None)
            bump(w,s,'awaiting_design_choice',action,dict(gallery_hash=digest(receipt)))
            return dict(revision=s['revision'],gallery_hash=s['gallery_hash'],**result,next='Show gallery and all alternatives, then obtain the user choice; do not build final PPTX yet')
        if action=='select_design':
            need(s,'gallery_hash')
            receipt=load(w/'gallery-receipt.json')
            if digest(receipt)!=s['gallery_hash'] or receipt['gallery_file_hash']!=file_hash(w/'gallery'/'index.html'):raise ValueError('Gallery changed outside the workflow; regenerate it')
            choice=data['selection']; required(choice,['style_id','profile','template_id','layout_overrides','elements','plan_hash','gallery_hash','user_choice'],'selection')
            if choice['plan_hash']!=s['plan_hash'] or choice['gallery_hash']!=s['gallery_hash']: raise ValueError('Choice is bound to an old plan/gallery')
            if not choice['user_choice'].strip(): raise ValueError('Record the actual user selection text; never invent an approval')
            style=style_by_id(choice['style_id'])
            if choice['profile'] not in style.get('profiles',['engine']): raise ValueError('Unsupported profile')
            if choice['template_id'] not in {t['id'] for t in TEMPLATES}: raise ValueError('Unknown deck template')
            template=next(t for t in TEMPLATES if t['id']==choice['template_id'])
            current_plan=load(w/'plan.json')
            if receipt.get('dependencies')!=contract.dependencies(current_plan): raise ValueError('Assets changed after gallery; regenerate gallery')
            enabled={d['id'] for d in current_plan['feature_decisions'] if d['use']}
            family_feature={'fancy':'fancy.styles','make':'make.themes','brief':'style.briefs','custom':'custom.styles'}[choice['style_id'].split(':')[0]]
            if family_feature not in enabled: raise ValueError('Selected family is disabled in the feature plan: '+family_feature)
            if choice['profile']=='gallery' and 'fancy.gallery' not in enabled: raise ValueError('Enable fancy.gallery in plan')
            if choice['template_id']!='custom' and 'deck.templates' not in enabled: raise ValueError('Enable deck.templates in plan')
            if choice['style_id'].startswith(('brief:','custom:')) and any(not page.get('style_rule_applications') for page in current_plan['slides']): raise ValueError('Apply the selected source/custom style rules concretely on every page')
            if template['roles'] and [p['role'] for p in current_plan['slides']]!=template['roles']: raise ValueError('Selected template changes the narrative: revise the plan to its roles before recording the choice')
            for page,section in zip(current_plan['slides'],template.get('sections',[])):
                mapped=page.get('template_fields',{})
                if set(mapped)!=set(section['inputs']): raise ValueError('Map every selected template input to an authored page JSON pointer')
                for pointer in mapped.values():
                    if not contract.at(page,pointer): raise ValueError('Template input maps to empty content')
            if choice['style_id'].startswith('custom:'):
                custom=load(Path(style['reference']));applied={row['rule'] for page in current_plan['slides'] for row in page.get('style_rule_applications',[])}
                if not set(custom['rules'])<=applied:raise ValueError('Every saved custom rule needs a concrete application in the page plan')
            allowed_elements=set(catalog()['elements'])
            if not set(choice['elements'])<=allowed_elements: raise ValueError('Unknown design element')
            needed={'native-text'}
            mapping={'table':'native-table','chart':'native-chart','shape':'native-shape','line':'native-shape','diagram':'connected-diagram','image':'image-asset'}
            needed.update(mapping[c['type']] for slide in current_plan['slides'] for c in slide.get('components',[]) if c['type'] in mapping)
            if not needed<=set(choice['elements']): raise ValueError('Design choice removes required content elements; revise the plan explicitly first')
            ids={x['id'] for x in load(w/'plan.json')['slides']}
            for sid,bid in choice.get('blueprints',{}).items():
                page=next((page for page in current_plan['slides'] if page['id']==sid),None)
                if not page or page.get('blueprint_id')!=bid: raise ValueError('Selected blueprint requires a revised, mapped page plan')
            for sid,layout in choice['layout_overrides'].items():
                if sid not in ids or layout not in LAYOUTS+MAKE_LAYOUTS+['data-wide','diagram','freeform']: raise ValueError('Unknown slide/layout override')
                page=next(p for p in current_plan['slides'] if p['id']==sid)
                if page.get('components') and page['layout']!=layout: raise ValueError('Replan component geometry for the selected layout before recording it')
            if choice.get('background','paper')=='white' and choice['style_id'] in ('fancy:f','fancy:h','fancy:i'): raise ValueError('This style preserves its dark background; choose another style for white')
            choice['dependencies']=contract.dependencies(current_plan,choice)
            save(w/'selection.json',choice)
            s.pop('sample_hash',None)
            for key in ('verification_hash','review_hash'): s.pop(key,None)
            bump(w,s,'design_selected',action,dict(selection_hash=digest(choice)))
            return dict(revision=s['revision'],selection=choice,next='Build the native PPTX according to this exact plan and choice')
        if action in ('sample','build'):
            need(s,'selection_hash')
            p=load(w/'plan.json'); choice=load(w/'selection.json')
            if digest(load(w/'analysis.json'))!=s['analysis_hash']:raise ValueError('Analysis changed outside the workflow')
            if digest(p)!=s['plan_hash'] or digest(choice)!=s['selection_hash']: raise ValueError('Plan or choice changed outside the workflow')
            plan_validate(p,load(w/'analysis.json'))
            if choice.get('dependencies')!=contract.dependencies(p,choice): raise ValueError('An asset/style changed after selection; refresh gallery and selection')
            enabled={d['id'] for d in p['feature_decisions'] if d['use']}
            if action=='sample':
                sample_dir=w/'sample'; chosen=data.get('slide_ids') or [next((page['id'] for page in p['slides'] if any(c['type'] in ('table','chart','diagram') for c in page.get('components',[]))),p['slides'][0]['id'])]
                subset={**p,'slides':[page for page in p['slides'] if page['id'] in chosen]}
                if len(subset['slides'])!=len(set(chosen)) or not chosen: raise ValueError('Unknown sample slide')
                sample_dir.mkdir(exist_ok=True)
                try: result=node_run(sample_dir,'build',dict(workspace=str(sample_dir),plan=subset,selection=choice,purpose='sample'))
                except Exception as exc:
                    bump(w,s,'blocked',action,dict(failure=dict(stage='sample',message=str(exc))))
                    raise
                receipt=dict(plan_hash=s['plan_hash'],selection_hash=s['selection_hash'],pptx_hash=file_hash(sample_dir/'deck.pptx'),slides=chosen,approved=False)
                save(w/'sample-receipt.json',receipt); bump(w,s,'awaiting_sample_review',action)
                return dict(revision=s['revision'],**result,next='Render this native sample in Office and review it with the user before full production')
            if 'sample' in enabled:
                receipt=load(w/'sample-receipt.json') if (w/'sample-receipt.json').exists() else {}
                if not receipt.get('approved') or receipt.get('plan_hash')!=s['plan_hash'] or receipt.get('selection_hash')!=s['selection_hash'] or digest(receipt)!=s.get('sample_hash'): raise ValueError('Selected sample feature requires a reviewed native sample')
            target=w/'deck.pptx'
            if target.exists() and file_hash(target) not in (s.get('build_hash'),s.get('generated_hash')): raise ValueError('PPTX was modified outside the generator; preserve the user file and start a separate revision')
            result=node_run(w,'build',dict(workspace=str(w),plan=p,selection=choice,purpose='production'))
            s['generated_hash']=file_hash(target);save(w/'state.json',s)
            from verify import verify
            report=verify(Path(result['pptx']),load(w/'scene.json'),p,load(w/'analysis.json'))
            save(w/'verification.json',report)
            if not report['passed']:
                bump(w,s,'blocked',action,dict(failure=dict(stage='native-verification',issues=report['issues'])))
                raise ValueError('Native structure verification failed; see verification.json')
            bump(w,s,'built',action,dict(build_hash=file_hash(target),verification_hash=digest(report)))
            return dict(revision=s['revision'],**result,verification=report,next='Render the actual PPTX, inspect all pages and record review before delivery')
        if action=='sample_review':
            receipt=load(w/'sample-receipt.json'); report=data['review']
            contract.nonempty(report.get('user_choice'),'Actual user sample response')
            office=load(Path(report['native_edit_test']))
            contract.office_evidence(office,w/'sample'/'deck.pptx')
            if office.get('status')!='passed' or office.get('input_hash')!=receipt['pptx_hash'] or file_hash(w/'sample'/'deck.pptx')!=receipt['pptx_hash']: raise ValueError('Sample Office evidence missing, failed or stale')
            if receipt['plan_hash']!=s['plan_hash'] or receipt['selection_hash']!=s['selection_hash']: raise ValueError('Stale sample')
            if report.get('issues'): raise ValueError('Resolve sample issues first')
            receipt.update(approved=True,review=report); save(w/'sample-receipt.json',receipt)
            bump(w,s,'sample_accepted',action,dict(sample_hash=digest(receipt)))
            return dict(revision=s['revision'],status=s['status'])
        if action=='verify':
            need(s,'build_hash')
            from verify import verify
            report=verify(w/'deck.pptx',load(w/'scene.json'),load(w/'plan.json'),load(w/'analysis.json')); save(w/'verification.json',report)
            bump(w,s,'structure_verified' if report['passed'] else 'blocked',action,dict(verification_hash=digest(report)))
            return dict(revision=s['revision'],**report)
        if action=='review':
            need(s,'build_hash'); report=data['review']; required(report,['pptx_hash','pages','issues','native_edit_test'],'review')
            if report['pptx_hash']!=file_hash(w/'deck.pptx') or report['pptx_hash']!=s['build_hash']: raise ValueError('Review belongs to a different PPTX')
            ids={x['id'] for x in load(w/'plan.json')['slides']}
            if {x['slide_id'] for x in report['pages']}!=ids: raise ValueError('Review every slide')
            if report['issues'] or any(not x.get('passed') for x in report['pages']): raise ValueError('Resolve review issues first')
            contract.rubric(report)
            for item in report['pages']:
                if not Path(item.get('render_path','')).is_file(): raise ValueError('Review needs actual rendered-page evidence')
            native=Path(report['native_edit_test'])
            if not native.is_file(): raise ValueError('Native edit-test evidence missing')
            office=load(native)
            office_pages=contract.office_evidence(office,w/'deck.pptx')
            planned=load(w/'plan.json')['slides']
            if [item['slide_id'] for item in report['pages']]!=[page['id'] for page in planned]:raise ValueError('Review slide order differs from the plan')
            if any(Path(item['render_path']).resolve()!=Path(page['path']).resolve() for item,page in zip(report['pages'],office_pages)):raise ValueError('Review image does not belong to the corresponding Office page')
            if office.get('status')!='passed' or office.get('input_hash')!=s['build_hash']: raise ValueError('Office verification is missing, failed or stale')
            structural=load(w/'verification.json')
            if not structural['passed'] or structural['pptx_hash']!=s['build_hash']: raise ValueError('Structural verification is stale')
            warnings=[dict(slide=page['id'],**warn) for page in load(w/'scene.json') for warn in page['warnings']]
            dispositions=report.get('warning_dispositions',[])
            if len(dispositions)!=len(warnings) or any(row.get('warning_hash')!=digest(warn) or not row.get('explanation') or row.get('disposition') not in ('accepted-difference','resolved') for row,warn in zip(dispositions,warnings)): raise ValueError('Review every renderer warning explicitly; unsupported effects are not silent successes')
            save(w/'review.json',report)
            bump(w,s,'deliverable',action,dict(review_hash=digest(report)))
            return dict(revision=s['revision'],status='deliverable',pptx=str(w/'deck.pptx'))
        if action=='revise':
            need(s,'plan_hash'); p=load(w/'plan.json')
            required(data,['slide_id','changes','reason'],'revision')
            slide=next((x for x in p['slides'] if x['id']==data['slide_id']),None)
            if not slide: raise ValueError('Unknown slide')
            if (w/'deck.pptx').exists() and file_hash(w/'deck.pptx')!=s.get('build_hash'): raise ValueError('Preserve the manually edited PPTX; do not regenerate from an obsolete spec')
            allowed={'title','message','notes','layout','layout_data','components','why_layout','evidence_ids','requirement_ids','timing_seconds','bindings','blueprint_id','blueprint_mapping','style_rule_applications','template_fields'}
            if not set(data['changes'])<=allowed: raise ValueError('Unsupported revision field')
            slide.update(data['changes']); plan_validate(p,load(w/'analysis.json'))
            save(w/'plan.json',p); render_plan(w,p,load(w/'analysis.json'))
            for key in ('gallery_hash','selection_hash','verification_hash','review_hash'): s.pop(key,None)
            bump(w,s,'planned',action,dict(plan_hash=digest(p),revision_reason=data['reason']))
            return dict(revision=s['revision'],next='Refresh gallery and reconfirm changed design/content before production')
        if action=='save_style':
            required(data,['style'],'custom style'); style=data['style']
            required(style,['id','name','tokens','rules'],'custom style')
            if not re.fullmatch(r'custom:[a-z0-9-]{1,60}',style['id']): raise ValueError('Use custom:lowercase-name')
            permitted={'id','name','tokens','rules','profiles','cover','typography','spacing','density','layout_patterns','image_treatment','chart_colors'}
            if not set(style)<=permitted: raise ValueError('Store style rules only, not private deck content')
            if style.get('cover') and style['cover'] not in LAYOUTS+MAKE_LAYOUTS:raise ValueError('Unknown custom cover layout')
            if not isinstance(style['rules'],list) or any(not isinstance(rule,str) or not rule.strip() for rule in style['rules']): raise ValueError('Custom rules must be generic nonempty strings')
            for key,value in style.get('spacing',{}).items():
                if key not in ('margin','gap','body_y','title_y') or not isinstance(value,(int,float)) or not 0<=value<=400:raise ValueError('Invalid custom spacing token')
            if 'density' in style:
                if not isinstance(style['density'],dict) or not set(style['density'])<={'max_components','min_font_size'} or any(not isinstance(value,(int,float)) or value<=0 for value in style['density'].values()):raise ValueError('Density requires positive max_components/min_font_size tokens')
            if 'chart_colors' in style and (not isinstance(style['chart_colors'],list) or not style['chart_colors'] or any(not re.fullmatch(r'#?[0-9a-fA-F]{6}',v) for v in style['chart_colors'])):raise ValueError('Invalid custom chart palette')
            for key,value in style.get('typography',{}).items():
                if key.endswith('_font'):
                    if key not in ('body_font','title_font','label_font') or not re.fullmatch(r'[\w ,\-]+',value):raise ValueError('Invalid custom font name')
                elif key not in ('title_size','body_size') or not isinstance(value,(int,float)) or not 16<=value<=150:raise ValueError('Invalid custom font size')
            if not {'bg','fg','accent','panel'}<=set(style['tokens']) or not set(style['tokens'])<={'bg','fg','accent','accent2','panel','muted'} or any(not re.fullmatch(r'#[0-9a-fA-F]{6}',v) for v in style['tokens'].values()): raise ValueError('Custom tokens need bg/fg/accent/panel and optional accent2/muted as #RRGGBB')
            dest=STYLES/(style['id'][7:]+'.json')
            if dest.exists() and data.get('expected_style_hash')!=file_hash(dest): raise ValueError('Style exists; provide its expected_style_hash for a safe update')
            save(dest,style); bump(w,s,s['status'],action)
            return dict(revision=s['revision'],path=str(dest))
        raise ValueError('Unknown action')


if __name__=='__main__':
    request=load(sys.argv[1])
    try: print(json.dumps(execute(request.get('workspace',''),request['action'],request.get('data',{})),ensure_ascii=False,default=str))
    except Exception as exc:
        print(json.dumps(dict(error=type(exc).__name__,message=str(exc)),ensure_ascii=False)); sys.exit(1)
