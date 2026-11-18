"""Optional local stdio MCP (the plugin does not register it); semantic reasoning stays in the active Claude session."""
import json
import sys
from workbench import execute, READ_ACTIONS, WRITE_ACTIONS


def tool(name,actions,read):
    return dict(name=name,description=('Inspect PPT sources, state, full design catalog and workflow contracts.' if read else 'Advance the evidence-bound PPT workflow: prepare sources, record the model's analysis and feature-mapped plan, show all visual alternatives, record the actual user choice, then build native editable PPTX and verify. Read capabilities/contracts before writes; never invent a user choice.'),
                inputSchema=dict(type='object',properties=dict(workspace=dict(type='string',description='Absolute deck output directory'),action=dict(type='string',enum=actions),data=dict(type='object',additionalProperties=True)),required=['workspace','action','data'],additionalProperties=False),
                annotations=dict(readOnlyHint=read,destructiveHint=False,idempotentHint=read,openWorldHint=False))


TOOLS=[tool('ppt_read',READ_ACTIONS,True),tool('ppt_write',WRITE_ACTIONS,False)]


def dispatch(request):
    method=request.get('method'); params=request.get('params',{})
    if method=='initialize': return dict(protocolVersion='2024-11-05',capabilities=dict(tools={}),serverInfo=dict(name='ppt-maker',version='1.1.1'))
    if method=='ping': return {}
    if method=='tools/list': return dict(tools=TOOLS)
    if method=='tools/call':
        try:
            name=params.get('name'); args=params.get('arguments',{})
            allowed=READ_ACTIONS if name=='ppt_read' else WRITE_ACTIONS if name=='ppt_write' else []
            if args.get('action') not in allowed: raise ValueError('Action not exposed by this tool')
            value=execute(args.get('workspace',''),args['action'],args.get('data',{}))
            return dict(content=[dict(type='text',text=json.dumps(value,ensure_ascii=False,default=str))],isError=False)
        except Exception as exc:
            return dict(content=[dict(type='text',text=json.dumps(dict(error=type(exc).__name__,message=str(exc)),ensure_ascii=False))],isError=True)
    raise ValueError('Method not found')


if __name__=='__main__':
    sys.stdin.reconfigure(encoding='utf-8'); sys.stdout.reconfigure(encoding='utf-8')
    for line in sys.stdin:
        request={}
        try:
            request=json.loads(line)
            if 'id' not in request: continue
            result=dispatch(request)
            response=dict(jsonrpc='2.0',id=request['id'],result=result)
        except Exception as exc:
            response=dict(jsonrpc='2.0',id=request.get('id'),error=dict(code=-32600,message=str(exc)))
        print(json.dumps(response,ensure_ascii=False),flush=True)
