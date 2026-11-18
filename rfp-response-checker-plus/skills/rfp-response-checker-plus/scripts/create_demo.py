"""Synthetic acceptance fixture: no real supplier facts or submission."""
import json
from pathlib import Path
import sys
from workbench import execute, Workspace, SECTIONS

workspace=Path(sys.argv[1]).resolve()
execute(str(workspace),'init',{'title':'합성 예시 — 서비스 운영 RFP'})
def change(action,**data):
    return execute(str(workspace),action,{'expected_revision':Workspace(workspace).load()['revision'],**data})
rfp='The supplier must encrypt stored customer data with AES-256.\nThe supplier must provide 24/7 technical support.\nThe supplier must submit monthly service reports.'
knowledge='Demo supplier encrypts stored customer data with AES-256. Its current support hours are Monday to Friday, 09:00 to 18:00. Monthly reporting is not yet offered.'
change('add_source',name='Synthetic RFP',text=rfp,role='rfp')
change('add_source',name='Synthetic supplier capability sheet',text=knowledge,role='company')
state=Workspace(workspace).load(); rfp_id=state['documents'][0]['id']; company_id=state['documents'][1]['id']
change('requirements',items=[{'id':f'REQ-{i:03d}','text':line,'category':'security' if i==1 else 'support','priority':'critical','status':'approved','evidence':{'document_id':rfp_id,'location':'text:1','quote':line}} for i,line in enumerate(rfp.splitlines(),1)])
change('profile',fields={'name':{'value':'Demo supplier (synthetic fixture)','evidence':[{'document_id':company_id,'quote':'Demo supplier'}]},'certifications':{'value':None}})
content=[
    '본 문서는 합성 자료로 수행한 통합 검증용 제안서입니다. 저장 데이터 암호화는 제공 자료로 확인했으며, 24시간 지원과 월간 보고는 보완이 필요합니다.\n\n| 요구사항 | 현재 판단 |\n|---|---|\n| REQ-001 | 근거 확보 |\n| REQ-002 | 지원시간 확대 필요 |\n| REQ-003 | 보고 체계 정의 필요 |',
    '합성 공급사 자료는 저장 데이터 암호화 기능과 평일 지원시간만 설명합니다. 실제 설립연도, 인원, 인증, 고객 실적은 입력하지 않았습니다.\n\n[CUSTOMIZE: 실제 회사의 승인된 소개와 인증 근거를 입력하세요.]',
    'We encrypt stored customer data with AES-256.\n\nOur technical support is available Monday to Friday, 09:00 to 18:00.\n\n저장 데이터 암호화 적용 대상과 키 관리 절차는 착수 단계에서 확인합니다. 지원시간 확대와 월간 보고의 제공 약속은 승인 전까지 기재하지 않습니다.',
    '| 역할 | 책임 | 담당자 |\n|---|---|---|\n| 사업 책임자 | 범위·일정 승인 | [CUSTOMIZE: 담당자] |\n| 기술 책임자 | 암호화 적용·검증 | [CUSTOMIZE: 담당자] |\n| 운영 책임자 | 지원시간·보고 체계 협의 | [CUSTOMIZE: 담당자] |',
    '| 단계 | 산출물 | 완료 조건 |\n|---|---|---|\n| 요구사항 확인 | 쟁점 목록·대응표 | 지원범위 합의 |\n| 설계 | 보안·운영 설계서 | 담당자 검토 |\n| 검증 | 검증 기록 | 요구사항별 증빙 확보 |\n\n[CUSTOMIZE: 승인된 일정과 실제 투입 인력을 입력하세요.]',
    '| 위험 | 영향 | 대응 |\n|---|---|---|\n| 24시간 지원 근거 부족 | 필수 요건 미충족 가능 | 지원 인력과 체계 확정 |\n| 월간 보고 미제공 | 정기 보고 누락 | 보고 내용·담당자·일정 협의 |\n\n위 위험은 제안 검토 의견이며 원문에 없는 추가 발주 요건으로 취급하지 않습니다.',
    '요구사항별 원문, 답변 인용과 누락 항목은 별도 대응표와 분석 결과에 저장합니다. 문서가 요구사항을 언급했는지와 제품이 실제 충족하는지를 별도로 검토합니다.',
    '[CUSTOMIZE: 승인된 단가, 수량, 기간, 세금, 지급 조건을 입력하세요.]\n\n미확정 가격이나 비용 절감 수치를 산출 결과로 표시하지 않습니다.',
    '[CUSTOMIZE: 사용 허가를 받은 실제 사례와 성과 근거를 입력하세요.]\n\n원본 GitHub의 예시 고객명과 수치는 실제 공급사 실적으로 사용하지 않습니다.'
]
for i,(title,text) in enumerate(zip(SECTIONS,content),1):
    change('section',id=f'S{i}',title=title,markdown=text,requirement_ids=['REQ-001','REQ-002','REQ-003'] if i in (1,3,6,7) else [],evidence=[{'document_id':company_id,'quote':knowledge}] if i in (1,2,3) else [],acknowledge_inputs=True)
for rid,status,quote,explanation in [('REQ-001','met','Demo supplier encrypts stored customer data with AES-256.','명시된 암호화 근거'),('REQ-002','not_met','Its current support hours are Monday to Friday, 09:00 to 18:00.','24시간 지원 범위와 불일치'),('REQ-003','not_met','Monthly reporting is not yet offered.','월간 보고 미제공')]:
    change('assessment',entity='Demo supplier',requirement_id=rid,status=status,explanation=explanation,evidence=[{'document_id':company_id,'quote':quote}])
for rid in ['REQ-001','REQ-002','REQ-003']:
    change('assessment',entity='Unresearched competitor',requirement_id=rid,status='unknown',explanation='No competitor source supplied',evidence=[])
packet=execute(str(workspace),'checker_input',{})
(workspace/'checker-input.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'workspace':str(workspace),'revision':packet['revision'],'checker_input':str(workspace/'checker-input.json')},ensure_ascii=False))
