const API = "https://api.github.com/repos/APU2027/apu-mapa-agrofit/contents/data/mensagem.json";
const PAGE = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>APU PREDICT - Mensagens</title><style>
*{box-sizing:border-box}body{background:#090b0d;color:#fff;font:16px system-ui,sans-serif;margin:0;padding:24px}main{max-width:480px;margin:auto;background:#14181c;border:1px solid #343c42;border-radius:16px;padding:24px}h1{color:#39ff14;font-size:24px;margin:0}h2{color:#ffe900;font-size:17px}label{display:block;margin:16px 0 6px}input,textarea,select,button{font:inherit;width:100%;padding:12px;border:1px solid #4b545a;border-radius:8px;background:#090b0d;color:white}button{margin-top:20px;background:#39ff14;color:#000;font-weight:bold;border:none}small{color:#b6bdc2}textarea{resize:vertical}
</style><main><h1>APU PREDICT 1.0</h1><h2>CENTRAL DE MENSAGENS</h2><form method="post" action="/enviar"><label>Remetente</label><input name="sender" maxlength="24" value="NILTON"><label>Mensagem (até 120 caracteres)</label><textarea name="message" maxlength="120" rows="4"></textarea><label>Prioridade</label><select name="priority"><option value="0">Normal</option><option value="1">Importante</option><option value="2">Urgente</option></select><label>Ação</label><select name="action"><option value="send">Enviar mensagem</option><option value="clear">Apagar mensagem</option></select><label>Código de acesso</label><input type="password" name="access" required maxlength="128" autocomplete="current-password"><button>CONFIRMAR</button></form><p><small>Recados são públicos no GitHub. Não envie dados pessoais ou confidenciais. Publicação não confirma leitura no aparelho.</small></p></main></html>`;
const headers={"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"};
const page=(status,message)=>new Response('<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>APU PREDICT</title><p>'+message+'</p><a href="/">Voltar à central</a></html>',{status,headers});
async function equal(a,b){const enc=new TextEncoder();const x=new Uint8Array(await crypto.subtle.digest("SHA-256",enc.encode(a)));const y=new Uint8Array(await crypto.subtle.digest("SHA-256",enc.encode(b)));let diff=0;for(let i=0;i<x.length;i++)diff|=x[i]^y[i];return diff===0}
function clean(value,max){const s=value.normalize("NFC").trim();if(!s||Array.from(s).length>max||!/^[ -~ÀÁÃÇÉÊÍÓÔÕÚàáãçéêíóôõú]+$/u.test(s))throw Error("invalid");return s}
function encodeJson(o){const text=JSON.stringify(o).replace(/[^\x00-\x7F]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"))+"\n";return btoa(text)}
async function smallBody(req){const reader=req.body?.getReader();if(!reader)throw Error("body");let total=0;const decoder=new TextDecoder("utf-8",{fatal:true});let result="";try{while(true){const {done,value}=await reader.read();if(done)break;total+=value.length;if(total>4096){await reader.cancel();throw Error("size")}result+=decoder.decode(value,{stream:true})}return result+decoder.decode()}finally{reader.releaseLock()}}
export default {async fetch(req,env){
 const url=new URL(req.url);
 if(req.method==="GET"&&url.pathname==="/")return new Response(PAGE,{headers});
 if(req.method!=="POST"||url.pathname!=="/enviar")return page(404,"Página não encontrada.");
 if(!env.GITHUB_TOKEN||!env.APU_ACCESS_CODE||env.APU_ACCESS_CODE.length<16||!env.APU_LIMIT)return page(503,"Central ainda não configurada.");
 if(req.headers.get("origin")!==url.origin||!req.headers.get("content-type")?.startsWith("application/x-www-form-urlencoded"))return page(403,"Solicitação recusada.");
 const ip=req.headers.get("CF-Connecting-IP")||"unknown";
 try{if(!(await env.APU_LIMIT.limit({key:ip})).success)return page(429,"Muitas tentativas. Aguarde um minuto.");}catch{return page(503,"Proteção indisponível.");}
 let form;try{form=new URLSearchParams(await smallBody(req))}catch{return page(400,"Formulário inválido.")}
 if(!(await equal(form.get("access")||"",env.APU_ACCESS_CODE)))return page(403,"Código de acesso incorreto.");
 let active,sender,message,priority;
 try{const action=form.get("action");if(action!=="send"&&action!=="clear")throw Error();active=action==="send";sender=active?clean(form.get("sender")||"",24):"";message=active?clean(form.get("message")||"",120):"";const p=form.get("priority");if(active&&!["0","1","2"].includes(p))throw Error();priority=active?Number(p):0;}catch{return page(400,"Verifique o remetente, a prioridade e o texto (sem emoji ou quebras de linha).")}
 const gh={Authorization:"Bearer "+env.GITHUB_TOKEN,Accept:"application/vnd.github+json","User-Agent":"APU-PREDICT","X-GitHub-Api-Version":"2022-11-28"};
 try{for(let attempt=0;attempt<3;attempt++){
  const r=await fetch(API+"?ref=main",{headers:gh,redirect:"error"});if(!r.ok)return page(502,"Não foi possível consultar o GitHub.");
  const old=await r.json();const previous=JSON.parse(atob(old.content.replace(/\s/g,"")));if(previous.schema!==1||!Number.isSafeInteger(previous.id)||previous.id<0)return page(502,"Formato de mensagem incompatível.");
  const data={schema:1,id:Math.max(Date.now(),previous.id+1),stamp:Math.floor(Date.now()/1000),active,sender,message,priority};
  const wr=await fetch(API,{method:"PUT",headers:{...gh,"Content-Type":"application/json"},redirect:"error",body:JSON.stringify({message:"Atualiza recado APU via central web",content:encodeJson(data),sha:old.sha,branch:"main"})});
  if(wr.ok)return page(200,active?"Mensagem publicada no GitHub. A recepção pelo ESP32 ainda não foi confirmada.":"Recado apagado no GitHub.");
  if(wr.status!==409)return page(502,"Publicação não confirmada.");
 }return page(409,"Outro envio ocorreu ao mesmo tempo. Tente novamente.");}catch{return page(502,"Serviço temporariamente indisponível.");}
}};
