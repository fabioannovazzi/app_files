"use strict";
const $=id=>document.getElementById(id), app=$("app"), dialog=document.querySelector("dialog");
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money=c=>(c/100).toLocaleString("it-IT",{style:"currency",currency:"EUR",useGrouping:"always"});
const amt=c=>'<td class="num">'+(c?money(c):'—')+'</td>';
const btn=(cmd,label,id="",cl="link")=>'<button class="'+cl+'" data-cmd="'+cmd+'" data-id="'+esc(id)+'">'+esc(label)+'</button>';
const table=(cols,rows)=>'<div class="wrap"><table><thead><tr>'+cols.split('|').map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>';
const stats=items=>'<div class="stats">'+items.map(([n,t])=>'<div><b>'+esc(n)+'</b><small>'+esc(t)+'</small></div>').join('')+'</div>';
const opts=entries=>entries.map(([v,t])=>'<option value="'+esc(v)+'">'+esc(t)+'</option>').join('');
let active=7;
async function api(op,body={}){
 const res=await fetch("api",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({op,...body})});
 const obj=await res.json();if(!res.ok)throw Error(obj.error||"Richiesta non accettata");return obj;
}
async function monthView(preferred){
 const field=(id,label,val='',type='text')=>'<label>'+label+'<input id="'+id+'" type="'+type+'" value="'+esc(val)+'"></label>';
 const fileInput=(id,label)=>'<label>'+label+'<input type="file" id="'+id+'" accept=".csv,.xlsx"></label>';
 const select=(id,label,list)=>'<label>'+label+'<select id="'+id+'">'+opts(list)+'</select></label>';
 const val=id=>$(id).value.trim();
 const read=async id=>{let f=$(id).files[0];if(!f)throw Error('Seleziona il file richiesto');return new Promise((ok,no)=>{let r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(f)})};
 const bind=(id,fn)=>$(id).onclick=async e=>{const b=e.currentTarget;b.disabled=true;$('msg').textContent='';try{await fn()}catch(err){if($('msg')){$('msg').textContent=err.message;$('msg').scrollIntoView({block:'center'})}}finally{b.disabled=false}};
 let profiles=(await api('monthProfiles')).profiles;
 if(!$('app')||active!==7)return;
 
 app.innerHTML='<p>Contabilità in Cloud · file locali · verifica prima di ogni importazione</p><div class="line">'+select('profile','Azienda e portafoglio',[['','Nuovo profilo'],...profiles])+'<button id="createP">Nuovo profilo</button></div><p id="msg" role="alert"></p><div id="monthly"></div>';
 let pid=preferred??profiles[0]?.[0]??'';$('profile').value=pid;
 $('profile').onchange=()=>monthView(val('profile'));bind('createP',()=>monthView(''));
 const call=(op,body={})=>api('month'+op,{profile:pid,...body});
 if(!pid){
 $('monthly').innerHTML='<h2>Configura un portafoglio</h2><p>Usa una copia di prova del piano dei conti con saldi al termine del mese precedente. Vera legge l’azienda dalla cella A1. Usa conti di liquidità e prefissi distinti per portafoglio.</p><div class="mgrid">'+fileInput('first','Piano dei conti · XLSX o CSV')+field('portfolio','Nome del portafoglio')+field('period','Primo mese da elaborare','','month')+'</div><h3>Conti a sette cifre</h3><div class="mgrid">'+[['cash','Liquidità gestione'],['gain','Utili su titoli'],['loss','Perdite su titoli'],['income','Dividendi'],['prefix','Prefisso dei conti titoli'],['next','Primo codice da proporre'],['category','ID categoria TeamSystem'],['seq','Primo progressivo CSV']].map(a=>field(...a)).join('')+'</div><label>Posizioni iniziali · una riga per ISIN, conto e quantità. Il costo è il saldo del conto. Lascia vuoto per un portafoglio nuovo.<textarea id="opening" placeholder="ISIN;conto;quantità"></textarea></label><button class="primary" id="saveP">Crea profilo locale</button>';
 bind('saveP',async()=>{let r=await call('Create',{before:await read('first'),...Object.fromEntries('portfolio period cash gain loss income prefix next category seq opening'.split(' ').map(k=>[k,val(k)]))});await monthView(r.id)});return
 }
 const state=await call('State'),map=state.mapping||{};if($('profile')?.value!==pid)return;
 function show(r){
 let h='<h2>'+esc(r.date.split('-').reverse().join('/'))+' · '+(r.verified?r.verified+' saldi riconciliati':r.rows?'Bozza da controllare':'Apertura')+'</h2>';
 if(r.rows)h+=stats([[money(r.stock),'Titoli al costo'],[money(r.cash),'Liquidità'],[money(r.result),'Risultato mese'],[r.count,'Righe contabili']])+table('Riga|N. CSV|Evento|ISIN|Quantità|Netto|Scarico|Risultato|Residue|Costo residuo',r.rows.map(row=>'<tr>'+row.map((v,i)=>[5,6,7,9].includes(i)?amt(v):'<td>'+esc(v)+'</td>').join('')+'</tr>'))+r.new.map(n=>'<p>Nuovo conto '+esc(n.join(' · '))+'</p>').join('');
 if(r.journal)h+='<details><summary>Controlla Dare e Avere prima dell’importazione</summary>'+table('N.|Data|Conto|Annotazione|Dare|Avere',r.journal.map(a=>{let v=Math.round(Number(a[6].replace(',','.'))*100);return '<tr>'+[0,1,2,5].map(i=>'<td>'+esc(a[i])+'</td>').join('')+amt(Math.max(v,0))+amt(Math.max(-v,0))+'</tr>'}))+'</details>';
 $('monthly').innerHTML=h+'<div id="actions"></div>';
 }
 show(state);
 if(state.outputs){
 $('actions').innerHTML='<h3>Importa una sola volta</h3><p>Controlla azienda, categoria, progressivi e date. Importa prima i nuovi conti e poi la prima nota nella società di prova. Dopo la contabilizzazione esporta il piano aggiornato. Se hai già importato, passa direttamente alla verifica.</p><div id="files" class="line"></div><div class="line">'+fileInput('after','Piano dopo le registrazioni')+'<button class="primary" id="verify">Verifica e riporta i saldi</button></div><details><summary>Accantona la bozza locale</summary><p>La bozza sarà archiviata. Questa azione non annulla registrazioni in TeamSystem.</p><label><input type="checkbox" id="safe"> Ho verificato che non ci siano scritture importate</label><button id="discard">Archivia bozza</button></details>';
 for(let [name,b] of Object.entries(state.outputs)){let a=document.createElement('a');a.href='data:text/csv;base64,'+b;a.download=name+'-'+state.date+'-'+pid.slice(0,9)+'.csv';a.textContent='Scarica '+name;$('files').append(a)}
 bind('verify',async()=>{await call('Verify',{after:await read('after'),draft:state.draft});await monthView(pid)});
 bind('discard',async()=>{if(!$('safe').checked)throw Error('Verifica prima la situazione in TeamSystem');await call('Discard',{draft:state.draft});await monthView(pid)});return
 }
 $('actions').innerHTML='<h3>Prepara il mese successivo</h3><div class="mgrid">'+fileInput('book','Movimenti della banca')+fileInput('before','Piano iniziale TeamSystem')+field('tab','Foglio XLSX · vuoto per quello attivo',map.tab)+field('header','Riga intestazioni',map.header||1,'number')+'</div><button id="inspect">Leggi le colonne</button><div id="match"></div>';
 bind('inspect',async()=>{
 let book=await read('book'),tab=val('tab'),header=val('header'),{headers}=await call('Inspect',{book,tab,header});
 let fields={date:'Data *|Data ope|Data|Trade Date',isin:'ISIN *|Cod titolo ISIN|ISIN',title:'Titolo|Descrizione titolo|Titolo|Security',cur:'Valuta|Cod div ISO|Valuta|Currency',kind:'Tipo CV/SP|Tipo ope',side:'Causale *|Segno|Operazione|Side',qty:'Quantità *|Qta|Quantità|Quantity',price:'Prezzo|Prezzo|Price',fx:'Cambio|Cambio|FX',tax:'Bolli e spese|Bolli e spese|Spese',fee:'Commissioni|Commis|Commissioni|Fees',net:'Netto EUR *|Importo EUR|Netto EUR|Net EUR',retention:'Ritenuta|Ritenuta',type:'Tipo strumento|Tipo titolo',ref:'ID operazione *|Num ope short|Riferimento|ID'};
 let choices=[['','Nessuna'],...headers.filter(Boolean).map(v=>[v,v])];
 $('match').innerHTML='<h3>Tracciato bancario</h3><p>* Obbligatorio. Verifica le associazioni. Colonne non abbinate implicano euro, cambio 1 e oneri zero. Prezzo necessario per le compravendite. Cambio espresso in valuta per euro. Solo quantità intere, senza ritenute.</p><div class="mgrid">'+Object.entries(fields).map(([k,v])=>select('f'+k,v.split('|')[0],choices)).join('')+field('buy','Acquisto',map.buy||'A')+field('sell','Vendita',map.sell||'V')+field('div','Dividendo',map.div||'DIV')+select('decimal','Decimali',[[',','Virgola'],['.','Punto']])+select('format','Date testuali',[['%d/%m/%Y','GG/MM/AAAA'],['%Y-%m-%d','AAAA-MM-GG'],['%d.%m.%Y','GG.MM.AAAA']])+'</div><label><input id="signed" type="checkbox"> Acquisti con netto negativo</label><label><input id="approve" type="checkbox"> Ho controllato azienda, colonne, oneri, cambi e causali. Il file contiene un solo portafoglio.</label><button class="primary" id="prepare">Prepara scritture</button>';
 for(let [k,v] of Object.entries(fields)){let prev=map.cols?.[k];$('f'+k).value=prev&&headers.includes(prev)?prev:headers.find(t=>v.split('|').slice(1).some(a=>a.toLowerCase()===t.toLowerCase()))||''}
 if(map.decimal)$('decimal').value=map.decimal;if(map.format)$('format').value=map.format;$('signed').checked=!!map.signed;
 bind('prepare',async()=>{if(!$('approve').checked||book!==await read('book')||tab!==val('tab')||header!==val('header'))throw Error('Verifica le colonne e conferma il tracciato attuale.');
 let mapping={tab,header,cols:Object.fromEntries(Object.keys(fields).map(k=>[k,val('f'+k)])),signed:$('signed').checked,...Object.fromEntries(['buy','sell','div','decimal','format'].map(k=>[k,val(k)]))};
 await call('Prepare',{book,before:await read('before'),mapping});await monthView(pid);window.scrollTo(0,0)})
 })
}

