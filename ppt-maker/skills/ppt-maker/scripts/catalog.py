from pathlib import Path
import re
import json
from common import UPSTREAM, ROOT, STYLES, load

FANCY = UPSTREAM / 'Phlegonlabs--Powerpoint-fancy-design'
MAKE = UPSTREAM / 'Kuneosu--make-slide'
CODEX = UPSTREAM / 'ningzimu--codex-ppt-skill'
FANCY_NAMES = ['Swiss International', 'East Asian Minimalism', 'Risograph Print', 'Bauhaus Geometry', 'Organic Handcrafted', 'Art Deco Luxury', 'Neo Brutalism', 'Retro Futurism', 'Dark Editorial', 'Memphis Pop']
COVERS = ['cover-swiss-rail','cover-zen-void','cover-riso-poster','cover-bauhaus-frame','cover-organic-cluster','cover-deco-axis','cover-brutal-stack','cover-horizon-signal','cover-editorial-ledger','cover-memphis-splash']
LAYOUTS = ['hero-cover','editorial-thesis','offset-timeline','story-rail','metric-commentary','comparison-bands','card-constellation','process-ribbon','evidence-quote','chronology-matrix','manifesto-wall','ledger-columns'] + COVERS + ['balanced-quadrants','momentum-cascade','rollout-ladder','closing-grid']
MAKE_LAYOUTS = ['centered','wide','split','editorial']
ROLES = ['cover','agenda','divider','content','quote','comparison','process','cards','data','code','image','closing']
MAKE_THEMES = ['minimal-dark','minimal-light','corporate','gradient-pop','neon-terminal','paper','keynote-apple','magazine','data-focus','playful']
BRIEFS = [
    ('clean-professional','清爽专业风','깔끔한 전문형'), ('mckinsey-style','麦肯锡风格','컨설팅형'),
    ('scientific-defense','科研答辩风','학술 발표형'), ('teaching-courseware','教学课件风','교육형'),
    ('data-dashboard','数据仪表盘风','데이터 대시보드형'), ('creative-magazine','创意杂志风','창의적 잡지형'),
    ('e-ink-magazine','电子墨水杂志风','전자잉크 잡지형'), ('handdrawn-technical','手绘技术解释风','손그림 기술 설명형'),
    ('handdrawn-whiteboard','手绘白板风','화이트보드형'), ('warm-handmade','温暖手工风','따뜻한 수공예형'),
    ('retro-flat-illustration','复古扁平插画风','복고 평면 일러스트형'), ('party-government-red','党政红风格','공공 홍보 적색형')]
FEATURES = [
    ('intake.topic','M','주제에서 발표 구조 설계'),('intake.material','M','원문·데이터 근거 분석'),('intake.script','M','대본과 화면 분리'),
    ('roles','M','페이지 역할 12종'),('make.layouts','M','추가 배치 4종'),('make.themes','M','추가 테마 10종'),
    ('presenter','M','키보드·스와이프·전체화면·진행률·발표자 창·인쇄'),('talktrack','M','전환 멘트·시간·질문·데모'),
    ('fancy.styles','F','주 디자인 10종'),('fancy.layouts','F','일반·표지·발표용 26개 레이아웃'),('fancy.gallery','F','갤러리 참조'),
    ('geometry','F','표·조직도·시스템도 기하 보존'),('quality','F','가독성·안전 영역·내용·편집성 검사'),
    ('deck.templates','F','5장·10장 이야기 구성'),('brand','F','색·서체·로고 규칙'),('korean','F','한글 조판'),
    ('outline','C','주장·근거·페이지별 개요'),('sample','C','대표 시안'),('state','C','원자 저장·상태·해시·재시도'),
    ('partial-edit','C','컴포넌트별 수정'),('notes','C','실제 PPTX 발표자 노트'),('style.briefs','C','12종 디자인 브리프'),
    ('custom.styles','C','사용자 스타일 저장'),('assets.mapping','C','필수 원본 자료 연결'),('image.assets','C','개별 사진·삽화 생성·편집')]
