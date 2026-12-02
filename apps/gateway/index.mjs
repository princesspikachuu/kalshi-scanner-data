// Future staging gateway. This module is not imported by the live research Worker.
const ROUTES=new Map([
 ['/api/auth/challenge','GET'],['/api/auth/me','GET'],
 ['/api/auth/google','POST'],['/api/auth/logout','POST']
]);
const NAMES=new Set(['__Host-pocket_session','__Host-pocket_csrf','__Host-pocket_login','__Host-pocket_login_csrf']);
const STATIC=new Set(['/','/index.html','/login.mjs','/auth-client.mjs','/login.css','/collection','/collection.html','/collection.mjs','/collection-client.mjs','/collection.css','/research-client.mjs','/report-view.mjs']);STATIC.add('/live-paper');STATIC.add('/live-paper.html');STATIC.add('/live-paper.mjs');STATIC.add('/live-paper-view.mjs');STATIC.add('/paper');STATIC.add('/paper.html');STATIC.add('/paper.mjs');STATIC.add('/paper-client.mjs');STATIC.add('/paper-activity.mjs');STATIC.add('/bet-overlay.mjs');
for(const path of ['/shadow','/shadow.html','/shadow.mjs','/shadow-view.mjs','/scalper-view.mjs','/bots','/bots.html','/bots.mjs','/money.css','/demo-client.mjs','/bot-builder.mjs','/bot-table.mjs','/activity','/activity.html','/activity.mjs','/demo-research.mjs','/order-detail.mjs','/activity-filters.mjs','/live-bots','/live-bots.html','/live-bots.mjs','/live-client.mjs','/live-onboarding.mjs'])STATIC.add(path);
const BASE_HEADERS={'cache-control':'no-store','x-content-type-options':'nosniff','referrer-policy':'no-referrer'};
function problem(status,message){return new Response(JSON.stringify({detail:message}),{status,headers:{...BASE_HEADERS,'content-type':'application/json'}})}
function origin(value){try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password&&u.pathname==='/'&&!u.search&&!u.hash?u.origin:null}catch{return null}}
function cookies(value){return String(value||'').split(';').map(s=>s.trim()).filter(s=>{
 const i=s.indexOf('=');return NAMES.has(s.slice(0,i))&&/^[A-Za-z0-9_-]{32,256}$/.test(s.slice(i+1));
}).join('; ')}
async function boundedBody(stream,max){
 if(!stream)return new Uint8Array();
 const reader=stream.getReader();const parts=[];let length=0;
 try{while(true){const {done,value}=await reader.read();if(done)break;length+=value.length;if(length>max){await reader.cancel();throw new RangeError('body limit')}parts.push(value)}}finally{reader.releaseLock()}
 const body=new Uint8Array(length);let offset=0;for(const part of parts){body.set(part,offset);offset+=part.length}return body;
}
// Only the owner-authenticated API can opt its workspace into this path.
// Keep large snapshots as bytes: reparsing and serializing them here can exceed
// the edge CPU budget even though the API already produced the contract.
function boundedResponse(stream,max,complete,declaredLength=null){
 if(!stream){complete();return null}
 // Cloudflare's native stream enforces BOTH overflow and premature EOF without
 // invoking JavaScript for each chunk. Keep the counted fallback for origins
 // without a length and test runtimes without this Workers-specific primitive.
 if(typeof globalThis.FixedLengthStream==='function'&&/^(?:0|[1-9][0-9]{0,7})$/.test(declaredLength||'')&&Number(declaredLength)<=max){
  const {readable,writable}=new globalThis.FixedLengthStream(Number(declaredLength));
  stream.pipeTo(writable).then(complete,complete);
  return readable;
 }
 const reader=stream.getReader();let length=0;
 return new ReadableStream({
  async pull(controller){
   try{
    const {done,value}=await reader.read();
    if(done){complete();reader.releaseLock();controller.close();return}
    length+=value.byteLength;
    if(length>max)throw new RangeError('body limit');
    controller.enqueue(value.slice());
   }catch(error){complete();controller.error(error);try{await reader.cancel(error)}finally{reader.releaseLock()}}
  },
  async cancel(reason){complete();try{await reader.cancel(reason)}finally{reader.releaseLock()}}
 });
}
function successBody(path,data){
 if(path==='/api/auth/challenge'){
  if(typeof data.client_id!=='string'||!data.client_id||data.client_id.length>2048||
     !/^[A-Za-z0-9_-]{32,256}$/.test(data.nonce)||!/^[A-Za-z0-9_-]{32,256}$/.test(data.csrf_token)||
     !Number.isInteger(data.expires_in)||data.expires_in<1||data.expires_in>300)throw Error('invalid challenge');
  return {client_id:data.client_id,nonce:data.nonce,csrf_token:data.csrf_token,expires_in:data.expires_in};
 }
 if(data.authenticated!==true||typeof data.email!=='string'||data.email.length>320||!data.email.includes('@'))throw Error('invalid identity');
 return {authenticated:true,email:data.email};
}
function researchBody(path,data){
 const detail=/\/results\/[1-9][0-9]*$/.test(path);
 const keys=Object.keys(data).sort().join(',');
 if(data.contract!=='research-history-v1')throw Error('invalid research contract');
 if(detail){
  if(keys!=='contract,result,view'||!['historical','latest'].includes(data.view)||
     (typeof data.result?.id!=='string'||!/^[1-9][0-9]{0,18}$/.test(data.result.id))||!Array.isArray(data.result?.cells)||data.result.cells.length>45)throw Error('invalid result');
 }else if(keys!=='contract,items,next_cursor'||!Array.isArray(data.items)||data.items.length>50||
    data.items.some(item=>typeof item.id!=='string'||!/^[1-9][0-9]{0,18}$/.test(item.id))||
    (data.next_cursor!==null&&!/^[A-Za-z0-9_-]{1,1024}$/.test(data.next_cursor)))throw Error('invalid research page');
 return data; // Nested fields are validated by the API's closed, versioned response models.
}
function collectionBody(data){
 if(data.contract!=='collection-v1')throw Error('invalid collection');
 const keys=Object.keys(data).sort().join(',');
 if('analysis' in data){
  if(keys!=='analysis,contract'||!Array.isArray(data.analysis.categories)||data.analysis.categories.length>7||data.analysis.categories.some(r=>!Number.isSafeInteger(r.saved_days)||!Number.isSafeInteger(r.analyzed_days)||r.analyzed_days>r.saved_days))throw Error('invalid analysis status');
 }else if('worker' in data){
  if(keys!=='contract,worker'||!['online','waiting'].includes(data.worker.state)||data.worker.heartbeat_ttl_seconds!==90||
     (data.worker.last_seen!==null&&(typeof data.worker.last_seen!=='string'||!Number.isFinite(Date.parse(data.worker.last_seen)))))throw Error('invalid worker status');
 }else if('items' in data){
  if(!['contract,items,next_before','contract,group,items,next_before,total'].includes(keys)||
     ('group' in data&&(!['unfinished','finished'].includes(data.group)||!Number.isSafeInteger(data.total)||data.total<0))||
     !Array.isArray(data.items)||data.items.length>50||
     data.items.some(c=>!/^[-a-f0-9]{36}$/.test(c.id)||!['queued','running','succeeded','cancelled','failed'].includes(c.status))||
     (data.next_before!==null&&!/^[-a-f0-9]{36}$/.test(data.next_before)))throw Error('invalid campaign list');
 }else if(data.refresh){
  if(keys!=='contract,refresh'||typeof data.refresh.enabled!=='boolean'||![3600,86400].includes(data.refresh.interval_seconds))throw Error('invalid refresh');
 }else{
  if(!['campaign,contract','campaign,contract,next_after,sections'].includes(keys)||typeof data.campaign?.id!=='string'||
     !['queued','running','succeeded','cancelled','failed'].includes(data.campaign.status))throw Error('invalid campaign');
  if('sections' in data&&(!Array.isArray(data.sections)||data.sections.length>50||
     (data.next_after!==null&&!/^\d{4}-\d{2}-\d{2}$/.test(data.next_after))))throw Error('invalid sections');
 }
 return data;
}
function demoBody(data,path){
 const researchFolder=/^\/api\/demo\/shadow\/research-folder\/(?:favorites|favorites_statistics)$/.test(path);
 if(data.contract!=='demo-v1'||(data.environment&&data.environment!=='demo')||
    (data.items&&(!Array.isArray(data.items)||data.items.length>500)))throw Error('Invalid demo contract');
 if(researchFolder){
  // Research-folder uses a bot-id keyed map; the ordinary workspace uses an
  // array. Only accept the map on these two explicitly allowlisted GET routes.
  if(!data.bots||typeof data.bots!=='object'||Array.isArray(data.bots)||
     Object.keys(data.bots).length>800||
     Object.entries(data.bots).some(([id,info])=>
       !/^[a-z0-9_]{1,40}$/.test(id)||!info||typeof info!=='object'||Array.isArray(info)||
       Object.entries(info).some(([key,value])=>
         !['entry_timing','calibration'].includes(key)||!Array.isArray(value))))throw Error('Invalid demo contract');
 }else{
  const maxBots=path==='/api/demo/shadow/workspace'?800:100;
  if(data.bots&&(!Array.isArray(data.bots)||data.bots.length>maxBots))throw Error('Invalid demo contract');
 }
 return data;
}
function liveBotsBody(data){if(data.contract!=='live-bots-v2'||data.environment!=='live'||typeof data.execution_enabled!=='boolean'||(data.execution_enabled&&data.worker_mode?.mode!=='live')||(data.bots&&(!Array.isArray(data.bots)||data.bots.length>100||data.bots.some(b=>!['paused','running'].includes(b.desired)))))throw Error('Invalid live workspace');return data;}
function paperBody(data){if(data.contract!=='paper-v1'||data.live_trading_enabled!==false)throw Error('invalid paper workspace');if(data.runs&&(!Array.isArray(data.runs)||data.runs.length>20))throw Error('invalid paper runs');return data;}
function responseCookies(headers){
 const values=typeof headers.getSetCookie==='function'?headers.getSetCookie():headers.getAll('Set-Cookie');
 return values.filter(value=>{
  const name=value.slice(0,value.indexOf('='));if(!NAMES.has(name))return false;
  if(/;\s*domain\s*=/i.test(value)||!/;\s*secure(?:;|$)/i.test(value)||!/;\s*path=\/(?:;|$)/i.test(value)||!/;\s*samesite=strict(?:;|$)/i.test(value)||
     (name!=='__Host-pocket_csrf'&&!/;\s*httponly(?:;|$)/i.test(value)))throw Error('invalid cookie');
  return true;
 });
}
export async function proxyAuth(request,env,{fetcher=fetch,timeoutMs=8000}={}){
 const url=new URL(request.url);
 const demo=/^\/api\/demo\/(?:shadow\/(?:workspace|restarts|portfolio-snapshot|events|research-folder\/(?:favorites|favorites_statistics)|research\/[a-z0-9_]{1,40}|sessions(?:\/[a-f0-9-]{36})?|funds|bulk|folders\/(?:convexity|complete_set|sequential|sequential_flexible|sequential_adaptive|favorites|volatility_scalper|scalper_fixed|scalper_grid|scalper_momentum|scalper_dislocation|market_maker|maker_competitive)\/reset|bots\/[a-z0-9_]{1,40})|workspace|activity|orders|chart|research|performance|legacy|virtual-funds|bots|bulk|policy|connection|paper-connection|refresh|reset(?:\/undo)?|restore\/[a-f0-9-]{36}|bots\/[a-f0-9-]{36}\/(?:control|configure))$/.test(url.pathname);
 const liveBots=/^\/api\/live\/(?:workspace|budget|connection|onboarding|preflight|pilot|pause|return-demo|bots\/[a-f0-9-]{36}\/sizing)$/.test(url.pathname);
 const research=/^\/api\/research\/(?:datasets|results(?:\/[1-9][0-9]{0,18}(?:\/(?:datasets|coverage))?)?)$/.test(url.pathname);
 const uuid='[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}';
 const category='(?:btc|eth|crypto|weather|weather_daily|sports)';
 const campaignGet=new RegExp('^/api/collection/campaigns/'+uuid+'$').test(url.pathname);
 const workerStatus=url.pathname==='/api/collection/status';
 const analysisStatus=url.pathname==='/api/collection/analysis';
 const paperDetail=new RegExp('^/api/paper/replays/'+uuid+'$').test(url.pathname);
 const liveList=url.pathname==='/api/paper/live';
 const liveDetail=new RegExp('^/api/paper/live/'+uuid+'$').test(url.pathname);
 const liveEvents=new RegExp('^/api/paper/live/'+uuid+'/events$').test(url.pathname);
 const liveStop=new RegExp('^/api/paper/live/'+uuid+'/stop$').test(url.pathname);
 const paper=liveList||liveDetail||liveEvents||liveStop||/^\/api\/paper\/(?:workspace|strategies|replays)$/.test(url.pathname)||paperDetail||new RegExp('^/api/paper/replays/'+uuid+'/cancel$').test(url.pathname);
 const collection=workerStatus||analysisStatus||url.pathname==='/api/collection/campaigns'||campaignGet||
  new RegExp('^/api/collection/campaigns/'+uuid+'/(?:pause|resume|remove)$').test(url.pathname)||
  new RegExp('^/api/collection/refresh/'+category+'$').test(url.pathname);
 const campaignList=url.pathname==='/api/collection/campaigns'&&request.method==='GET';
 const shadowSession=/^\/api\/demo\/shadow\/sessions\/[a-f0-9-]{36}$/.test(url.pathname);
 const shadowResearch=/^\/api\/demo\/shadow\/(?:research\/[a-z0-9_]{1,40}|research-folder\/(?:favorites|favorites_statistics))$/.test(url.pathname);
 const method=(shadowSession||shadowResearch)?'GET':liveBots?(url.pathname==='/api/live/workspace'?'GET':'POST'):demo?(['/api/demo/shadow/workspace','/api/demo/shadow/restarts','/api/demo/shadow/portfolio-snapshot','/api/demo/shadow/events','/api/demo/shadow/sessions','/api/demo/workspace','/api/demo/activity','/api/demo/orders','/api/demo/chart','/api/demo/research','/api/demo/performance','/api/demo/legacy'].includes(url.pathname)?'GET':'POST'):collection?((campaignGet||campaignList||workerStatus||analysisStatus)?'GET':url.pathname.includes('/refresh/')&&request.method==='GET'?'GET':'POST'):paper?((url.pathname.endsWith('/workspace')||paperDetail||liveDetail||liveEvents||(liveList&&request.method==='GET'))?'GET':'POST'):research?'GET':ROUTES.get(url.pathname);
 if(!method)return problem(404,'Not found');
 if(liveBots&&url.search)return problem(422,'Invalid filters');
 if(demo&&url.search){const query=[...url.searchParams];if(url.search.length>1024||new Set(query.map(([k])=>k)).size!==query.length||query.some(([k,v])=>![...['period','before','bot','ticker','kind','asset','start','end','version'],...(url.pathname==='/api/demo/performance'?['group','timezone']:[]),...(url.pathname==='/api/demo/orders'?['client_id','completed']:[])].includes(k)||v.length>256))return problem(422,'Invalid filters')}
 if(paper&&url.search){const entries=[...url.searchParams];if(!liveEvents||entries.length!==1||entries[0][0]!=='before'||!/^\d{1,12}$/.test(entries[0][1]))return problem(422,'Invalid request')}
 if(request.method!==method){const r=problem(405,'Method not allowed');r.headers.set('allow',method);return r}
 if(collection){
  const entries=[...url.searchParams];
  if(campaignList){
   if(url.search.length>180||new Set(entries.map(([k])=>k)).size!==entries.length||
      entries.some(([k])=>!['asset','before','limit','group'].includes(k))||
      (url.searchParams.has('group')&&!['unfinished','finished'].includes(url.searchParams.get('group')))||
      !new RegExp('^(?:'+category+'|all)$').test(url.searchParams.get('asset')||'')||
      (url.searchParams.has('before')&&!new RegExp('^'+uuid+'$').test(url.searchParams.get('before')))||
      (url.searchParams.has('limit')&&!/^(?:[1-9]|[1-4][0-9]|50)$/.test(url.searchParams.get('limit'))))return problem(400,'Invalid collection query');
  }else if(url.search.length>64||entries.length>(campaignGet?1:0)||entries.some(([k,v])=>k!=='after'||!/^\d{4}-\d{2}-\d{2}$/.test(v)))return problem(400,'Invalid collection query');
 }else if(research){
  const detail=/\/results\/[1-9][0-9]*$/.test(url.pathname);
  const allowed=new Set(detail?['stream','view']:['stream','cursor','limit']);
  const params=[...url.searchParams];
  if(url.search.length>2048||params.some(([k])=>!allowed.has(k))||new Set(params.map(([k])=>k)).size!==params.length||
     !/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(url.searchParams.get('stream')||'')||
     (detail&&!['historical','latest'].includes(url.searchParams.get('view')))||
     (url.searchParams.has('limit')&&!/^(?:[1-9]|[1-4][0-9]|50)$/.test(url.searchParams.get('limit')))||
     (url.searchParams.has('cursor')&&!/^[A-Za-z0-9_-]{1,1024}$/.test(url.searchParams.get('cursor'))))return problem(400,'Invalid research query');
 }else if(url.search&&!liveEvents&&!demo)return problem(400,'Query parameters are not accepted');
 const app=origin(env.APP_ORIGIN),api=origin(env.API_ORIGIN);
 if(!app||!api||app===api||typeof env.API_PROXY_SECRET!=='string'||env.API_PROXY_SECRET.length<32)return problem(503,'Sign-in connection is not configured');
 if(url.origin!==app||request.headers.get('sec-fetch-site')==='cross-site')return problem(403,'Request rejected');
 const supplied=request.headers.get('origin');
 if((method==='POST'&&supplied!==app)||(supplied!==null&&supplied!==app))return problem(403,'Request rejected');
 const headers=new Headers({'accept':'application/json','x-pocket-proxy':env.API_PROXY_SECRET});
 for(const name of ['origin','content-type','x-csrf-token','sec-fetch-site']){
  const value=request.headers.get(name);if(value!==null)headers.set(name,value);
 }
 const filtered=cookies(request.headers.get('cookie'));if(filtered)headers.set('cookie',filtered);
 let body;
 if(method==='POST'){
  if(!/^application\/json(?:\s*;|$)/i.test(headers.get('content-type')||''))return problem(415,'JSON required');
  if(Number(request.headers.get('content-length'))>20480)return problem(413,'Request too large');
  try{body=await boundedBody(request.body,20480)}catch{return problem(413,'Request too large')}
 }
 const readOnlySetup=demo&&['/api/demo/connection','/api/demo/paper-connection'].includes(url.pathname)||liveBots&&['/api/live/connection','/api/live/preflight','/api/live/onboarding'].includes(url.pathname);
 const shadowWorkspace=method==='GET'&&url.pathname==='/api/demo/shadow/workspace';
 const favoritesResearch=method==='GET'&&url.pathname==='/api/demo/shadow/research-folder/favorites';
 // The dashboard envelope is already compressed at the API. Request identity
 // HTTP transport so the edge need not decompress/recompress it a second time.
 if(shadowWorkspace||favoritesResearch)headers.set('accept-encoding','identity');
 if((shadowWorkspace||favoritesResearch)&&request.headers.get('x-pocket-workspace-encoding')==='gzip-base64-v1')headers.set('x-pocket-workspace-encoding','gzip-base64-v1');
 let streaming=false;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),shadowWorkspace?Math.max(timeoutMs,45000):readOnlySetup?Math.max(timeoutMs,30000):timeoutMs);
 try{
  const upstream=await fetcher(api+url.pathname.slice(4)+url.search,{method,headers,body,redirect:'manual',signal:controller.signal,cache:'no-store'});
  if(upstream.status>=300&&upstream.status<400)return problem(502,'Sign-in connection unavailable');
  const outgoing=new Headers(BASE_HEADERS);
  const setCookies=(research||collection||paper||demo||liveBots)?[]:responseCookies(upstream.headers);
  let response;
  if(!upstream.ok){
   const messages={400:'Invalid request',401:'Sign in required',403:'Request rejected',413:'Request too large',415:'JSON required',422:'Invalid sign-in request',429:'Too many requests. Try again shortly.',503:'Sign-in connection unavailable'};
   if(research||collection||paper||demo||liveBots){messages[404]='Result not found';messages[409]='Request conflicts with an existing collection';messages[422]='Invalid request'}
   const status=Object.hasOwn(messages,upstream.status)?upstream.status:502;
   let message=messages[status]||'Connection unavailable';
   if(demo||liveBots){try{const detail=JSON.parse(new TextDecoder().decode(await boundedBody(upstream.body,2048))).detail;if(typeof detail==='string'&&detail.length<=240)message=detail}catch{}}
   response=problem(status,message);
   if(status===429)response.headers.set('retry-after','60');
   await upstream.body?.cancel();
  }else if(url.pathname==='/api/auth/logout'&&upstream.status===204){
   response=new Response(null,{status:204,headers:outgoing});
  }else{
   if(url.pathname==='/api/auth/logout')throw Error('invalid logout response');
   if(upstream.status!==200||!/^application\/json(?:\s*;|$)/i.test(upstream.headers.get('content-type')||''))throw Error('invalid response');
   if(favoritesResearch&&upstream.headers.get('x-pocket-favorites-research-contract')==='demo-v1'){
    const limit=2097152;
    const length=upstream.headers.get('x-pocket-dashboard-wire-bytes')||upstream.headers.get('content-length');
    if(Number(length)>limit){await upstream.body?.cancel();throw new RangeError('body limit')}
    const streamHeaders={...BASE_HEADERS,'content-type':'application/json','cache-control':'no-store, no-transform'};
    if(upstream.headers.get('x-pocket-workspace-encoding')==='gzip-base64-v1')streamHeaders['x-pocket-workspace-encoding']='gzip-base64-v1';
    const digest=upstream.headers.get('x-pocket-workspace-sha256'),bytes=upstream.headers.get('x-pocket-workspace-bytes');
    if(/^[a-f0-9]{64}$/.test(digest||'')&&/^[0-9]{1,8}$/.test(bytes||'')){
     streamHeaders['x-pocket-workspace-sha256']=digest;streamHeaders['x-pocket-workspace-bytes']=bytes;
    }
    streaming=true;
    return new Response(boundedResponse(upstream.body,limit,()=>clearTimeout(timer),length),
     {status:200,headers:streamHeaders,encodeBody:'manual'});
   }
   if(shadowWorkspace&&upstream.headers.get('x-pocket-workspace-contract')==='demo-v1'){
    const length=upstream.headers.get('x-pocket-dashboard-wire-bytes')||upstream.headers.get('content-length');
    if(Number(length)>8388608){await upstream.body?.cancel();throw new RangeError('body limit')}
    const streamHeaders={...BASE_HEADERS,'content-type':'application/json','cache-control':'no-store, no-transform'};
    if(upstream.headers.get('x-pocket-workspace-encoding')==='gzip-base64-v1')streamHeaders['x-pocket-workspace-encoding']='gzip-base64-v1';
    const digest=upstream.headers.get('x-pocket-workspace-sha256'),bytes=upstream.headers.get('x-pocket-workspace-bytes');
    if(/^[a-f0-9]{64}$/.test(digest||'')&&/^[0-9]{1,8}$/.test(bytes||'')){
     streamHeaders['x-pocket-workspace-sha256']=digest;streamHeaders['x-pocket-workspace-bytes']=bytes;
    }
    streaming=true;
    return new Response(boundedResponse(upstream.body,8388608,()=>clearTimeout(timer),length),
     {status:200,headers:streamHeaders,encodeBody:'manual'});
   }
   const text=new TextDecoder().decode(await boundedBody(upstream.body,shadowWorkspace?8388608:(demo||liveBots)?2097152:(research||collection||paper)?262144:32768));
   // Validate once, but avoid a second JSON serialization for pass-through
   // contracts. Large Demo responses may otherwise exhaust the 10ms Free CPU
   // allowance even when the authenticated API has already produced the bytes.
   const parsed=JSON.parse(text);
   if(liveBots)liveBotsBody(parsed);
   else if(demo)demoBody(parsed,url.pathname);
   else if(paper)paperBody(parsed);
   else if(collection)collectionBody(parsed);
   else if(research)researchBody(url.pathname,parsed);
   const payload=(liveBots||demo||paper||collection||research)?text:JSON.stringify(successBody(url.pathname,parsed));
   response=new Response(payload,{status:200,headers:{...BASE_HEADERS,'content-type':'application/json'}});
  }
  for(const value of setCookies)response.headers.append('set-cookie',value);
  return response;
 }catch(error){return problem(controller.signal.aborted?504:502,demo?(controller.signal.aborted?'Demo data request timed out. Please retry.':error instanceof RangeError?'Demo data exceeds the dashboard response limit.':'Unable to load Demo data. Please retry.'):'Sign-in connection unavailable')}
 finally{if(!streaming)clearTimeout(timer)}
}
export default {
 async fetch(request,env){
  const url=new URL(request.url);
  if(url.pathname.startsWith('/api/'))return proxyAuth(request,env);
  if(!STATIC.has(url.pathname)||!['GET','HEAD'].includes(request.method))return problem(404,'Not found');
  const app=origin(env.APP_ORIGIN);if(app&&url.origin!==app)return problem(403,'Request rejected');
  if(!env.ASSETS)return problem(503,'Preview assets unavailable');
  if(url.pathname==='/live-paper')return Response.redirect(url.origin+'/bots',302);
  const asset=await env.ASSETS.fetch(request);
  const response=new Response(asset.body,asset);
  for(const [name,value] of Object.entries(BASE_HEADERS))response.headers.set(name,value);
  response.headers.set('content-security-policy',"default-src 'none'; script-src 'self' https://accounts.google.com/gsi/client; style-src 'self' https://accounts.google.com/gsi/style; connect-src 'self' https://accounts.google.com/gsi/; frame-src https://accounts.google.com/gsi/; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'");
  response.headers.set('cross-origin-opener-policy','same-origin-allow-popups');
  response.headers.set('x-frame-options','DENY');
  response.headers.set('permissions-policy','camera=(), microphone=(), geolocation=()');
  return response;
 }
};
