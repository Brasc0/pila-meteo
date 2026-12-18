{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(a,b)=>Math.max(0,Math.min(100,b?a/b*100:0))+'%';
const GR={1:'debole',2:'moderato',3:'marcato',4:'forte',5:'molto forte'};
const NOMI={om:'Open-Meteo',ec:'ECMWF',ch:'MeteoSwiss',yr:'Yr',cf:'Regione VdA'};
// Numeri con una decimale e virgola: così il totale del giorno si verifica sommando le fasce.
const dec=v=>v==null?'n.d.':(v===0?'0':v.toFixed(1).replace('.',','));
const oggiIso=()=>new Date().toLocaleDateString('sv',{timeZone:'Europe/Rome'});
const ora=iso=>new Date(iso).toLocaleTimeString('it',{timeZone:'Europe/Rome',hour:'numeric',minute:'2-digit'});
const giornoIso=iso=>new Date(iso).toLocaleDateString('sv',{timeZone:'Europe/Rome'});
// Ora del dato impianti: separa l'ora del dato (se la fonte la dà) dall'ora in cui la pagina l'ha letto.
const oraImpianti=(i)=>{
  if(!i)return '';
  const letto=i.lettoIso?`letto alle ${ora(i.lettoIso)}${giornoIso(i.lettoIso)!==oggiIso()?' di '+esc(i.letto.split(',')[0]):''}`:'letto il '+esc(i.letto||'n.d.');
  if(!i.aggiornatoFonteIso)return `<b>Ora del dato non indicata dalla fonte</b> · ${letto}`;
  const t=new Date(i.aggiornatoFonteIso),rif=i.lettoIso?new Date(i.lettoIso):new Date();
  const diOggi=giornoIso(i.aggiornatoFonteIso)===oggiIso();
  return (rif-t>2*3600e3?`<b>Ultimo dato disponibile: ${diOggi?'ore '+ora(i.aggiornatoFonteIso):esc(i.aggiornatoFonte)}</b>`
    :`<b>Dato ${diOggi?'delle '+ora(i.aggiornatoFonteIso):'del '+esc(i.aggiornatoFonte)}</b>`)+` · ${letto}`;
};
const nonCaricato=()=>{for(const id of ['days','val'])if($(id))$(id).innerHTML='<div class="day mute">Dati non caricati.</div>';};
fetch('data.json?'+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{
  $('upd').textContent='Pagina aggiornata '+d.aggiornato+' · prossimo aggiornamento: '+d.prossimo;
  $('sint').textContent=d.sintesi;
  const i=d.impianti;
  if(i){
    $('imp').innerHTML=esc(i.aperti)+'<small> su '+esc(i.totale)+'</small>';
    $('impbar').style.width=pct(i.aperti,i.totale);
    $('impnota').innerHTML=(i.vecchio?'<span class="inc">non di oggi</span>':'')+'Fonte '+esc(i.fonte||'Skilife')+': '+oraImpianti(i);
    $('piste').textContent=i.piste.aperte+' su '+i.piste.totale;
    $('pistebar').style.width=pct(i.piste.aperte,i.piste.totale);
    $('suolo').textContent=i.neveSuoloTesto||(i.neveSuoloCm!=null?i.neveSuoloCm+' cm':'Non indicata da '+(i.fonte||'la fonte'));
    if($('tele'))$('tele').textContent=i.telecabinaAperta===true?'Aperta':i.telecabinaAperta===false?'Chiusa':'Non indicata';
    $('ap').innerHTML=i.listaAperti.map(c=>`<li>${esc(c)}</li>`).join('')||'<li>Nessuno</li>';
    $('ch').innerHTML=i.listaChiusi.map(c=>`<li>${esc(c)}</li>`).join('')||'<li>Nessuno</li>';
    $('pc').textContent=i.pisteChiuse.join(', ')||'Nessuna';
    if($('srcImp'))$('srcImp').innerHTML=(i.aggiornatoFonte?'Dato del '+esc(i.aggiornatoFonte):'Ora del dato non indicata dalla fonte')+'; letto il '+esc(i.letto||'n.d.');
  }else if($('imp')){$('imp').textContent='n.d.';$('impnota').textContent='Dato impianti non disponibile.';}
  if($('iErr'))$('iErr').textContent=d.impiantiErrore||'';
  const oggi=oggiIso();
  const giorniDi=lista=>(lista||[]).filter(x=>!x.data||x.data>=oggi);
  const fascia=(f,src)=>{
    const testa=`<div class="mute">${esc(f.nome)} <span class="h">${esc(f.ore)}</span></div>`;
    if(f.stato==='passata')return `<div class="fa off">${testa}<div class="fp">già passata</div></div>`;
    if(f.stato==='mancante')return `<div class="fa off">${testa}<div class="fp">n.d.</div></div>`;
    const n=f.neveCm||0,r=f.pioggiaMm||0;
    const nota=f.stato==='parziale'?`<div class="fr">solo dalle ${esc(f.dalle)}</div>`:f.stato==='incompleta'?`<div class="fr">dati solo per ${esc(f.oreConDati)} ore su ${esc(f.oreAttese)}</div>`:'';
    const prob=src==='yr'?'prob. non fornita':f.probabilita!=null?'prob. prec. '+esc(f.probabilita)+'%':'prob. n.d.';
    return `<div class="fa${n>=0.5||r>=0.5?' wet':''}">${testa}${nota}
    <div class="fn">${f.neveTracce?'tracce':dec(n)}<small>${f.neveTracce?'':' cm'}</small></div>
    ${r>0?`<div class="fr">+ ${dec(r)} mm pioggia</div>`:''}
    <div class="mute">${prob}</div>
    <div class="ft">${f.tMedia!=null?esc(f.tMedia)+'°':'n.d.'} <span class="mute">media</span></div></div>`};
  const zeroTxt=(x,src)=>x.zero?`Zero termico ${esc(x.zero.replace('-','–'))} <span class="h">(${/^dalle/.test(x.zeroOre)?'':'ore '}${esc(x.zeroOre)})</span>`:
    'Zero termico n.d.'+(src==='ec'?' (ECMWF non lo fornisce)':src==='yr'?' (Yr non lo fornisce)':'');
  const raffTxt=(x,src)=>x.raffiche!=null?'raffiche fino a '+esc(x.raffiche)+' km/h':src==='yr'?'raffiche non fornite da Yr':'raffiche n.d.';
  const modello=(lista,src)=>{
    const g=giorniDi(lista);
    const mx=Math.max(10,...g.map(x=>x.neveCm||0));
    return g.map(x=>`<div class="day${x.tendenza?' tend':''}"><div class="dh"><h3>${esc(x.giorno)}${x.oggiDaAdesso?' <span class="inc">oggi, da adesso</span>':''}${x.tendenza?' <span class="inc">tendenza</span>':''}</h3>
    <div class="mute">min ${x.min??'n.d.'}° / max ${x.max??'n.d.'}°</div></div>
    <div class="snow"><span>${x.neveTracce?'tracce di neve':dec(x.neveCm)+' cm di neve'}${x.pioggiaMm>0?' + '+dec(x.pioggiaMm)+' mm pioggia':''}</span><div class="bar"><i style="width:${pct(x.neveCm,mx)}"></i></div></div>
    <div class="mute fin">Totale ${esc(x.finestra)}: somma delle tre fasce</div>
    ${Array.isArray(x.fasce)?`<div class="fasce">${x.fasce.map(f=>fascia(f,src)).join('')}</div>`:''}
    <p>${esc(x.neve)}</p><p class="mute">${zeroTxt(x,src)} · ${raffTxt(x,src)}</p></div>`).join('')||'<div class="day mute">Nessun giorno disponibile.</div>'};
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
  const quota=String(imp.quota||1800).replace(/\B(?=(\d{3})+(?!\d))/g,'.')+'\u00a0m';
  const punto=imp.puntoMeteo?` Punto della previsione: ${imp.puntoMeteo}.`:'';
  const fasceTxt='Fasce: mattina 6-12, pomeriggio 12-18, notte dalle 18 alle 6 del giorno dopo. Il totale del giorno è la somma delle tre fasce (stessa finestra 6-6, valori arrotondati a 0,1). Per oggi si contano solo le ore dall\'aggiornamento in poi: le fasce già passate sono segnate. "Prob. prec." = la probabilità più alta, tra le ore della fascia, che in un\'ora cadano più di 0,1 mm di precipitazione (neve o pioggia), calcolata da Open-Meteo con previsioni d\'insieme: non dice quanta ne cade, quindi può essere alta anche con 0 cm. Dal quinto giorno è una tendenza, meno affidabile.';
  const fonti={
    om:{lista:d.meteo,err:d.meteoErrore,info:`Previsione a ${quota} di Open-Meteo, che sceglie in automatico i modelli migliori per la zona; dato del ${d.meteoOra||'n.d.'}.${punto} ${fasceTxt}`},
    ec:{lista:d.meteoEcmwf,err:d.meteoEcmwfErrore,info:`Previsione a ${quota} del modello europeo ECMWF IFS (9 km), letto tramite Open-Meteo; dato del ${d.meteoEcmwfOra||'n.d.'}. Non dà lo zero termico.${punto} ${fasceTxt}`},
    ch:{lista:d.meteoCh2,err:d.meteoCh2Errore,info:`Previsione a ${quota} del modello svizzero MeteoSwiss ICON-CH2 (2 km, pensato per le Alpi), letto tramite Open-Meteo; dato del ${d.meteoCh2Ora||'n.d.'}. Arriva a circa 5 giorni.${punto} ${fasceTxt}`},
    yr:{lista:d.meteoYr,err:d.meteoYrErrore,info:`Previsione a ${quota} di MET Norway (quella dell'app Yr); dato del ${d.meteoYrOra||'n.d.'}.${punto} Yr dà i mm di precipitazione ma non i cm di neve: sono stimati come 0,7 cm per mm (lo stesso rapporto di Open-Meteo) quando il simbolo è neve o la temperatura è sotto +0,5°, quindi sono indicativi. Non dà probabilità, zero termico e raffiche. Dopo circa 2 giorni i dati sono a blocchi di 6 ore divisi in parti uguali sulle ore, quindi le fasce sono approssimate. Fasce: mattina 6-12, pomeriggio 12-18, notte dalle 18 alle 6. Il totale del giorno è la somma delle tre fasce. Per oggi contano solo le ore dall'aggiornamento in poi.`},
    cf:{err:d.cfvdaErrore,info:`Bollettino scritto dai previsori del Centro Funzionale della Regione Valle d'Aosta, per tutta la regione (non solo questo comprensorio). Emesso ${d.cfvda&&d.cfvda.emesso?d.cfvda.emesso.toLowerCase():'n.d.'}; letto dalla pagina il ${d.cfvdaOra||'n.d.'}. Non dà cm di neve.`}};
  // Riepilogo neve della fonte scelta: stessa finestra delle schede sotto.
  const sintMeteo=k=>{
    if(k==='cf')return 'Neve prevista: il bollettino della Regione VdA è un testo e non dà quantità; vedi sotto.';
    const g=giorniDi(fonti[k].lista).slice(0,3);
    if(!g.length)return `Neve prevista secondo ${NOMI[k]}: n.d.`;
    return `Neve prevista secondo ${NOMI[k]} (${quota}): `+g.map(x=>`${x.oggiDaAdesso?'oggi da adesso':x.giorno.toLowerCase()} ${x.neveTracce?'tracce':dec(x.neveCm)+' cm'}`).join(', ')+' (giorni dalle 6 alle 6).';
  };
  const ha=k=>!!document.querySelector(`.tabs button[data-src="${k}"]`);
  const mostra=k=>{if(!fonti[k]||!ha(k))k='om';const f=fonti[k];
    document.querySelectorAll('.tabs button').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.src===k)));
    $('attiva').textContent='Scheda attiva: '+NOMI[k];
    $('sintM').textContent=sintMeteo(k);
    $('mInfo').textContent=f.info;$('mErr').textContent=f.err||'';$('days').innerHTML=k==='cf'?cfHtml(d.cfvda):modello(f.lista,k);
    try{localStorage.setItem('fonteMeteo',k)}catch(e){}};
  document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>mostra(b.dataset.src)));
  let k0='om';try{k0=localStorage.getItem('fonteMeteo')||'om'}catch(e){}
  mostra(k0);
  if(d.cfvda&&d.cfvda.emesso&&$('srcCf'))$('srcCf').textContent='Emesso '+d.cfvda.emesso.toLowerCase();
  $('zone').textContent=(d.zoneValanghe||[]).join(', ');
  if($('zNota'))$('zNota').textContent=d.zoneValangheNota||'';
  $('vErr').textContent=d.valangheErrore||'';
  const v=d.valanghe||[];
  $('val').innerHTML=v.filter(x=>x.data>=oggi).map(x=>`<div class="day${x.max>=4?' alto':''}"><h3>${esc(x.giorno)}</h3>
    <div class="t">${esc(x.max)}<span> / 5</span> <em>${esc(GR[x.max]||'')}</em></div>
    <p class="mute">Grado massimo tra le zone vicine, non per forza quello di ogni pista.</p><p>${esc(x.dettaglio)}</p>
    <p class="mute">Pubblicato ${esc(x.pubblicato)} · ${x.validoFino?'valido fino a '+esc(x.validoFino):'periodo di validità non indicato dalla fonte'}</p></div>`).join('')||'<div class="day mute">Nessun bollettino per oggi o i prossimi giorni.</div>';
  if(v.length&&v[v.length-1].data<=oggi)$('val').insertAdjacentHTML('beforeend','<div class="day mute">Il bollettino del giorno dopo non è ancora uscito (di solito arriva nel pomeriggio).</div>');
  $('srcVal').textContent=v.length?'Ultimo bollettino pubblicato '+v[v.length-1].pubblicato:'';
}).catch(()=>{$('err').style.display='block';$('upd').textContent='';nonCaricato()});
const dlg=$('mappaDlg');
if(dlg&&dlg.showModal){
  document.querySelector('a.mappa').addEventListener('click',e=>{e.preventDefault();dlg.classList.remove('zoom');dlg.showModal()});
  $('mappaX').addEventListener('click',()=>dlg.close());
  $('mappaZ').addEventListener('click',()=>{dlg.classList.toggle('zoom');$('mappaZ').textContent=dlg.classList.contains('zoom')?'Riduci':'Ingrandisci'});
  dlg.addEventListener('click',e=>{if(e.target===dlg)dlg.close()});
  dlg.addEventListener('close',()=>{$('mappaZ').textContent='Ingrandisci'});
}
}
