{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(a,b)=>Math.max(0,Math.min(100,b?a/b*100:0))+'%';
fetch('data.json?'+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{
  $('upd').textContent='Aggiornato '+d.aggiornato+' · prossimo aggiornamento: '+d.prossimo;
  $('sint').textContent=d.sintesi;
  const i=d.impianti;
  if(i){
    $('imp').innerHTML=esc(i.aperti)+'<small> su '+esc(i.totale)+'</small>';
    $('impbar').style.width=pct(i.aperti,i.totale);
    $('impnota').innerHTML=(i.vecchio?'<span class="inc">non di oggi</span>':'')+'Dato '+esc(i.fonte||'Skilife')+(String(i.aggiornatoFonte).startsWith('letto')?', ':' del ')+esc(i.aggiornatoFonte);
    $('piste').textContent=i.piste.aperte+' su '+i.piste.totale;
    $('pistebar').style.width=pct(i.piste.aperte,i.piste.totale);
    $('suolo').textContent=i.neveSuoloTesto||(i.neveSuoloCm!=null?i.neveSuoloCm+' cm':'n.d.');
    if($('tele'))$('tele').textContent=i.telecabinaAperta===true?'Aperta':i.telecabinaAperta===false?'Chiusa':'Non indicata';
    $('ap').innerHTML=i.listaAperti.map(c=>`<li>${esc(c)}</li>`).join('');
    $('ch').innerHTML=i.listaChiusi.map(c=>`<li>${esc(c)}</li>`).join('')||'<li>Nessuno</li>';
    $('pc').textContent=i.pisteChiuse.join(', ')||'Nessuna';
    if($('srcImp'))$('srcImp').textContent=(String(i.aggiornatoFonte).startsWith('letto')?'Dato ':'Dato del ')+i.aggiornatoFonte;
  }
  if($('iErr'))$('iErr').textContent=d.impiantiErrore||'';
  const oggi=new Date().toLocaleDateString('sv',{timeZone:'Europe/Rome'});
  const num=(v,dec)=>v==null?'n.d.':String(dec&&v<10&&v%1?v.toFixed(1):Math.round(v)).replace('.',',');
  const fascia=f=>{const n=f.neveCm||0,r=f.pioggiaMm||0;
    return `<div class="fa${n>=0.5||r>=0.5?' wet':''}"><div class="mute">${esc(f.nome)} <span class="h">${esc(f.ore)}</span></div>
    <div class="fn">${n>0?num(n,1):'0'}<small> cm</small></div>
    ${r>=0.1?`<div class="fr">+ ${num(r,1)} mm pioggia</div>`:''}
    <div class="mute">${f.probabilita!=null?'prob. '+esc(f.probabilita)+'%':'prob. n.d.'}</div>
    <div class="ft">${f.tMedia!=null?esc(f.tMedia)+'°':'n.d.'} <span class="mute">media</span></div></div>`};
  const modello=lista=>{
    const g=(lista||[]).filter(x=>!x.data||x.data>=oggi);
    const mx=Math.max(10,...g.map(x=>x.neveCm||0));
    return g.map(x=>`<div class="day${x.tendenza?' tend':''}"><div class="dh"><h3>${esc(x.giorno)}${x.tendenza?' <span class="inc">tendenza</span>':''}</h3>
    <div class="mute">min ${esc(x.min)}° / max ${esc(x.max)}°</div></div>
    <div class="snow"><span>${esc(x.neveCm)} cm nelle 24 ore</span><div class="bar"><i style="width:${pct(x.neveCm,mx)}"></i></div></div>
    ${Array.isArray(x.fasce)?`<div class="fasce">${x.fasce.map(fascia).join('')}</div>`:''}
    <p>${esc(x.neve)}</p><p class="mute">Zero termico ${esc(x.zero)} · ${x.raffiche!=null?'raffiche fino a '+esc(x.raffiche)+' km/h':'raffiche n.d.'}</p></div>`).join('')||'<div class="day mute">Nessun giorno disponibile.</div>'};
  const box=(t,v)=>v?`<div><span class="mute">${t}</span><b>${esc(v)}</b></div>`:'';
  const mm=(o,nota)=>o?`${o.min}° / ${o.max}°${nota?' *':''}`:'';
  const cfHtml=c=>{
    if(!c)return '<div class="day mute">Bollettino non disponibile.</div>';
    const g=(c.giorni||[]).filter(x=>x.data>=oggi);
    let h=c.situazione?`<div class="day"><h3>Situazione generale</h3><p>${esc(c.situazione)}</p></div>`:'';
    h+=g.map(x=>`<div class="day"><div class="dh"><h3>${esc(x.giorno)}</h3>${x.segnalazioni?`<span class="inc">${esc(x.segnalazioni)}</span>`:''}</div>
    <p>${esc(x.previsione)}</p>
    <div class="cfg">${box('Zero termico',x.zeroTermico)}${box('Temp. a 1.500 m',x.temp1500)}${box('Temp. a 3.000 m',x.temp3000)}${box('Cogne min/max',mm(x.cogne,x.data===oggi))}</div>
    ${x.temperature?`<p class="mute">Temperature: ${esc(x.temperature)}</p>`:''}${x.venti?`<p class="mute">Venti: ${esc(x.venti)}</p>`:''}
    ${x.data===oggi&&x.cogne?'<p class="mute">* La minima di oggi è quella osservata alle 8.</p>':''}</div>`).join('');
    if(c.tendenza)h+=`<div class="day tend"><div class="dh"><h3>Tendenza ${esc((c.tendenza.giorni||[]).join(', '))}</h3><span class="inc">tendenza</span></div><p>${esc(c.tendenza.testo)}</p></div>`;
    return h};
  const imp=d.impianto||{};
  const quota=String(imp.quota||1800).replace(/\B(?=(\d{3})+(?!\d))/g,'.')+' m';
  const fasceTxt='Neve e pioggia per fascia: mattina 6-12, pomeriggio 12-18, notte dalle 18 alle 6 del giorno dopo; temperatura media della fascia. Dal quinto giorno è una tendenza, meno affidabile.';
  const fonti={
    om:{html:()=>modello(d.meteo),err:d.meteoErrore,info:`Previsione a ${quota} di Open-Meteo, che sceglie in automatico i modelli migliori per la zona; dato del ${d.meteoOra||'n.d.'}. ${fasceTxt}`},
    ec:{html:()=>modello(d.meteoEcmwf),err:d.meteoEcmwfErrore,info:`Previsione a ${quota} del modello europeo ECMWF IFS (9 km), letto tramite Open-Meteo; dato del ${d.meteoEcmwfOra||'n.d.'}. Molto usato per i giorni successivi; non dà lo zero termico. ${fasceTxt}`},
    ch:{html:()=>modello(d.meteoCh2),err:d.meteoCh2Errore,info:`Previsione a ${quota} del modello svizzero MeteoSwiss ICON-CH2 (2 km, pensato per le Alpi), letto tramite Open-Meteo; dato del ${d.meteoCh2Ora||'n.d.'}. Arriva a circa 5 giorni. ${fasceTxt}`},
    yr:{html:()=>modello(d.meteoYr),err:d.meteoYrErrore,info:`Previsione a ${quota} di MET Norway (quella dell'app Yr); dato del ${d.meteoYrOra||'n.d.'}. Yr non dà i cm di neve: sono stimati come 1 cm per ogni mm di precipitazione quando nevica, quindi sono indicativi. Niente probabilità, zero termico e raffiche. Per oggi conta solo le ore che restano. Dopo circa 2 giorni i dati sono a blocchi di 6 ore, quindi le fasce sono approssimate.`},
    cf:{html:()=>cfHtml(d.cfvda),err:d.cfvdaErrore,info:`Bollettino scritto dai previsori del Centro Funzionale della Regione Valle d'Aosta, per tutta la regione (non solo questo comprensorio). Emesso ${d.cfvda&&d.cfvda.emesso?d.cfvda.emesso.toLowerCase():'n.d.'}; letto dalla pagina il ${d.cfvdaOra||'n.d.'}.`}};
  const ha=k=>!!document.querySelector(`.tabs button[data-src="${k}"]`);
  const mostra=k=>{if(!fonti[k]||!ha(k))k='om';const f=fonti[k];
    document.querySelectorAll('.tabs button').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.src===k)));
    $('mInfo').textContent=f.info;$('mErr').textContent=f.err||'';$('days').innerHTML=f.html();
    try{localStorage.setItem('fonteMeteo',k)}catch(e){}};
  document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>mostra(b.dataset.src)));
  let k0='om';try{k0=localStorage.getItem('fonteMeteo')||'om'}catch(e){}
  mostra(k0);
  if(d.cfvda&&d.cfvda.emesso&&$('srcCf'))$('srcCf').textContent='Emesso '+d.cfvda.emesso.toLowerCase();
  $('zone').textContent=(d.zoneValanghe||[]).join(' e ');
  $('vErr').textContent=d.valangheErrore||'';
  const v=d.valanghe||[];
  $('val').innerHTML=v.map(x=>`<div class="day"><h3>${esc(x.giorno)}</h3>
    <div class="t">${esc(x.max)}<span> / 5</span></div><p>${esc(x.dettaglio)}</p>
    <p class="mute">Pubblicato ${esc(x.pubblicato)}</p></div>`).join('');
  if(v.length&&v[v.length-1].data<=new Date().toLocaleDateString('sv',{timeZone:'Europe/Rome'}))$('val').insertAdjacentHTML('beforeend','<div class="day mute">Il bollettino del giorno dopo non è ancora uscito (di solito arriva nel pomeriggio).</div>');
  $('srcVal').textContent=v.length?'Ultimo bollettino pubblicato '+v[v.length-1].pubblicato:'';
}).catch(()=>{$('err').style.display='block';$('upd').textContent=''});
const dlg=$('mappaDlg');
if(dlg&&dlg.showModal){
  document.querySelector('a.mappa').addEventListener('click',e=>{e.preventDefault();dlg.classList.remove('zoom');dlg.showModal()});
  $('mappaX').addEventListener('click',()=>dlg.close());
  $('mappaZ').addEventListener('click',()=>{dlg.classList.toggle('zoom');$('mappaZ').textContent=dlg.classList.contains('zoom')?'Riduci':'Ingrandisci'});
  dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});
  dlg.addEventListener('close',()=>{$('mappaZ').textContent='Ingrandisci'});
}
}
