import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from workbench import execute, Workspace, digest, response_text, validate_state
from documents import extract, chunks
from exports import html_document, safe_cell, blocks, korean_font, write_pdf

RFP='The supplier must encrypt stored customer data with AES-256.\nThe supplier must provide 24/7 technical support.\nThe supplier must submit monthly service reports.'
KB='Our product encrypts stored customer data with AES-256. Our support team provides 24/7 technical support.'


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        parent=Path(os.environ.get('RFP_TEST_ROOT',tempfile.gettempdir())).resolve(); parent.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='rfp-test-',dir=parent); self.root=Path(self.tmp.name).resolve()
        assert self.root.is_relative_to(parent)
        execute(str(self.root),'init',{'title':'한글 RFP 통합 검증'})
        self.write('add_source',name='RFP',text=RFP,role='rfp')
        self.doc=self.state()['documents'][0]['id']
        self.write('add_source',name='Company',text=KB,role='company')
        self.company=self.state()['documents'][1]['id']
        self.items=[{'id':f'REQ-{i:03d}','text':line,'category':'security' if i==1 else 'support','priority':'critical','status':'approved','evidence':{'document_id':self.doc,'quote':line,'location':'text:1'}} for i,line in enumerate(RFP.splitlines(),1)]
        self.write('requirements',items=self.items)
        self.write('settings',requested_sections=['Technical Approach'])

    def tearDown(self): self.tmp.cleanup()
    def state(self): return Workspace(self.root).load()
    def read(self,action,**data): return execute(str(self.root),action,data)
    def write(self,action,**data): return execute(str(self.root),action,{'expected_revision':self.state()['revision'],**data})
    def draft(self,text=None):
        self.write('section',id='S1',title='Technical Approach',markdown=text or KB,requirement_ids=['REQ-001','REQ-002'],evidence=[{'document_id':self.company,'quote':KB}],acknowledge_inputs=True)
    def coverage(self):
        self.write('coverage',items=[{'requirement_id':'REQ-001','status':'addressed','response_evidence':'Our product encrypts stored customer data with AES-256.','gap':''},{'requirement_id':'REQ-002','status':'addressed','response_evidence':'Our support team provides 24/7 technical support.','gap':''},{'requirement_id':'REQ-003','status':'not_addressed','response_evidence':'','gap':'Monthly reports missing'}])

    def test_grounded_workflow_and_missing_requirement(self):
        self.draft(); self.coverage(); report=self.read('review')
        self.assertFalse(report['passed']); self.assertEqual(report['statistics']['weighted_coverage_score'],66.67)
        self.assertTrue(any(i['detail']=='REQ-003' for i in report['issues']))

    def test_stale_write_rejected_without_changes(self):
        original=self.state()
        with self.assertRaisesRegex(ValueError,'Stale'): execute(str(self.root),'settings',{'expected_revision':0,'forbidden_terms':[]})
        self.assertEqual(original,self.state())

    def test_false_requirement_quote_rejected(self):
        items=copy.deepcopy(self.items); items[0]['evidence']['quote']='Never appeared'
        with self.assertRaisesRegex(ValueError,'Quote not found'): self.write('requirements',items=items)

    def test_wrong_source_role_rejected(self):
        item=copy.deepcopy(self.items[0]); item['evidence']={'document_id':self.company,'quote':KB}
        with self.assertRaisesRegex(ValueError,'rfp'): self.write('requirements',items=[item])

    def test_duplicate_ids_and_partial_coverage_rejected(self):
        with self.assertRaisesRegex(ValueError,'Duplicate'): self.write('requirements',items=[self.items[0],self.items[0]])
        self.draft()
        with self.assertRaisesRegex(ValueError,'every active'): self.write('coverage',items=[])

    def test_false_response_quote_rejected(self):
        self.draft(); self.coverage(); items=copy.deepcopy(self.state()['coverage']); items[0]['response_evidence']='Does not exist'
        with self.assertRaisesRegex(ValueError,'proposal'): self.write('coverage',items=items)

    def test_draft_edit_invalidates_coverage(self):
        self.draft(); self.coverage(); self.draft(KB+' Revised.')
        self.assertEqual(self.state()['coverage'],[])

    def test_profile_fact_needs_evidence(self):
        with self.assertRaisesRegex(ValueError,'evidence'): self.write('profile',fields={'size':{'value':'10,000 employees'}})
        self.write('profile',fields={'services':{'value':'Encryption and support','evidence':[{'document_id':self.company,'quote':KB}]}})
        self.assertTrue(self.state()['profile']['services']['evidence'])

    def test_profile_change_marks_draft_stale(self):
        self.draft(); self.coverage()
        self.write('profile',fields={'name':{'value':'Example Test Company','user_supplied':True}})
        self.assertTrue(self.state()['draft_stale']); self.assertEqual(self.state()['coverage'],[])

    def test_search_real_knowledge_not_mock(self):
        result=self.read('search',query='AES-256 encryption',roles=['company'])
        self.assertEqual(result['matches'][0]['document_id'],self.company)
        self.assertEqual(self.read('search',query='nonexistentzqyx',roles=['company'])['matches'],[])

    def test_long_document_pagination_preserves_tail(self):
        self.write('add_source',name='Long',text='A'*13000+' FINAL REQUIREMENT',role='rfp')
        pages=[]; offset=0
        while True:
            packet=self.read('prepare',stage='analysis',limit=1,offset=offset); pages.extend(packet['chunks'])
            if packet['next_offset'] is None: break
            offset=packet['next_offset']
        self.assertIn('FINAL REQUIREMENT',''.join(c['text'] for c in pages))

    def test_english_and_korean_search(self):
        self.write('add_source',name='Korean',text='개인정보 암호화와 접근 통제를 제공합니다.',role='knowledge')
        self.assertTrue(self.read('search',query='암호화')['matches'])

    def test_review_forbidden_case_and_customization(self):
        self.draft('We GUARANTEE 100% uptime. [CUSTOMIZE: approved price]')
        codes={i['code'] for i in self.read('review')['issues']}
        self.assertIn('forbidden_term',codes); self.assertIn('customization',codes)

    def test_three_review_limit(self):
        for _ in range(3): self.write('record_review',cycle='test',findings=['Gap'])
        with self.assertRaisesRegex(ValueError,'Three reviews'): self.write('record_review',cycle='test',findings=[])

    def test_requirement_bulk_rejection(self):
        self.draft(); self.write('review_requirements',ids=['REQ-002'],updates={'status':'rejected'})
        self.assertEqual(self.state()['sections'][0]['requirement_ids'],['REQ-001'])
        self.assertEqual(self.read('status')['statistics']['requirements'],2)

    def test_section_edit_retains_order(self):
        self.draft(); self.write('section',id='S2',title='Other',markdown='Other text',requirement_ids=[])
        self.draft(KB+' Updated.'); self.assertEqual([s['id'] for s in self.state()['sections']],['S1','S2'])

    def test_competitor_unknown_and_evidence_rule(self):
        with self.assertRaisesRegex(ValueError,'evidence'): self.write('assessment',entity='Competitor',requirement_id='REQ-001',status='met',explanation='Unsupported')
        self.write('assessment',entity='Competitor',requirement_id='REQ-001',status='unknown',explanation='No evidence',evidence=[])

    def test_archive_rejects_live_sources(self):
        with self.assertRaisesRegex(ValueError,'active requirements'): self.write('archive_document',document_id=self.doc)
        self.write('profile',fields={'services':{'value':'AES','evidence':[{'document_id':self.company,'quote':KB}]}})
        with self.assertRaisesRegex(ValueError,'company profile'): self.write('archive_document',document_id=self.company)

    def test_restore_is_append_only(self):
        old=self.state()['revision']; self.draft(); restored=self.write('restore',revision=old)
        self.assertGreater(restored['revision'],old); self.assertEqual(self.state()['sections'],[])
        self.assertEqual(len(self.read('history')['revisions']),restored['revision']+1)

    def test_tampered_snapshot_rejected(self):
        snapshot=self.read('snapshot'); snapshot['state']['title']='Tampered'
        with self.assertRaisesRegex(ValueError,'integrity'): self.write('import_snapshot',snapshot=snapshot)
        snapshot['sha256']=digest(snapshot['state']); snapshot['state']['documents'][0]['units'][0]['text']='Tampered'; snapshot['sha256']=digest(snapshot['state'])
        with self.assertRaisesRegex(ValueError,'integrity'): self.write('import_snapshot',snapshot=snapshot)

    def test_checker_result_bridge(self):
        self.draft(); self.coverage(); input_=self.read('checker_input')
        result={'status':'success','errors':[],'rfp_source_text':input_['rfp_text'],'response_source_text':input_['response_text'],'coverage_items':[{'rfp_evidence':r['evidence']['quote'],'requirement_text':r['text'],'coverage_status':c['status'],'response_evidence':c['response_evidence'],'gap':c['gap']} for r,c in zip(self.state()['requirements'],self.state()['coverage'])]}
        self.write('checker_result',result=result)
        self.assertEqual(self.state()['coverage'][0]['engine'],'RFP Response Checker hosted tool')
        result['response_source_text']='stale'
        with self.assertRaisesRegex(ValueError,'stale'): self.write('checker_result',result=result)

    def test_standalone_extraction_review_and_export_without_hosted_service(self):
        caps=self.read('capabilities'); self.assertEqual(caps['required_apps'],[])
        packet=self.read('prepare',stage='analysis')
        self.assertIn(RFP, '\n'.join(c['text'] for c in packet['chunks']))
        # Model decisions are explicit inputs, not keyword-based guesses by the runtime.
        self.draft('We encrypt stored customer data with AES-256. Support is available weekdays from 09:00 to 18:00.')
        review=self.read('prepare',stage='review'); self.assertEqual(len(review['requirements']),3)
        self.write('coverage',items=[
            {'requirement_id':'REQ-001','status':'addressed','response_evidence':'We encrypt stored customer data with AES-256.','gap':''},
            {'requirement_id':'REQ-002','status':'partially_addressed','response_evidence':'Support is available weekdays from 09:00 to 18:00.','gap':'No 24/7 support commitment'},
            {'requirement_id':'REQ-003','status':'not_addressed','response_evidence':'','gap':'Monthly reports absent'}])
        state=self.state(); self.assertEqual(state['checker_runs'],[])
        self.assertEqual(self.read('status')['statistics']['weighted_coverage_score'],50.0)
        self.assertEqual(state['coverage'][0]['engine'],'Claude semantic review')
        out=self.read('export',formats=['md','json'])
        self.assertTrue((Path(out['directory'])/'proposal.md').is_file())

    def test_html_escapes_active_content_and_zero_score(self):
        result=html_document('<script>bad</script>','<img src=x onerror=bad>\n## Heading',{'weighted_coverage_score':0,'coverage':{},'unassessed':0})
        self.assertNotIn('<script>',result); self.assertNotIn('<img src=',result); self.assertIn('0 / 100',result); self.assertNotIn('92 / 100',result)
        self.assertTrue(safe_cell('=1+1').startswith("'"))

    def test_actual_docx_xlsx_pdf_zip_exports(self):
        self.draft(KB+'\n\n한글 검토용 문서입니다.\n\n| 항목 | 내용 |\n|---|---|\n| 보안 | AES-256 암호화 |')
        self.coverage(); exported=self.read('export'); out=Path(exported['directory'])
        with zipfile.ZipFile(out/'proposal.docx') as z: self.assertIn('word/document.xml',z.namelist())
        with zipfile.ZipFile(out/'compliance-matrix.xlsx') as z: self.assertIn('xl/workbook.xml',z.namelist())
        from pypdf import PdfReader
        self.assertIn('한글',''.join(p.extract_text() for p in PdfReader(out/'proposal.pdf').pages))
        with zipfile.ZipFile(out/'submission-draft.zip') as z: self.assertIn('manifest.json',z.namelist())
        self.assertIn('AES-256','\n'.join(u['text'] for u in extract(out/'proposal.docx')['units']))
        self.assertIn('REQ-003','\n'.join(u['text'] for u in extract(out/'compliance-matrix.xlsx')['units']))

    def test_empty_pdf_ocr_then_reingest(self):
        from pypdf import PdfWriter
        file=self.root/'scanned.pdf'; writer=PdfWriter(); writer.add_blank_page(width=595,height=842)
        with file.open('wb') as f: writer.write(f)
        self.write('ingest',paths=[str(file)],role='rfp'); d=self.state()['documents'][-1]
        self.assertTrue(d['warnings']); result=self.read('render_pdf',document_id=d['id']); self.assertTrue(Path(result['pages'][0]).exists())
        self.write('ocr',document_id=d['id'],location='page:1',text='Visual transcription fixture')
        self.assertEqual(self.state()['documents'][-1]['warnings'],[])

    def test_mcp_stdio_read_write_and_errors(self):
        requests=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2024-11-05'}},{'jsonrpc':'2.0','method':'notifications/initialized'},{'jsonrpc':'2.0','id':2,'method':'tools/list'},{'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'rfp_read','arguments':{'workspace':str(self.root),'action':'status','data':{}}}},{'jsonrpc':'2.0','id':4,'method':'tools/call','params':{'name':'rfp_read','arguments':{'workspace':str(self.root),'action':'settings','data':{}}}}]
        run=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/mcp_server.py')],input='\n'.join(json.dumps(r) for r in requests)+'\n',capture_output=True,text=True,encoding='utf-8',timeout=15)
        self.assertEqual(run.returncode,0,run.stderr); output=[json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual(len(output),4); self.assertEqual(len(output[1]['result']['tools']),2); self.assertFalse(output[2]['result']['isError']); self.assertTrue(output[3]['result']['isError'])

    def test_vendor_parity(self):
        import workbench as workbench_module
        source=json.loads((ROOT/'SOURCE.json').read_text(encoding='utf-8'))
        count=0
        for repo in source['repositories']:
            folder=repo['repository'].replace('/','--')
            for item in repo['files']:
                self.assertEqual(hashlib.sha256((workbench_module.VENDOR/folder/item['path']).read_bytes()).hexdigest(),item['sha256']); count+=1
        self.assertEqual(count,108)

    def test_filter_remove_and_restore_comparison(self):
        filtered=self.read('read',key='requirements',filters={'category':'security'})
        self.assertEqual(filtered['total'],1)
        self.write('assessment',entity='Competitor',requirement_id='REQ-001',status='unknown',explanation='No evidence')
        rev=self.state()['revision']; self.write('remove_assessments',entity='Competitor')
        self.assertEqual(self.state()['assessments'],[])
        self.write('restore',revision=rev); self.assertEqual(len(self.state()['assessments']),1)
        self.draft(); self.write('remove_section',id='S1'); self.assertEqual(self.state()['sections'],[])

    def test_xls_multi_sheet_and_website_plan(self):
        qa=os.environ.get('RFP_QA_DEPS')
        if not qa: self.skipTest('RFP_QA_DEPS with xlwt is required for the legacy XLS fixture')
        sys.path.insert(0,qa); import xlwt
        book=xlwt.Workbook(); book.add_sheet('Requirements').write(0,0,'Must encrypt'); book.add_sheet('일정').write(0,0,'월간 보고')
        path=self.root/'legacy.xls'; book.save(str(path)); result=extract(path)
        self.assertEqual(len(result['units']),2); self.assertIn('월간 보고',result['units'][1]['text'])
        plan=self.read('company_plan',url='https://example.com/about')
        self.assertEqual(plan['max_successful_pages'],5); self.assertEqual(plan['candidate_urls'][0],'https://example.com')
        with self.assertRaises(ValueError): self.read('company_plan',url='file:///C:/private')

    def test_long_table_row_and_literal_pipe(self):
        table='| Type | Requirement |\n|---|---|\n| A \\| B | '+('긴 요구사항 검토 문장입니다. '*180)+' |'
        parsed=list(blocks(table)); self.assertEqual(parsed[0][1][1][0],'A | B')
        path=self.root/'long-table.pdf'; write_pdf(path,'Long table',table)
        from pypdf import PdfReader
        self.assertGreater(len(PdfReader(path).pages),1)

    def test_korean_pdf_text_and_symbols(self):
        from pypdf import PdfReader
        from reportlab.pdfbase.ttfonts import TTFont
        text='① 면적 120㎡, 온도 25℃ 이하로 甲과 乙이 합의합니다.'
        path=self.root/'korean.pdf'; write_pdf(path,'한글 제안서',text)
        self.assertIn(''.join(text.split()),''.join(PdfReader(path).pages[0].extract_text().split()))
        glyphs=TTFont('coverage',str(korean_font())).face.charToGlyph
        self.assertEqual([c for c in text if ord(c) not in glyphs],[])


if __name__=='__main__': unittest.main(verbosity=2)
