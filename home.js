{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(a,b)=>Math.max(0,Math.min(100,b?a/b*100:0))+'%';
const safe=u=>/^[a-z0-9-]+\/$/.test(u)?u:'#';
const dec=v=>v==null?'n.d.':(v===0?'0':v.toFixed(1).replace('.',','));
const GR={1:'debole',2:'moderato',3:'marcato',4:'forte',5:'molto forte'};
const oggiIso=()=>new Date().toLocaleDateString('sv',{timeZone:'Europe/Rome'});
const ora=iso=>new Date(iso).toLocaleTimeString('it',{timeZone:'Europe/Rome',hour:'numeric',minute:'2-digit'});
const giornoIso=iso=>new Date(iso).toLocaleDateString('sv',{timeZone:'Europe/Rome'});
// Ora del dato impianti accanto al numero: ora del dato se la fonte la dà, altrimenti ora di lettura.
const oraImp=i=>{
  if(!i.impiantiOraDatoIso)return 'Ora del dato non indicata dalla fonte'+(i.impiantiLettoIso?` (letto alle ${ora(i.impiantiLettoIso)})`:'');
  const diOggi=giornoIso(i.impiantiOraDatoIso)===oggiIso();
  const vecchio=i.impiantiLettoIso&&new Date(i.impiantiLettoIso)-new Date(i.impiantiOraDatoIso)>2*3600e3;
  const q=diOggi?ora(i.impiantiOraDatoIso):esc(i.impiantiOraDato);
  return vecchio?`Ultimo dato disponibile: ${diOggi?'ore ':''}${q}`:`Dato ${diOggi?'delle':'del'} ${q}`;
};
fetch('riepilogo.json?'+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{
  $('upd').textContent='Aggiornato '+d.aggiornato;
  $('list').innerHTML=d.impianti.map(i=>{
    const haImp=i.impAperti!=null;
    const q=String(i.quota).replace(/\B(?=(\d{3})+(?!\d))/g,'.')+' m';
    return `<a class="card" href="${esc(safe(i.url))}">
      <div class="top"><h2>${esc(i.nome.toUpperCase())}</h2><span class="go">Apri ›</span></div>
      <div class="mute">${i.sottotitolo?esc(i.sottotitolo)+' · ':''}${esc(i.zona)}</div>
      <div class="nums">
        <div><div class="lbl">Impianti aperti</div>${haImp?`<div class="n">${esc(i.impAperti)}<small> su ${esc(i.impTotale)}</small></div><div class="bar"><i style="width:${pct(i.impAperti,i.impTotale)}"></i></div><div class="dt">${oraImp(i)}</div>`:`<div class="no">n.d.${i.impiantiErrore?' (fonte non raggiungibile)':''}</div>`}</div>
        <div><div class="lbl">Neve prevista <span class="q">(Open-Meteo, ${esc(q)})</span></div><div class="n">${esc(dec(i.neve3gg))}<small> cm</small></div><div class="dt mute">${esc(i.neve3ggFinestra||'')}</div><div class="dt mute">${esc(dec(i.neve7gg))} cm ${esc(i.neve7ggFinestra||'')}</div></div>
        <div><div class="lbl">Neve al suolo</div><b>${i.suoloTesto?esc(i.suoloTesto):i.suolo!=null?esc(i.suolo)+' cm':haImp?'<span class="dt mute">non indicata dalla fonte</span>':'n.d.'}</b></div>
        <div><div class="lbl">Valanghe oggi <span class="q">(max zone vicine)</span></div>${i.valanghe?`<b class="${i.valanghe>=4?'v4':''}">${esc(i.valanghe)} ${esc(GR[i.valanghe]||'')}</b>`:'<b>n.d.</b>'}</div>
      </div>
      ${haImp?`<div class="mute">Piste ${esc(i.pisteAperte)} su ${esc(i.pisteTotale)} · fonte ${esc(i.fonteImpianti)}</div>`:''}
    </a>`}).join('');
}).catch(()=>{$('err').style.display='block';$('upd').textContent='';$('list').innerHTML=''});
}
