// Local stdio MCP server: ppt_read and ppt_write, the same two tools as the Codex plugin.
// Every call runs run.py, so MCP and the command line share one implementation, and the server
// starts (and says how to finish setup) on a machine where the runtime is not installed yet.
// Node built-ins only. Semantic reasoning stays in the active Claude session.
import {spawn} from 'node:child_process';
import fs from 'node:fs/promises';
import {existsSync} from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import readline from 'node:readline';
import {fileURLToPath} from 'node:url';

const launcher=path.join(path.dirname(fileURLToPath(import.meta.url)),'run.py');
const home=process.env.PPT_MAKER_HOME||path.join(os.homedir(),'.claude','skill-runtimes','ppt-maker');
const python=path.join(home,'venv',...(process.platform==='win32'?['Scripts','python.exe']:['bin','python']));

// Keep equal to READ_ACTIONS and WRITE_ACTIONS in workbench.py.
const READ=['capabilities','catalog','status','read','doctor'];
const WRITE=['prepare','save_analysis','save_plan','recommend_layouts','gallery','select_design','sample','sample_review','build','verify','review','revise','save_style','patch_existing'];

const tool=(name,actions,read,description)=>({name,description,
 inputSchema:{type:'object',properties:{workspace:{type:'string',description:'Absolute deck output directory; "" for capabilities, catalog and doctor'},action:{type:'string',enum:actions},data:{type:'object',additionalProperties:true}},required:['workspace','action','data'],additionalProperties:false},
 annotations:{readOnlyHint:read,destructiveHint:false,idempotentHint:read,openWorldHint:false}});
const TOOLS=[
 tool('ppt_read',READ,true,'Inspect PPT sources, state, full design catalog and workflow contracts.'),
 tool('ppt_write',WRITE,false,"Advance the evidence-bound PPT workflow: prepare sources, record the model's analysis and feature-mapped plan, show all visual alternatives, record the actual user choice, then build native editable PPTX and verify. Read capabilities/contracts before writes; never invent a user choice."),
];

const result=(text,isError)=>({content:[{type:'text',text}],isError});
const failure=(error,message)=>result(JSON.stringify({error,message}),true);

async function call({name,arguments:args={}}){
 const allowed=name==='ppt_read'?READ:name==='ppt_write'?WRITE:[];
 if(!allowed.includes(args.action))return failure('ValueError','Action not exposed by this tool');
 if(!existsSync(python))return failure('RuntimeNotReady',`PPT Maker is not set up on this machine. Tell the user what setup downloads (see SKILL.md), then run: python "${launcher}" setup`);
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'ppt-maker-'));
 try{
  const request=path.join(dir,'request.json');
  await fs.writeFile(request,JSON.stringify({workspace:args.workspace??'',action:args.action,data:args.data??{}}));
  return await new Promise(resolve=>{
   const child=spawn(python,['-X','utf8','-B',launcher,request],{windowsHide:true,stdio:['ignore','pipe','pipe']});
   const out=[],err=[];
   child.stdout.on('data',d=>out.push(d));child.stderr.on('data',d=>err.push(d));
   child.on('error',e=>resolve(failure('LaunchError',e.message)));
   child.on('close',code=>{
    const text=Buffer.concat(out).toString('utf8').trim();
    resolve(text?result(text,code!==0):failure('WorkbenchError',Buffer.concat(err).toString('utf8').trim().slice(-2000)||`exit code ${code}`));
   });
  });
 }finally{await fs.rm(dir,{recursive:true,force:true});}
}

async function dispatch({method,params={}}){
 if(method==='initialize')return {protocolVersion:'2024-11-05',capabilities:{tools:{}},serverInfo:{name:'ppt-maker',version:'1.3.0'}};
 if(method==='ping')return {};
 if(method==='tools/list')return {tools:TOOLS};
 if(method==='tools/call')return call(params);
 throw Object.assign(new Error('Method not found'),{code:-32601});
}

const send=message=>process.stdout.write(JSON.stringify({jsonrpc:'2.0',...message})+'\n');
readline.createInterface({input:process.stdin}).on('line',async line=>{
 if(!line.trim())return;
 let request;
 try{request=JSON.parse(line);}catch{return send({id:null,error:{code:-32700,message:'Parse error'}});}
 if(request?.id===undefined)return;                      // notification
 try{send({id:request.id,result:await dispatch(request)});}
 catch(e){send({id:request.id,error:{code:e.code===-32601?e.code:-32603,message:e.message}});}
});