TEMPLATES = [
    dict(id='custom',name='자료 맞춤 구성',roles=[],description='자료와 목적에 맞춰 자유롭게 장수를 정합니다.'),
    dict(id='five-slide',name='5장 요약형',roles=['cover','content','comparison','data','closing'],description='표지 → 배경 → 현재/목표 → 근거 → 결정'),
    dict(id='ten-slide',name='10장 설명형',roles=['cover','content','comparison','data','quote','cards','process','content','process','closing'],description='표지 → 배경 → 비교 → 근거 → 판단 → 구성 → 실행 → 위험 → 일정 → 결정')]
TEMPLATES[1]['sections']=[dict(inputs=fields,role=role) for fields,role in zip([
    ['title','subtitle','goal'],['title','summary'],['title','left_column','right_column'],
    ['title','key_number','explanation','supporting_points'],['title','takeaways']],TEMPLATES[1]['roles'])]
TEMPLATES[1]['reference']=str(FANCY/'references'/'deck-markdown-template.md')
TEMPLATES[2]['sections']=[dict(inputs=fields,role=role) for fields,role in zip([
    ['title','goal'],['context','opportunity'],['current','target'],['metric','evidence'],
    ['judgment','reason'],['solution','modules'],['execution','owners'],['risks','assumptions'],
    ['milestones','timing'],['decision','next_steps']],TEMPLATES[2]['roles'])]
TEMPLATES[2]['reference']=str(FANCY/'scripts'/'template_style_cases'/'page_specs.mjs')


def catalog():
    styles = []; blueprints=[]
    for i, name in enumerate(FANCY_NAMES):
        letter = chr(97+i)
        styles.append(dict(id='fancy:'+letter, name=name, family='fancy', cover=COVERS[i], profiles=['engine','gallery'],
                           reference=str(FANCY / 'styles' / f'style_{letter}.md'), preview=str(FANCY / 'assets' / f'style-preview-{letter}.png')))
    for name in MAKE_THEMES:
        styles.append(dict(id='make:'+name, name=name, family='make', cover='hero-cover', profiles=['engine'],
                           reference=str(MAKE / 'themes' / name / 'README.md'), preview_html=str(MAKE / 'themes' / name / 'reference.html')))
    for key, zh, ko in BRIEFS:
        styles.append(dict(id='brief:'+key, name=ko, family='brief', cover='hero-cover', profiles=['engine'],
                           reference=str(CODEX / 'skills' / 'codex-ppt' / 'references' / (zh+'.md')), preview=str(CODEX / 'assets' / 'style-previews' / (key+'.png'))))
        raw=(CODEX/'skills'/'codex-ppt'/'references'/(zh+'.md')).read_text(encoding='utf-8')
        brief=json.loads(re.search(r'```json\s*([\s\S]*?)```',raw).group(1))
        styles[-1]['rules']={k:v for k,v in brief.items() if k not in ('type','style_name','layout_blueprints')}
        for index,b in enumerate(brief.get('layout_blueprints',[])):
            blueprints.append(dict(id=f'brief:{key}:{index}',style_id='brief:'+key,reference=styles[-1]['reference'],**b))
    user_styles=STYLES
    for file in sorted(user_styles.glob('*.json')):
        item=load(file)
        if re.fullmatch(r'custom:[a-z0-9-]{1,60}',item.get('id','')):
            styles.append(dict(id=item['id'],name=item['name'],family='custom',cover=item.get('cover','hero-cover'),profiles=['engine'],reference=str(file),rules=item.get('rules',[])))
    return dict(styles=styles, blueprints=blueprints, layouts=LAYOUTS, make_layouts=MAKE_LAYOUTS, roles=ROLES, templates=TEMPLATES,
                features=[dict(id=i,source=s,name=n) for i,s,n in FEATURES],
                elements=['native-text','native-table','native-chart','native-shape','connected-diagram','image-asset','decoration'],
                production='native-objects-only', styles_count=len(styles))


def style_by_id(key):
    found = next((x for x in catalog()['styles'] if x['id'] == key), None)
    if found:
        return found
    custom = STYLES / (key.removeprefix('custom:') + '.json')
    if key.startswith('custom:') and re.fullmatch(r'custom:[a-z0-9-]{1,60}',key) and custom.is_file():
        return load(custom)
    raise ValueError(f'Unknown style: {key}')
