'use strict';
const $=id=>document.getElementById(id);
const token=location.hash.slice(1)||sessionStorage.getItem('nova-session')||'';
if(location.hash){sessionStorage.setItem('nova-session',token);history.replaceState(null,'',location.pathname);}
const words={
en:{new:'New chat',workspace:'WORKSPACE',chat:'Chat',voice:'Voice mode',watch:'Watchlist',recent:'RECENT CHATS',local:'Local workspace',private:'Private on this device',tools:'Tools',speak:'Speak',wake:'Hands-free',stop:'Stop mic',voicePrivate:'LOCAL VOICE · PRIVATE',latest:'LATEST REPLY',context:'Context',sources:'SOURCES',preferences:'VOICE SETTINGS',speakReplies:'Speak replies',animate:'Animate waveform',alerts:'Check price alerts',monitor:'Monitor price alerts',activity:'ACTIVITY',settings:'Settings',settingsHint:'API keys remain on your computer.',provider:'AI provider',model:'Model',testAI:'Test AI connection',testMarket:'Test market connection',city:'Default city',voiceSetup:'Set up offline voice',save:'Save',welcome:'What can I help you with?',intro:'Your desktop, connected to the information you need. Ask in English or Spanish.',placeholder:'Ask NovaDesk anything…',voicePlaceholder:'Or type your request…',idle:'At your service.',idleDetail:'Microphone off. Press Speak, or enable hands-free.',listening:'I’m listening.',listeningDetail:'Microphone is active locally.',working:'One moment…',workingDetail:'Working on your request.',speaking:'NovaDesk is speaking.',speakingDetail:'Local voice playback · microphone off.',micOff:'Microphone off',sourceEmpty:'Sources will appear here.',you:'You',none:'No recent activity.',ready:'Local skills ready'},
es:{new:'Nuevo chat',workspace:'ESPACIO DE TRABAJO',chat:'Chat',voice:'Modo de voz',watch:'Seguimiento',recent:'CHATS RECIENTES',local:'Espacio local',private:'Privado en este equipo',tools:'Herramientas',speak:'Hablar',wake:'Manos libres',stop:'Detener micrófono',voicePrivate:'VOZ LOCAL · PRIVADA',latest:'ÚLTIMA RESPUESTA',context:'Contexto',sources:'FUENTES',preferences:'AJUSTES DE VOZ',speakReplies:'Leer respuestas',animate:'Animar onda',alerts:'Comprobar alertas',monitor:'Vigilar alertas',activity:'ACTIVIDAD',settings:'Ajustes',settingsHint:'Tus claves se guardan en este equipo.',provider:'Proveedor IA',model:'Modelo',testAI:'Probar conexión IA',testMarket:'Probar conexión de mercado',city:'Ciudad predeterminada',voiceSetup:'Configurar voz offline',save:'Guardar',welcome:'¿En qué puedo ayudarte?',intro:'Tu escritorio, conectado a la información que necesitas. Pregunta en inglés o español.',placeholder:'Pregunta a NovaDesk…',voicePlaceholder:'O escribe tu solicitud…',idle:'A tu servicio.',idleDetail:'Micrófono apagado. Pulsa Hablar o Manos libres.',listening:'Te escucho.',listeningDetail:'Micrófono activo localmente.',working:'Un momento…',workingDetail:'Procesando tu solicitud.',speaking:'NovaDesk está hablando.',speakingDetail:'Voz local · micrófono apagado.',micOff:'Micrófono apagado',sourceEmpty:'Las fuentes aparecerán aquí.',you:'Tú',none:'Sin actividad reciente.',ready:'Habilidades locales listas'}
};
const quicks={en:[['Weather in Madrid','Current forecast'],['News about financial markets','Live public headlines'],['Device status','Read-only system info'],['Open browser','Launch desktop app']],es:[['Clima en Madrid','Pronóstico actual'],['Noticias sobre los mercados','Titulares públicos'],['Estado del sistema','Información local'],['Abre navegador','Abrir una aplicación']]};
let state=null,mode='chat',locale='en',sig='',settingsSnap=null,toastTimer,monitorTimer,closed=false,lastLang='',lastState='';
function el(tag,className,text){const n=document.createElement(tag);if(className)n.className=className;if(text!==undefined)n.textContent=text;return n;}
function tr(key){return words[locale][key]||key}
async function api(path,data){
 const o={headers:{'X-Nova-Session':token,'Content-Type':'application/json'},cache:'no-store'};
 if(data!==undefined){o.method='POST';o.body=JSON.stringify(data)}
 const res=await fetch(path,o);let json;try{json=await res.json()}catch{throw new Error('Local connection unavailable.')}
 if(!res.ok)throw new Error(json.error||'Request unavailable');return json;
}
function toast(text){$('toast').textContent=text;$('toast').classList.remove('hidden');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.add('hidden'),4200)}
async function action(path,data={}){try{const r=await api(path,data);await refresh();return r}catch(e){toast(e.message);return null}}
function setMode(next){mode=next;document.querySelectorAll('[data-mode]').forEach(x=>x.classList.toggle('active',x.dataset.mode===next));$('chat-page').classList.toggle('hidden',next!=='chat');$('voice-page').classList.toggle('hidden',next!=='voice');if(next==='chat')$('draft').focus();}
function translate(next){
 locale=next==='es'?'es':'en';document.documentElement.lang=locale;
 document.querySelectorAll('[data-i]').forEach(n=>{n.textContent=tr(n.dataset.i)});
 $('draft').placeholder=tr('placeholder');$('voice-draft').placeholder=tr('voicePlaceholder');
 $('lang').value=locale;lastLang=locale;
}
function renderMessages(s){
 const area=$('messages'),signature=JSON.stringify([s.active,s.messages,locale]);if(sig===signature)return;
 sig=signature;area.replaceChildren();
 if(s.messages.length===1){
  const welcome=el('div','welcome');welcome.append(el('span','eyebrow','✦   NOVADESK / PARROT'));welcome.append(el('h1','',tr('welcome')));welcome.append(el('p','',tr('intro')));
  const grid=el('div','quick-grid');for(const [q,label] of quicks[locale]){const b=el('button','quick',q);b.append(el('small','',label));b.onclick=()=>send(q);grid.append(b)}welcome.append(grid);area.append(welcome);return;
 }
 for(const m of s.messages){const box=el('article','message '+m.role),label=el('span','message-label',m.role==='user'?tr('you').toUpperCase():'NOVADESK'),body=el('div','message-text',m.text);box.append(label,body);area.append(box)}
 area.scrollTop=area.scrollHeight;
}
function render(s){
 state=s;if(s.lang!==lastLang)translate(s.lang);
 const list=$('sessions');const summary=JSON.stringify([s.sessions,s.active]);if(list.dataset.summary!==summary){list.dataset.summary=summary;list.replaceChildren();for(const x of s.sessions){const b=el('button','session'+(x.id===s.active?' active':''),x.title==='New conversation'&&locale==='es'?'Nueva conversación':x.title);b.onclick=()=>action('/api/select',{id:x.id});list.append(b)}}
 const selected=s.sessions.find(x=>x.id===s.active);$('chat-title').textContent=selected?.title||'NovaDesk';
 renderMessages(s);
 const sourceKey=JSON.stringify([s.sources,locale]);if($('sources').dataset.key!==sourceKey){$('sources').dataset.key=sourceKey;$('sources').replaceChildren();if(!s.sources.length)$('sources').append(el('div','empty',tr('sourceEmpty')));s.sources.forEach((src,i)=>{const b=el('button','source',src.title);b.append(el('small','',src.label));b.onclick=()=>action('/api/source',{index:i});$('sources').append(b)})}
 const activityKey=JSON.stringify(s.activity);if($('activity').dataset.key!==activityKey){$('activity').dataset.key=activityKey;$('activity').replaceChildren();if(!s.activity.length)$('activity').append(el('div','empty',tr('none')));for(const item of s.activity){const n=el('div');n.append(el('time','',item.time),document.createTextNode(item.text));$('activity').append(n)}$('activity').scrollTop=$('activity').scrollHeight}
 $('provider-badge').textContent=s.provider==='None'?'LOCAL SKILLS':s.provider.toUpperCase();$('speech').checked=s.speech;
 $('wake').textContent=s.wake?tr('wake')+' ✓':tr('wake');$('wake').classList.toggle('primary',s.wake);$('voice-mic').disabled=s.mode==='listening'||s.mode==='working'||s.mode==='speaking';$('chat-mic').disabled=$('voice-mic').disabled;
 $('voice-state').textContent=tr(s.mode);$('voice-detail').textContent=tr(s.mode+'Detail');
 $('chat-status').textContent=s.mode==='idle'?tr('micOff')+' · '+tr('ready'):tr(s.mode);
 $('voice-latest').textContent=(s.messages.filter(x=>x.role==='assistant').at(-1)?.text||'').slice(0,500);
 const wave=$('wave');wave.className='wave '+s.mode+(!$('animate').checked?' still':'');
 const level=Math.min(1,Math.max(0,(s.level||0)*16));Array.from(wave.children).forEach((bar,i)=>{let base=[27,48,69,48,27][i];let h=s.mode==='listening'?base+level*(i%2?55:35):base;bar.style.setProperty('--height',Math.round(h)+'px')});
 $('send').disabled=s.mode==='working'||s.mode==='speaking';$('voice-send').disabled=$('send').disabled;
}
async function refresh(){if(closed)return;try{render(await api('/api/state'))}catch(e){if(lastState!=='error'){toast('Local service unavailable.');lastState='error'}}}
async function send(text){text=(text||'').trim();if(!text)return;const r=await action('/api/chat',{text});if(r){$('draft').value='';$('voice-draft').value=''}}
function keySend(input){input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send(input.value)}})}
keySend($('draft'));keySend($('voice-draft'));$('send').onclick=()=>send($('draft').value);$('voice-send').onclick=()=>send($('voice-draft').value);
document.querySelectorAll('[data-mode]').forEach(n=>n.onclick=()=>setMode(n.dataset.mode));
$('new').onclick=async()=>{if(await action('/api/new'))setMode('chat')};
$('watch').onclick=()=>send('watchlist');$('alerts').onclick=()=>action('/api/alerts');
$('chat-mic').onclick=()=>{setMode('voice');action('/api/mic')};$('voice-mic').onclick=()=>action('/api/mic');$('wake').onclick=()=>action('/api/wake');$('stop').onclick=()=>action('/api/stop');
$('speech').onchange=()=>action('/api/speech',{enabled:$('speech').checked});$('animate').onchange=()=>{if(state)render(state)};
$('monitor').onchange=()=>{clearInterval(monitorTimer);if($('monitor').checked){monitorTimer=setInterval(()=>action('/api/alerts'),600000);toast('Price monitoring enabled · 10 minute interval')}};
$('lang').onchange=()=>action('/api/lang',{lang:$('lang').value});
function tools(){document.body.classList.toggle('hide-tools')}
$('rail-tools').onclick=tools;$('top-tools').onclick=tools;$('context-close').onclick=tools;$('sidebar-toggle').onclick=()=>document.body.classList.toggle('hide-sidebar');
$('quit').onclick=async()=>{if(confirm('Close NovaDesk and stop microphone? / ¿Cerrar NovaDesk y detener micrófono?')){await action('/api/quit');closed=true;window.close();toast('NovaDesk stopped.')}};
function providerFields(){
 const p=$('provider').value,a=settingsSnap?.accounts?.[p];$('key').value='';$('key-state').textContent=a?.configured?'(saved)':'(not set)';
 $('model').value=a?.model||'';$('model-list').replaceChildren();
}
$('provider').onchange=providerFields;
$('settings').onclick=async()=>{try{settingsSnap=await api('/api/settings');$('provider').value=settingsSnap.provider;$('market-key').value='';$('market-state').textContent=settingsSnap.market_configured?'(saved)':'(not set)';$('city').value=settingsSnap.city;$('settings-result').textContent='';providerFields();$('settings-dialog').showModal()}catch(e){toast(e.message)}};
$('close-settings').onclick=()=>$('settings-dialog').close();
$('provider-form').onsubmit=async e=>{e.preventDefault();try{settingsSnap=await api('/api/settings',{provider:$('provider').value,key:$('key').value,model:$('model').value,market_key:$('market-key').value,city:$('city').value});$('settings-result').textContent='Saved locally / Guardado localmente';providerFields();$('market-key').value='';$('market-state').textContent=settingsSnap.market_configured?'(saved)':'(not set)';refresh()}catch(e){$('settings-result').textContent=e.message}};
async function test(type){$('settings-result').textContent='Testing… / Probando…';try{const selected=$('provider').value,r=await api('/api/test-provider',{type,provider:selected,key:type==='market'?$('market-key').value:$('key').value,model:$('model').value});$('settings-result').textContent=r.message;if(type==='ai'&&selected===$('provider').value){$('model-list').replaceChildren();for(const m of r.models||[]){const o=document.createElement('option');o.value=m;$('model-list').append(o)}}}catch(e){$('settings-result').textContent=e.message}}
$('test-ai').onclick=()=>test('ai');$('test-market').onclick=()=>test('market');
$('setup-voice').onclick=()=>{if(confirm('Download official offline voice models? / ¿Descargar modelos de voz locales?'))action('/api/setup-voice')};
window.addEventListener('pagehide',()=>{if(!closed&&token)fetch('/api/stop',{method:'POST',headers:{'X-Nova-Session':token,'Content-Type':'application/json'},body:'{}',keepalive:true}).catch(()=>{})});
async function tick(){await refresh();if(!closed)setTimeout(tick,state?.mode==='listening'?180:500)}
translate('en');tick();