$('quit').onclick=async()=>{await api('quit');app.textContent="Sessione chiusa."};
function warn(e){$('status').textContent=e.message}
async function corrections(op='list',args={}){
 const {notes}=await api(op,args);if(active!==8)return;
 app.innerHTML='<h2>Correzioni</h2><p>Le bozze restano su questo dispositivo. Scrivi un esempio fittizio senza nomi, importi reali, numeri di contratto o dati dei clienti. Il modulo non allega file né saldi. La correzione non modifica le scritture.</p>'+[['observed','Cosa hai osservato'],['expected','Come dovrebbe funzionare'],['steps','Come riprodurre il caso']].map(([id,t])=>'<label>'+t+'<textarea maxlength="900" id="'+id+'"></textarea></label>').join('')+'<button class="primary" id="save">Salva in locale</button><h3>Bozze e ricevute</h3>'+notes.map(n=>'<article><b>'+esc(n.report.observed)+'</b><p>'+esc(n.report.expected)+'</p>'+(n.receipt?'<p>'+esc(Object.values(n.receipt).filter(Boolean).join(' · '))+'</p>'+btn('refresh','Controlla stato',n.id):btn('preview','Anteprima invio',n.id)+btn('delete','Elimina bozza',n.id))+'</article>').join('');
 $('save').onclick=()=>corrections('save',Object.fromEntries(['observed','expected','steps'].map(k=>[k,$(k).value]))).catch(warn);
}
app.addEventListener('click',async e=>{
 let b=e.target.closest('[data-cmd]');if(!b)return;
 let op=b.dataset.cmd,id=Number(b.dataset.id);
 try{
 if(op!=='preview'){await corrections(op,{id});return}
 const {token,report}=await api('preview',{id});
 $('fields').innerHTML='<h2 id="heading">Invio all’assistenza Vera</h2><p>Controlla il testo. Il servizio associa la richiesta alla tua installazione e versione. Non includere dati riservati.</p><pre>'+esc(JSON.stringify(report,null,2))+'</pre><label><input type="checkbox" id="consent"> Autorizzo l’invio di questa correzione a Vera</label>';
 $('error').textContent='';$('ok').textContent='Invia a Vera';$('ok').disabled=true;
 $('consent').onchange=()=>{$('ok').disabled=!$('consent').checked};
 $('cancel').onclick=()=>dialog.close();
 $('ok').onclick=async()=>{if(!$('consent').checked)return;$('ok').disabled=true;$('consent').disabled=true;try{await corrections('submit',{id,token,confirm:true});dialog.close()}catch(err){$('error').textContent=err.message}};
 dialog.showModal()
 }catch(err){warn(err)}
});
function navigate(n){active=n;$('status').textContent='';$('month').className=n===7?'active':'';$('notes').className=n===8?'active':'';(n===7?monthView():corrections()).catch(warn)}
$('month').onclick=()=>navigate(7);$('notes').onclick=()=>navigate(8);navigate(7);
