// Read the pinned make-slide tokens; alpha colors are composited only where
// Office requires an opaque semantic color. Decorative CSS keeps its alpha.
export function sourceTheme(raw){
 const root=raw.match(/:root\s*\{([\s\S]*?)\}/)?.[1]||'';
 const tokens=Object.fromEntries([...root.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)].map(m=>[m[1],m[2].trim()]));
 const resolve=(v,depth=0)=>depth>12?v:String(v).replace(/var\(--([\w-]+)(?:,\s*([^()]+))?\)/g,(_,k,f)=>resolve(tokens[k]||f||'',depth+1));
 const rgb=v=>{v=resolve(v).trim();if(/^#[0-9a-f]{3,8}$/i.test(v)){let h=v.slice(1);if(h.length<=4)h=h.split('').map(c=>c+c).join('');return [0,2,4].map(i=>parseInt(h.slice(i,i+2),16)).concat(h.length===8?parseInt(h.slice(6),16)/255:1);}const m=v.match(/^rgba?\(([^)]+)\)$/);if(m){const n=m[1].split(/[,\s/]+/).filter(Boolean).map(Number);return [...n.slice(0,3),n[3]??1];}throw Error('Unsupported source theme color: '+v);};
 const hex=(v,base='#ffffff')=>{const c=rgb(v),b=rgb(base);return '#'+c.slice(0,3).map((n,i)=>Math.round(n*c[3]+b[i]*(1-c[3])).toString(16).padStart(2,'0')).join('');};
 const bg=hex(tokens.bg||tokens['bg-base']||tokens['grad-start']||'#ffffff');
 const vars={bg,fg:hex(tokens.text||tokens['text-primary']||'#222222',bg),accent:hex(tokens.accent||tokens['accent-primary']||'#3264d8',bg),panel:hex(tokens.surface||tokens['bg-surface']||tokens['bg-secondary']||'#f1f4f8',bg)};
 vars.muted=hex(tokens['text-secondary']||tokens['text-muted']||vars.fg,bg);vars.panelStrong=vars.panel;
 const secondary=tokens['accent-gold']||tokens['accent-secondary']||tokens['accent-light'];if(secondary)vars.accent2=hex(secondary,bg);
 // Preserve the source font family intent without adding remote font requests.
 const font=(v,fallback)=>resolve(v||fallback).replaceAll("'",'"');
 vars.bodyFont=font(tokens['font-body']||tokens['font-serif']||tokens['font-ui'],'"Noto Sans KR","Malgun Gothic",sans-serif');
 vars.titleFont=font(tokens['font-heading']||tokens['font-display']||tokens['font-title'],vars.bodyFont);
 vars.labelFont=font(tokens['font-code']||tokens['font-mono'],'"Consolas",monospace');vars.accentFont=vars.titleFont;
 const gradient=raw.match(/background(?:-image)?\s*:\s*(linear-gradient\([^;]+);/)?.[1];
 const background=tokens['grad-start']?resolve(gradient||'linear-gradient(135deg,var(--grad-start),var(--grad-mid),var(--grad-end))'):null;
 return {tokens,vars,background};
}
