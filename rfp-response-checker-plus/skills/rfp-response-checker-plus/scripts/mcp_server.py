"""Optional JSON-line MCP stdio adapter (the plugin does not register it); no daemon, port or external model provider."""
import json
import sys
from workbench import execute, ACTIONS

READ_ACTIONS=['capabilities','status','read','search','prepare','company_plan','review','checker_input','history','snapshot']
WRITE_ACTIONS=[a for a in ACTIONS if a not in READ_ACTIONS]


def tool(name,actions,readonly):
    return {'name':name,'description':('Inspect RFP workspaces and prepare evidence-grounded Claude extraction, coverage review and drafting tasks.' if readonly else 'Save source-grounded requirements, proposal sections and semantic coverage decisions, or export actual Office/PDF drafts. Mutations require expected_revision except init/export/render_pdf. Use rfp_read capabilities and the integrated skill for payload contracts.'),
            'inputSchema':{'type':'object','properties':{'workspace':{'type':'string','description':'Absolute user workspace; outputs stay here'},'action':{'type':'string','enum':actions},'data':{'type':'object','additionalProperties':True}},'required':['workspace','action','data'],'additionalProperties':False},
            'annotations':{'readOnlyHint':readonly,'destructiveHint':False,'idempotentHint':readonly,'openWorldHint':False}}

TOOLS=[tool('rfp_read',READ_ACTIONS,True),tool('rfp_write',WRITE_ACTIONS,False)]


def dispatch(request):
    method=request.get('method'); params=request.get('params',{})
    if method=='initialize': return {'protocolVersion':'2024-11-05','capabilities':{'tools':{}},'serverInfo':{'name':'rfp-response-checker-plus','version':'1.1.0'}}
    if method=='ping': return {}
    if method=='tools/list': return {'tools':TOOLS}
    if method=='tools/call':
        name=params.get('name'); args=params.get('arguments',{})
        try:
            allowed=READ_ACTIONS if name=='rfp_read' else WRITE_ACTIONS if name=='rfp_write' else []
            if args.get('action') not in allowed: raise ValueError('Action is not exposed by this tool')
            result=execute(args['workspace'],args['action'],args.get('data',{}))
            return {'content':[{'type':'text','text':json.dumps(result,ensure_ascii=False)}],'isError':False}
        except Exception as exc: return {'content':[{'type':'text','text':json.dumps({'error':type(exc).__name__,'message':str(exc)},ensure_ascii=False)}],'isError':True}
    raise ValueError('Method not found')


if __name__=='__main__':
    sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        request={}
        try:
            request=json.loads(line)
            if 'id' not in request: continue
            result=dispatch(request)
            response={'jsonrpc':'2.0','id':request['id'],'result':result}
        except Exception as exc:
            response={'jsonrpc':'2.0','id':request.get('id'),'error':{'code':-32601 if str(exc)=='Method not found' else -32600,'message':str(exc)}}
        print(json.dumps(response,ensure_ascii=False),flush=True)
