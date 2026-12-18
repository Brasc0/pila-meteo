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
    $('impnota').innerHTML=(i.vecchio?'<span class="inc">non di oggi</span>':'')+'Dato Skilife del '+esc(i.aggiornatoFonte);
    $('piste').textContent=i.piste.aperte+' su '+i.piste.totale;
    $('pistebar').style.width=pct(i.piste.aperte,i.piste.totale);
    $('suolo').textContent=i.neveSuoloCm!=null?i.neveSuoloCm+' cm':'n.d.';
    $('tele').textContent=i.telecabinaAperta===true?'Aperta':i.telecabinaAperta===false?'Chiusa':'Non indicata';
    $('ap').innerHTML=i.listaAperti.map(c=>`<li>${esc(c)}</li>`).join('');
    $('ch').innerHTML=i.listaChiusi.map(c=>`<li>${esc(c)}</li>`).join('')||'<li>Nessuno</li>';
    $('pc').textContent=i.pisteChiuse.join(', ')||'Nessuna';
    $('srcImp').textContent='Dato del '+i.aggiornatoFonte;
  }
  $('iErr').textContent=d.impiantiErrore||'';
  $('mOra').textContent=d.meteoOra||'n.d.';
  $('mErr').textContent=d.meteoErrore||'';
  const oggi=new Date().toLocaleDateString('sv',{timeZone:'Europe/Rome'});
  const g=(d.meteo||[]).filter(x=>!x.data||x.data>=oggi);
  const mx=Math.max(10,...g.map(x=>x.neveCm||0));
  const num=(v,dec)=>v==null?'n.d.':String(dec&&v<10&&v%1?v.toFixed(1):Math.round(v)).replace('.',',');
  const fascia=f=>{const n=f.neveCm||0,r=f.pioggiaMm||0;
    return `<div class="fa${n>=0.5||r>=0.5?' wet':''}"><div class="mute">${esc(f.nome)} <span class="h">${esc(f.ore)}</span></div>
    <div class="fn">${n>0?num(n,1):'0'}<small> cm</small></div>
    ${r>=0.1?`<div class="fr">+ ${num(r,1)} mm pioggia</div>`:''}
    <div class="mute">${f.probabilita!=null?'prob. '+esc(f.probabilita)+'%':'prob. n.d.'}</div>
    <div class="ft">${f.tMedia!=null?esc(f.tMedia)+'°':'n.d.'} <span class="mute">media</span></div></div>`};
  $('days').innerHTML=g.map(x=>`<div class="day${x.tendenza?' tend':''}"><div class="dh"><h3>${esc(x.giorno)}${x.tendenza?' <span class="inc">tendenza</span>':''}</h3>
    <div class="mute">min ${esc(x.min)}° / max ${esc(x.max)}°</div></div>
    <div class="snow"><span>${esc(x.neveCm)} cm nelle 24 ore</span><div class="bar"><i style="width:${pct(x.neveCm,mx)}"></i></div></div>
    ${Array.isArray(x.fasce)?`<div class="fasce">${x.fasce.map(fascia).join('')}</div>`:''}
    <p>${esc(x.neve)}</p><p class="mute">Zero termico ${esc(x.zero)} · raffiche fino a ${esc(x.raffiche)} km/h</p></div>`).join('');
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
