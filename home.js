{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=(a,b)=>Math.max(0,Math.min(100,b?a/b*100:0))+'%';
const safe=u=>/^[a-z0-9-]+\/$/.test(u)?u:'#';
const nd=v=>v==null?'n.d.':v;
const GR={1:'debole',2:'moderato',3:'marcato',4:'forte',5:'molto forte'};
fetch('riepilogo.json?'+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{
  $('upd').textContent='Aggiornato '+d.aggiornato;
  $('list').innerHTML=d.impianti.map(i=>{
    const haImp=i.impAperti!=null;
    return `<a class="card" href="${esc(safe(i.url))}">
      <div class="top"><h2>${esc(i.nome.toUpperCase())}</h2><span class="go">Apri ›</span></div>
      <div class="mute">${i.sottotitolo?esc(i.sottotitolo)+' · ':''}${esc(i.zona)}</div>
      <div class="nums">
        <div><div class="mute">Impianti aperti</div>${haImp?`<div class="n">${esc(i.impAperti)}<small> su ${esc(i.impTotale)}</small></div><div class="bar"><i style="width:${pct(i.impAperti,i.impTotale)}"></i></div>`:'<div class="no">Nessuna fonte automatica: vedi la pagina</div>'}</div>
        <div><div class="mute">Neve prevista (${esc(String(i.quota).replace(/\B(?=(\d{3})+(?!\d))/g,'.'))} m)</div><div class="n">${esc(nd(i.neve3gg))}<small> cm in 3 gg</small></div><div class="mute">${esc(nd(i.neve7gg))} cm in 7 giorni</div></div>
        <div><div class="mute">Neve al suolo</div><b>${i.suoloTesto?esc(i.suoloTesto):i.suolo!=null?esc(i.suolo)+' cm':'n.d.'}</b></div>
        <div><div class="mute">Valanghe oggi</div><b>${i.valanghe?esc(i.valanghe)+' '+esc(GR[i.valanghe]||''):'n.d.'}</b></div>
      </div>
      ${haImp?`<div class="mute">Piste ${esc(i.pisteAperte)} su ${esc(i.pisteTotale)} · dato ${esc(i.fonteImpianti||'Skilife')}${String(i.impiantiFonte).startsWith('letto')?', ':' del '}${esc(i.impiantiFonte)}</div>`:''}
    </a>`}).join('');
}).catch(()=>{$('err').style.display='block';$('upd').textContent=''});
}
