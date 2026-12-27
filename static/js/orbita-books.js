// The journal is the single source for reports. Links are explicit, never inferred.
const locked=y=>Number(y)<2031||(books.closed||[]).includes(Number(y))
const yearNow=()=>$('year').value
const selectedDay=()=>yearNow()+'-'+($('month').value||(yearNow()==='2032'?'03':'01'))+'-01'
const safeCell=s=>/^[\s]*[=+@-]/.test(s)&&!/^-[\d.,]+$/.test(s)?"'"+s:s
const val=id=>$(id).value.trim()
const cents=s=>/^\d{1,10}([.,]\d{1,2})?$/.test(s)?Number(s.split(/[.,]/)[0])*100+Number(((s.split(/[.,]/)[1]||'')+'00').slice(0,2)):NaN
const opts=obj=>Object.entries(obj).map(([v,n])=>'<option value="'+esc(v)+'">'+esc(n)+'</option>').join('')
const act=(label,fn)=>'<button type=button class=link onclick="'+fn+'">'+esc(label)+'</button>'
const groupByVoucher=rs=>{
 const groups=new Map()
 for(const r of rs){if(!groups.has(key(r)))groups.set(key(r),[]);groups.get(key(r)).push(r)}
 return [...groups.values()]
}
const reversed=r=>local.some(x=>x[11]?.reverses===r[1])
const partyName=r=>people.Cliente[r[8]]||people.Fornitore[r[9]]||''
const isInvoice=r=>r[7].startsWith('Fattura')&&['2310','4510'].includes(r[2])
const paidFor=r=>Object.values(books.links||{}).filter(v=>v[0]===String(r[6])).reduce((a,v)=>a+v[1],0)
const residual=r=>Math.abs(r[4])-paidFor(r)
const receipt=a=>({invoice:'Fattura salvata in Bozze. Apri il protocollo per contabilizzarla.',draft:'Bozza salvata.',post:'Registrazione contabilizzata.',pay:'Pagamento contabilizzato e collegato.',reverse:'Storno contabilizzato.',reset:'Copia ripristinata.',import:'Estratto conto importato.'}[a]||'Modifica salvata.')
function showError(s){
 const root=box.open?box:$('notice')
 let out=root.querySelector('.error')
 if(!out){out=document.createElement('p');out.className='error';out.setAttribute('role','alert');root.append(out)}
 out.textContent=s;out.scrollIntoView({block:'nearest'})
}
function modal(title,html,submit,fn){
 box.oninput=null
 box.innerHTML='<h2>'+esc(title)+'</h2>'+html+'<div class="bar controls">'+closeBtn+(submit?'<button class="primary push" id=commit>'+esc(submit)+'</button>':'')+'</div>'
 if(submit)$('commit').onclick=fn
 if(!box.open)box.showModal()
 box.scrollTop=0
}
function syncYears(){
 const has33=!!$('year').querySelector('option[value="2033"]')
 if(!has33&&locked(2032))$('year').add(new Option('2033','2033'),0)
 if(has33&&!locked(2032)){$('year').querySelector('option[value="2033"]').remove();if(!$('year').value)$('year').value='2032'}
}
function openingFor(y){
 if(+y<2032)return {}
 const out={...carry}
 for(const r of local)if(r[10]&&r[0].startsWith('2031')){
  const c=income.includes(r[2])?'Risultato 2031':r[2];out[c]=(out[c]||0)+r[4]
 }
 if(+y===2033){
  out['3545090']=(out['3545090']||0)+(out['Risultato 2031']||0);delete out['Risultato 2031']
  for(const r of all())if(r[0].startsWith('2032')){
   const c=income.includes(r[2])?'3545090':r[2];out[c]=(out[c]||0)+r[4]
  }
 }
 return out
}
function setupAction(y){
 $('hint').textContent=''
 $('notice').textContent=''
 const invoice=[8,9].includes(view)
 $('xml').hidden=!invoice||readonly||locked(y)
 $('xml').onclick=()=>xmlForm(view===8)
 $('create').textContent=invoice?'＋ Nuova fattura':view===12?'Importa estratto':'＋ Nuova registrazione'
 $('create').hidden=readonly||[10,11,13,14,17].includes(view)
 $('create').disabled=locked(y)
 $('create').onclick=invoice?()=>invoiceForm(view===8):view===12?bankForm:journalForm
 $('month').disabled=view>=14&&view<=16
 if(view===15){$("create").textContent="Nuovo acquisto";$("create").onclick=()=>{invoiceForm(false);box.querySelector(".code").value="1510015"}}
 if(view===16){$("create").textContent="Nuovo assestamento";$("create").disabled=locked(y)||+y>2032;$("create").onclick=adjustForm}
}
function invoiceForm(sale,xml=null){
 const side=sale?'sale':'purchase'
 const day=selectedDay()
 modal(sale?'Fattura di vendita':'Fattura di acquisto',
 '<div class=fields><label>Data documento<input id=issued type=date value="'+day+'"></label><label>Numero documento<input id=numberDoc maxlength=40></label><label>Scadenza<input type=date id=due value="'+day+'"></label><label>'+(sale?'Cliente':'Fornitore')+'<select id=party><option value="">Scegli…</option>'+opts(sale?people.Cliente:people.Fornitore)+'</select></label><label>Descrizione<input id=memo maxlength=150></label></div><div id=items></div><button id=addItem>＋ Riga</button><p id=preview></p><p>Simulazione in euro. Nessun invio allo SDI. IVA arrotondata per riga nelle fatture manuali, per aliquota negli XML.</p>',
 'Salva bozza',()=>{
 const data={date:val('issued'),due:val('due'),side,party:val('party'),number:val('numberDoc'),note:val('memo'),items:items()}
 if(!data.date.startsWith(yearNow())||data.due<data.date||!data.number||!data.note||!data.party||!data.items.length||data.items.some(x=>!Object.hasOwn(postable,x.code)||/^(272000|520504)[5-8]$/.test(x.code)||!(x.base>0)))return showError('Controlla esercizio, scadenza, numero, anagrafica, descrizione, conti e importi.')
 if(xml)data.xml=xml
 persist('invoice',data,6)
 })
 function items(){return Array.from($('items').children,row=>({code:row.querySelector('.code').value.trim(),base:cents(row.querySelector('.base').value.trim()),rate:row.querySelector('select').value}))}
 function preview(){
 let base=0,vat=0,gross=0
 for(const r of items()){
  if(!r.base)continue
  const tax=Math.floor((r.base*Number(r.rate.replace('UE',''))+50)/100)
  base+=r.base;vat+=tax;gross+=r.base+(r.rate==='UE22'?0:tax)
 }
 if(xml){vat=sum(xml.items,r=>r.tax);gross=xml.total}
 $('preview').textContent='Imponibile € '+money(base)+' · IVA € '+money(vat)+' · Totale da '+(sale?'incassare':'pagare')+' € '+money(gross)
 }
 $('issued').onchange=()=>{$('due').value=val('issued')}
 $('addItem').onclick=()=>{
 const row=document.createElement('div');row.className='fields item'
 row.innerHTML='<label>Conto<input class=code list=list value="'+(sale?'5805005':'6605005')+'"></label><label>Imponibile €<input class=base inputmode=decimal></label><label>IVA<select>'+opts({'0':'0% · simulazione','4':'4%','5':'5%','10':'10%','22':'22%',...(!sale?{UE22:'Intra UE · 22%'}:{})})+'</select></label><button aria-label="Elimina riga">×</button>'
 row.querySelector('select').value=sale?'10':'22'
 row.querySelector('button').onclick=()=>{row.remove();preview()}
 $('items').append(row);preview()
 }
 $('items').oninput=preview;$('addItem').click();if(xml)fillXML(xml,preview)
}
function detailActions(r,group){
 const info=r[11]||{},bar=box.querySelector('.bar')
 if(info.credit)bar.insertAdjacentHTML('beforebegin','<p>Nota '+esc(info.number)+' · Fattura '+esc(info.original)+'</p>')
 if(info.document_date)bar.insertAdjacentHTML('beforebegin','<p>Data documento '+date(info.document_date)+' · Registrazione '+date(r[0])+'</p>')
 if(info.xml)bar.insertAdjacentHTML('beforebegin','<p>XML '+esc(info.type)+' · '+esc(info.xml)+'</p>')
 if(info.number&&!info.credit)bar.insertAdjacentHTML('beforebegin','<p>Documento '+esc(info.number)+' · Scadenza '+date(info.due)+'</p>')
 const frozen=locked(r[0].slice(0,4))
 if(readonly||frozen)$('post')?.remove()
 if(readonly||locked(yearNow()))return
 if(!frozen&&r[10]===false){
  bar.insertAdjacentHTML('beforeend','<button id=discard>Elimina bozza</button>')
  $('discard').onclick=()=>modal('Eliminare la bozza '+r[1]+'?','<p>La bozza non ha generato movimenti.</p>','Elimina',()=>persist('discard',r[1],6))
 }
 if(!frozen&&r[10]===true&&!info.reverses&&!reversed(r)){
  bar.insertAdjacentHTML('beforeend','<button id=reverse>Storna</button>')
  $('reverse').onclick=()=>modal('Storno '+r[1],'<p>Viene aggiunta una scrittura di segno opposto. L’originale resta nel giornale.</p><label>Data storno<input id=reverseDay type=date value="'+r[0]+'"></label>','Registra storno',()=>persist('reverse',{target:r[1],date:val('reverseDay')},0))
 }
 const inv=group.find(isInvoice)
 if(inv&&inv[10]!==false&&!reversed(inv)&&residual(inv)>0){
  bar.insertAdjacentHTML('beforeend','<button id=settle>Regola partita</button>')
  if(inv[10]&&creditable(inv).length){
   bar.insertAdjacentHTML('beforeend','<button id=credit>Nota di credito</button>')
   $('credit').onclick=()=>creditForm(inv[6])
  }
  $('settle').onclick=()=>settleInvoice(inv[6])
 }
}
function partyLedger(mode,id){
 const slot=mode===4?8:9
 const rs=all().filter(r=>r[slot]===String(id)&&r[0].startsWith(yearNow())&&(!$('month').value||r[0].slice(5,7)===$('month').value))
 let total=0
 modal((mode===4?people.Cliente:people.Fornitore)[id],table(['Data','Protocollo','Annotazioni','Dare','Avere','Progressivo periodo'],rs.map(r=>{total+=r[4];return [date(r[0]),voucher(r),esc(r[3]),...both(r[4]),money(total)]}),3))
}
function settleInvoice(id){
 const rs=all(),inv=rs.find(r=>r[6]==id),remain=residual(inv),sale=inv[2]==='2310'
 const options=rs.filter(r=>r[7].startsWith('Pagamento')&&r[6]<900000&&r[2]===inv[2]&&r[8]===inv[8]&&r[9]===inv[9]&&r[0]>=inv[0]&&!books.links?.[r[6]]&&r[4]*inv[4]<0&&Math.abs(r[4])<=remain)
 const attached=rs.filter(r=>books.links?.[r[6]]?.[0]===String(id))
 modal(inv[1]+' · '+partyName(inv),'<p>Documento del '+date(inv[0])+' · Residuo € '+money(remain)+'</p>'+
 (attached.length?table(['Data','Regolamento','Importo',''],attached.map(r=>[date(r[0]),voucher(r),money(Math.abs(r[4])),r[6]<900000&&!readonly&&!locked(r[0].slice(0,4))?act('Scollega',"persist('unlink',{payment:'"+r[6]+"'},10)"):''])):'')+
 (readonly||!remain||locked(yearNow())?'':'<h3>Nuovo movimento su Banca c/c</h3><div class=fields><label>Data<input id=paidDay type=date value="'+[selectedDay(),inv[0]].sort().pop()+'"></label><label>Importo €<input id=paidValue value="'+(remain/100).toFixed(2).replace('.',',')+'"></label><button class=primary id=payNow>'+(sale?'Registra incasso':'Registra pagamento')+'</button></div>'+
 (options.length?'<h3>Oppure collega un pagamento esistente</h3><p>Stessa anagrafica e importo compatibile. Controlla i riferimenti prima di abbinare.</p>'+table(['Data','Protocollo','Riferimento','Importo',''],options.map(r=>[date(r[0]),voucher(r),esc(r[3]),money(Math.abs(r[4])),act('Collega',"persist('allocate',{invoice:'"+id+"',payment:'"+r[6]+"'},10)")])):'')))
 if($('payNow'))$('payNow').onclick=()=>persist('pay',{invoice:String(id),date:val('paidDay'),value:cents(val('paidValue'))},10)
}
function stagedJanuary(day){
 return yearNow()==='2032'&&locked(2031)&&!locked(2032)&&day.startsWith('2033-01-')
}
// Project prior decisions in CSV order so later candidate indices match the engine.
function statementReviews(state,lines,review){
 const known=new Map(Object.entries(state.bank_ids||{}))
 const tagged=new Map([...known].map(([id,pos])=>[pos,id]))
 const byKey=new Map()
 const key=([d,n,v])=>JSON.stringify([d,n.trim().toLowerCase().replace(/\s+/gu,' '),v])
 let next=0
 function append(row){
  const k=key(row)
  if(!byKey.has(k))byKey.set(k,[])
  byKey.get(k).push([next++,row[1]])
 }
 ;(state.bank||[]).forEach(append)
 lines.forEach((row,i)=>{
  const [,note,value,id]=row
  if(id&&known.has(id))return
  const options=(byKey.get(key(row))||[]).filter(([pos])=>!id||!tagged.has(pos)).map(([pos,n])=>[pos,n,tagged.get(pos)])
  const same=options.length?review(i,note,value,options):undefined
  const target=same??next
  if(target===next)append(row)
  if(id){known.set(id,target);tagged.set(target,id)}
 })
}
// Semicolon CSV. A quoted field may contain separators and escaped quotes.
// Deliberately reject multiline records and incomplete quoting as a whole.
function parseStatement(raw){
 const rows=[]
 raw.replace(/^\uFEFF/,'').split(/\r\n|\n|\r/).forEach((line,index)=>{
  if(!line.trim())return
  const invalid=()=>{throw Error('Riga '+(index+1)+': verifica virgolette, colonne, data e importo. Nessun movimento importato.')}
  const fields=[],field=/(?:"((?:[^"]|"")*)"|([^";]*))(;|$)/y
  for(;;){
   const match=field.exec(line)
   if(!match||fields.length===4)invalid()
   fields.push(match[1]===undefined?match[2]:match[1].replace(/""/g,'"'))
   if(!match[3])break
  }
  if(!index&&/^data$/i.test(fields[0]))return
  const [day,note,amount,id]=fields
  if(fields.length<3||!note.trim()||!/^[-+]?\d{1,10}([.,]\d{1,2})?$/.test(amount.trim()))invalid()
  const date=day.trim().split('/').reverse().join('-')
  const value=(amount.trim().startsWith('-')?-1:1)*cents(amount.trim().replace(/^[+-]/,''))
  if(!value||!/^\d{4}-\d\d-\d\d$/.test(date)||!Number.isFinite(Date.parse(date))||new Date(date).toISOString().slice(0,10)!==date)invalid()
  rows.push([date,note,value,id?.trim()||null])
 })
 return rows
}
function bankForm(){
 modal('Importa estratto conto','<p>Banca c/c · 3205001. Dopo la chiusura 2031 puoi importare gennaio 2033 nel 2032 per abbinare dicembre. Incolla le righe oppure carica un CSV UTF-8 con tre colonne separate da punto e virgola e un quarto campo facoltativo per l’identificativo della banca. Importi in euro con segno, senza separatore delle migliaia.</p><input type=file id=fileBank accept=".csv,text/csv"><textarea id=statement aria-label="Estratto conto" rows=7 placeholder="Data;Descrizione;Importo&#10;02/03/2032;Incasso cliente;13475,00"></textarea><p id=summary></p><pre id=statementPreview style="max-height:12em;overflow:auto"></pre><div id=overlaps></div>','Importa',()=>{
 const lines=parse()
 const resolutions={}
 for(const field of $('overlaps').querySelectorAll('fieldset')){
  const choice=field.querySelector('select').value
  const pos=Number(field.querySelector('.candidate').value)
  const reference=field.querySelector('input').value.trim()
  if(!choice||!reference)return showError('Indica la decisione e il riferimento della verifica.')
  resolutions[field.dataset.row]={choice,pos,reference}
 }
 if(lines.length&&lines.every(r=>(r[0].startsWith(yearNow())||stagedJanuary(r[0]))&&r[1]&&r[2]))persist('import',{resolutions,lines:lines.map(r=>r.slice(0,3)),...(lines.some(r=>r[3])?{ids:lines.map(r=>r[3])}:{})},12)
 else showError('Verifica date, esercizio e importi. Nessuna riga importata.')
 })
 function parse(){
  try{return parseStatement($('statement').value)}
  catch(error){showError(error.message);return []}
 }
 function reviewRows(start=0){
  const container=$('overlaps')
  for(const field of [...container.children])if(+field.dataset.row>=start)field.remove()
  statementReviews(books,parse(),(i,note,value,options)=>{
    const candidates=options.map(([pos,n,id])=>'<option value="'+pos+'">'+pos+' · '+esc(n)+' · '+esc(id||'senza ID')+'</option>')
    if(i>=start){
     container.insertAdjacentHTML('beforeend','<fieldset data-row="'+i+'"><legend>Riga '+(i+1)+' · '+esc(note)+' · '+money(value)+'</legend><select aria-label="Decisione"><option value="">Verifica</option><option value="same">Stesso movimento</option><option value="distinct">Movimento distinto</option></select><select class=candidate aria-label="Movimento precedente">'+candidates.join('')+'</select><label>Riferimento verifica<input></label></fieldset>')
    }
    const field=container.querySelector('[data-row="'+i+'"]')
    if(field.querySelector('select').value==='same')return Number(field.querySelector('.candidate').value)
  })
 }
 $('overlaps').onchange=e=>{
  if(e.target.tagName==='SELECT')reviewRows(Number(e.target.closest('fieldset').dataset.row)+1)
 }
 $('statement').oninput=()=>{
  box.querySelector('.error')?.remove()
  const a=parse()
  $('statementPreview').textContent=a.map(([d,n,v,id])=>[d,n,money(v),id||'—'].join(' · ')).join('\n')
  $('commit').disabled=!a.length
  $('summary').textContent=a.length+' movimenti · Variazione € '+money(sum(a,r=>r[2]))
  reviewRows()
 }
 $('fileBank').onchange=async()=>{const file=$('fileBank').files[0];if(file){$('statement').value=await file.text();$('statement').oninput()}}
}
function distantBankMatch(day,posted){
 return day.slice(0,4)===posted.slice(0,4)&&Math.abs(Number(day.slice(5,7))-Number(posted.slice(5,7)))>1
}
function confirmBankMatch(pos,ref,posted){
 const day=books.bank[pos][0]
 const data={pos,ref}
 if(distantBankMatch(day,posted)){
  const reason=prompt('Date distanti: contabilità '+date(posted)+', estratto '+date(day)+'. Verifica i saldi intermedi e indica il motivo dello scarto.')
  if(!reason?.trim())return
  data.reason=reason.trim()
 }
 persist('match',data,12)
}
function bankChoice(pos){
 const [day,note,value]=books.bank[pos]
 const options=all().filter(r=>(r[0].startsWith(day.slice(0,4))||(day.slice(5,7)==='01'&&r[0].startsWith((+day.slice(0,4)-1)+'-12')))&&!reversed(r)&&!r[11]?.reverses&&r[2]==='3205001'&&r[4]===value&&!Object.values(books.matches||{}).includes(String(r[6])))
 options.sort((a,b)=>Math.abs(Date.parse(a[0])-Date.parse(day))-Math.abs(Date.parse(b[0])-Date.parse(day)))
 modal('Abbinamento bancario','<p>'+date(day)+' · '+esc(note)+' · € '+money(value)+'</p><p>Movimenti liberi di pari importo e segno, ordinati per vicinanza di data.</p>'+
 table(['Data','Protocollo','Descrizione','Importo',''],options.map(r=>[date(r[0]),voucher(r),esc(r[3]),money(r[4]),act('Conferma',"confirmBankMatch("+pos+",'"+r[6]+"','"+r[0]+"')")])) )
}
function closeYear(year,undo){
 modal((undo?'Riapri ':'Chiudi ')+year,'<p>'+(undo?'Rende nuovamente modificabile l’esercizio.':'Blocca le registrazioni e riporta i saldi patrimoniali e il risultato nell’esercizio successivo. Controlla prima le partite e gli abbinamenti.')+'</p><p>Simulazione gestionale. Nessuna stampa definitiva o trasmissione fiscale.</p>'+(undo?'':'<label>Solo esercitazione · motivo per chiudere con eccezioni (facoltativo)<input id=exerciseReason maxlength=500></label>'),undo?'Conferma riapertura':'Conferma chiusura',()=>{const reason=undo?prompt('Motivo della riapertura'):val('exerciseReason');if(reason!==null)persist(undo?'reopen':'close',{year,reason,exercise:!undo&&!!reason},14)})
}
function atDate(cutoff){
 const rows=all().filter(r=>r[0]<=cutoff)
 const cancelled=new Set(rows.map(r=>r[11]?.reverses).filter(Boolean))
 const reversed=r=>cancelled.has(r[1])
 const paid=new Map()
 const archived=new Map()
 for(const row of local)if(row[0]>cutoff&&row[11]?.removed)
  for(const [ref,allocation] of Object.entries(row[11].removed))archived.set(ref,allocation[0])
 for(const r of rows){
  if(reversed(r)||!['2310','4510'].includes(r[2]))continue
  const info=r[11]||{}
  const id=books.links?.[r[6]]?.[0]||archived.get(String(r[6]))||info.invoice||info.credit||info.allocations?.[r[6]]
  if(id)paid.set(id,(paid.get(id)||0)+Math.abs(r[4]))
 }
 const paidFor=r=>paid.get(String(r[6]))||0
 return {reversed,paidFor,residual:r=>Math.abs(r[4])-paidFor(r)}
}
function bookReport(y,m,rs,opening,match){
 const groups=groupByVoucher(rs)
 const filtered=groups.filter(g=>match(g.flat().concat(g.map(partyName),g[0][11]?.number||'')))
 const salesVat=r=>['5205045','5205046','5205047','5205048'].includes(r[2])
 const purchaseVat=r=>['2720005','2720006','2720007','2720008'].includes(r[2])
 const isTax=r=>salesVat(r)||purchaseVat(r)
 const tax=(g,fn)=>sum(g,r=>fn(r)?r[4]:0)
 const summary=(label,value)=>[label+' · €',money(value)]
 if(view===17)return monthlyReport(y,m,match,summary)
 if(view===15)return assetReport(y,match,summary)
 if(view===16)return adjustmentReport(y,match,summary)
 if(view===8||view===9||view===10){
  const sale=view===8
  const cutoff=y+'-'+(m||'12')+'-31'
  const {reversed,paidFor,residual}=atDate(cutoff)
  const current=atDate('9999-12-31')
  const source=view===10?groupByVoucher(all().filter(r=>r[0]<=cutoff)).filter(g=>match(g.flat().concat(g.map(partyName)))):filtered
  const docs=source.map(g=>g.find(r=>isInvoice(r)||(view!==10&&(r[11]?.credit||/^Storno · (Fattura|Nota di credito)/.test(r[7]))&&['2310','4510'].includes(r[2])))).filter(r=>r&&(view===10||r[2]===(sale?'2310':'4510')))
  const active=docs.filter(r=>!reversed(r))
  const pending=active.filter(r=>r[6]>=900000&&isInvoice(r))
  const open=side=>sum(pending.filter(r=>r[2]===side),residual)
  const cards=[['Documenti',docs.length],summary('Totale netto',view===10?sum(active,r=>Math.abs(r[4])):sum(docs,r=>(sale?1:-1)*r[4])),summary('Da incassare · prova',open('2310')),summary('Da pagare · prova',open('4510'))]
  const hint=(view===10?'Residui a fine periodo. Il mese filtra le righe per scadenza. ':'Periodo per data documento. ')+' Le fatture storiche Galactic non hanno legami di pagamento certi. “Da verificare” non significa insoluto. I residui di prova includono solo i nuovi documenti.'
  if(view===10){
   const list=docs.filter(r=>!reversed(r)&&(!m||(r[11]?.due||r[0]).startsWith(y+'-'+m))).sort((a,b)=>(a[11]?.due||'9999').localeCompare(b[11]?.due||'9999'))
   return {cards,hint,h:['Scadenza','Protocollo','Anagrafica','Totale €','Abbinato €','Residuo €','Stato a fine periodo','Residuo attuale €'],b:list.map(r=>{
    const due=r[11]?.due,rest=residual(r)
    return [due?date(due):'—',voucher(r),esc(partyName(r)),money(Math.abs(r[4])),money(paidFor(r)),r[6]<900000&&rest?'Da verificare':money(rest),act(rest?(r[6]<900000?'Verifica':paidFor(r)?'Parziale':'Aperta'):'Saldata','settleInvoice('+r[6]+')'),current.reversed(r)?'Stornata':r[6]<900000?'Da verificare':money(current.residual(r))]
   })}
  }
  const byKey=new Map(groups.map(g=>[key(g[0]),g]))
  return {cards,hint,h:['Data','Protocollo','Numero',sale?'Cliente':'Fornitore','Descrizione','Stato','IVA €','Totale €'],n:2,b:docs.reverse().map(r=>{
   const g=byKey.get(key(r)),v=tax(g,sale?salesVat:purchaseVat)*(sale?-1:1)
   return [date(r[0]),voucher(r),esc(r[11]?.number||'—'),esc(partyName(r)),esc(r[3]),r[11]?.reverses?'Storno '+esc(r[11].reverses):reversed(r)?'Stornata':r[11]?.credit?'Nota di credito':!residual(r)?'Saldata':r[6]<900000?'Da verificare':paidFor(r)?'Parziale':'Aperta',money(v),money((sale?1:-1)*r[4])]
  })}
 }
 if(view===11){
  const entries=filtered.filter(g=>/Fattura|Nota di credito/.test(g[0][7]))
  const debit=-sum(entries,g=>tax(g,salesVat)),credit=sum(entries,g=>tax(g,purchaseVat))
  const total=debit-credit
  return {cards:[['Documenti e storni',entries.length],summary('IVA a debito',debit),summary('IVA a credito',credit),summary(total>=0?'Debito periodo':'Credito periodo',Math.abs(total))],
   hint:'Registro ricostruito dalle scritture fattura. IVA netta delle rettifiche, compreso il reverse charge su entrambi i lati. Nessun credito pregresso o invio fiscale. La ricerca filtra anche i totali.',
   h:['Data','Registro','Protocollo','Anagrafica','Codici IVA','Base contabile €','Debito €','Credito €'],n:3,
   b:entries.map(g=>{
    const sale=g.some(r=>r[2]==='2310')
    return [date(g[0][0]),sale?'Vendite':'Acquisti',voucher(g[0]),esc(g.map(partyName).find(Boolean)||''),esc([...new Set(g.map(r=>r[5]).filter(Boolean))].join(', ')),money((sale?-1:1)*sum(g,r=>isTax(r)||['2310','4510'].includes(r[2])?0:r[4])),amount(-tax(g,salesVat)),amount(tax(g,purchaseVat))]
   })}
 }
 if(view===12){
  const links=books.matches||{},bankRows=rs.filter(r=>r[2]==='3205001')
  const matched=new Set(Object.values(links))
  const list=(books.bank||[]).map((r,i)=>[...r,i]).filter(r=>r[0].startsWith(y+(m?'-'+m:''))||((!m||m==='12')&&stagedJanuary(r[0])))
  const unpaired=bankRows.filter(r=>!reversed(r)&&!r[11]?.reverses&&!matched.has(String(r[6])))
  const lookup=new Map(all().map(r=>[String(r[6]),r]))
  const diff=sum(list.filter(r=>!stagedJanuary(r[0])),r=>r[2])-sum(bankRows,r=>r[4])
  const b=list.filter(match).map(([d,t,v,i])=>{
   const entry=lookup.get(links[i])
   const source=local.find(r=>r[2]==='3205001'&&r[11]?.statement===i&&!reversed(r))
   return [date(d),'Estratto',(stagedJanuary(d)?'Gennaio in attesa · ':'')+esc(t),entry?voucher(entry):source?voucher(source):'—',entry?'Abbinato'+(books.match_reasons?.[i]?' · '+esc(books.match_reasons[i]):distantBankMatch(d,entry[0])?' · Date distanti, verifica e riabbina':''):source?'Già registrato':'Da abbinare',readonly||locked(y)||(entry&&locked(entry[0].slice(0,4)))?'':entry?act('Scollega',"persist('unmatch',{pos:"+i+"},12)"):act('Abbina','bankChoice('+i+')')+(source||stagedJanuary(d)?'':' '+act('Ripartisci','splitForm('+i+')')),money(v)]
  })
  for(const r of unpaired.filter(match))b.push([date(r[0]),'Contabilità',esc(r[3]),voucher(r),'Senza estratto','',money(r[4])])
  return {cards:[['Righe estratto',list.length],['Abbinate',list.filter(r=>links[r[3]]).length],['Scritture libere',unpaired.length],summary('Differenza flussi',diff)],h:['Data','Origine','Descrizione','Protocollo','Stato','','Importo €'],b,n:1,hint:'Conto 3205001 · Differenza tra movimenti estratto e contabilità del periodo, esclusi i saldi iniziali. Abbina collega una scrittura esistente. Ripartisci registra un nuovo pagamento per una o più fatture della stessa anagrafica.'}
 }
 if(view===13){
  const balances={...opening}
  for(const r of rs)balances[r[2]]=(balances[r[2]]||0)+r[4]
  const rows=Object.entries(balances).filter(([,v])=>v)
  const economic=rows.filter(([c])=>income.includes(c)),capital=rows.filter(([c])=>!income.includes(c))
  const assets=sum(capital,r=>Math.max(r[1],0)),liabilities=sum(capital,r=>Math.max(-r[1],0)),result=-sum(economic,r=>r[1])
  const b=[]
  for(const [label,entries] of [['Stato patrimoniale',capital],['Conto economico',economic]]){
   for(const [c,v] of entries)if(match([c,accounts[c],label]))b.push([label,link(c),esc(accounts[c]),...both(v)])
  }
  return {cards:[summary('SP · saldi dare',assets),summary('SP · saldi avere',liabilities),summary('Risultato',result),summary('Squadratura',assets-liabilities-result)],h:['Sezione','Conto','Descrizione','Dare €','Avere €'],b,n:2,hint:'Saldi progressivi a fine periodo. Classificazione gestionale per natura del conto, senza riclassificazione civilistica. Seleziona un conto per aprire il mastrino.'}
 }
 const closed=books.closed||[]
 const years=Array.from($('year').options,o=>Number(o.value))
 return {cards:[['Esercizi',years.length],['Aperti',years.filter(x=>!locked(x)).length],['Bozze',new Set(local.filter(r=>!r[10]).map(key)).size],['Ultimo chiuso',closed.at(-1)||2030]],h:['Esercizio','Stato','Righe','Dare €','Avere €','Risultato €','Operazione'],hint:'Le aperture fino al 2031 sono nel giornale originale. Dal 2032 il riporto è calcolato e non duplica le scritture. Chiusura e riapertura riguardano solo la tua copia.',
 b:years.filter(x=>match([x])).map(x=>{
  const lines=all().filter(r=>r[0].startsWith(String(x)))
  const dr=sum(lines,r=>Math.max(0,r[4])),cr=sum(lines,r=>Math.max(0,-r[4]))
  return [x,locked(x)?'Chiuso':'Aperto',lines.length,money(dr),money(cr),money(-sum(lines,r=>income.includes(r[2])?r[4]:0)),readonly?'':closed.at(-1)===x?act('Riapri','closeYear('+x+',true)'):x===2031+closed.length&&x<=2032?act('Chiudi esercizio','closeYear('+x+',false)'):'—']
 })}
}

const assetCodes=['1510005','1510010','1510015','1515005','1520005','1520010']
function assetReport(y,match,summary){
 const entries=local.filter(r=>r[10]&&r[0].slice(0,4)<=y&&!reversed(r))
 const assets=entries.filter(r=>assetCodes.includes(r[2])&&r[4]>0&&['Prima nota di prova','Fattura di acquisto'].includes(r[7])&&match([...r,accounts[r[2]]]))
 let fund=0,current=0
 const b=assets.map(r=>{
  const charges=entries.filter(x=>x[11]?.asset===String(r[6])&&x[4]>0)
  const used=sum(charges,x=>x[4]),rest=r[4]-used,annual=charges.find(x=>x[0].startsWith(y))
  fund+=used;current+=annual?.[4]||0
  const action=annual?voucher(annual):!rest?'Completato':locked(y)||readonly?'—':act('Ammortizza','depreciate('+r[6]+','+rest+')')
  return [date(r[0]),voucher(r),esc(r[3]),link(r[2]),action,money(r[4]),money(annual?.[4]||0),money(used),money(rest)]
 })
 const cost=sum(assets,r=>r[4])
 return {cards:[summary('Costo storico',cost),summary('Quota anno',current),summary('Fondo',fund),summary('Valore netto',cost-fund)],
 hint:'Solo acquisti e righe di prima nota contabilizzati nella prova. Una riga per bene. Esclusi saldi storici aggregati e ammortamenti manuali. Conti disponibili · '+assetCodes.map(c=>c+' '+accounts[c]).join(' · '),
 h:['Data','Origine','Bene','Conto','Quota','Costo €','Anno €','Fondo €','Netto €'],b,n:4}
}
function depreciate(id,rest){
 const r=local.find(x=>x[6]===id),suffix=r[2].slice(2)
 modal('Ammortamento · '+r[1],'<p>'+esc(r[3])+' · Residuo € '+money(rest)+'</p><div class=fields><label>Aliquota annua simulata %<input id=rate inputmode=decimal></label><label>Quota effettiva €<input id=charge inputmode=decimal></label></div><p id=plan></p><p>Al 31/12/'+yearNow()+' · Dare 75'+suffix+' · Avere 16'+suffix+'. Calcolo sul costo originario, limitato al residuo. Per frazioni di anno modifica la quota prima di registrare.</p>','Registra quota',()=>{
 const value=cents(val('charge'))
 if(!value||value>rest)return showError('Verifica la quota e il residuo.')
 persist('depreciate',{source:String(id),value,date:yearNow()+'-12-31'},15)
 })
 const preview=()=>{$('plan').textContent='Nuovo valore netto € '+money(rest-(cents(val('charge'))||0))}
 $('charge').oninput=()=>{$('rate').value='';preview()}
 $('rate').oninput=()=>{
 const rate=cents(val('rate'))
 $('charge').value=rate&&rate<=10000?(Math.min(rest,Math.round(r[4]*rate/10000))/100).toFixed(2).replace('.',','):''
 preview()
 }
}
function adjustmentReport(y,match,summary){
 const rows=local.filter(r=>r[10]&&!reversed(r))
 const list=rows.filter(r=>r[11]?.kind&&r[2]===adjustAccounts[r[11].kind]&&r[0].startsWith(y)&&match(r))
 const b=list.map(r=>{
 const a=r[11],release=rows.find(x=>x[11]?.release===r[1]),next=+y+1
 const action=release?voucher(release):readonly?'—':locked(next)||!$('year').querySelector('option[value="'+next+'"]')?'Apri '+next:act('Giroconto','releaseForm('+r[6]+')')
 return [voucher(r),a.kind,esc(r[3]),date(a.start)+' – '+date(a.end),a.days+' / '+a.span,action,money(a.total),money(Math.abs(r[4]))]
 })
 return {cards:Object.keys(adjustAccounts).map(k=>summary(k,sum(list.filter(r=>r[11].kind===k),r=>Math.abs(r[4])))),
 hint:'Assestamenti della prova al 31 dicembre. Dopo la chiusura torna su questo esercizio per registrare il giroconto al 1° gennaio o, in caso di sostituzione, alla data dello storno. I protocolli aprono le scritture.',
 h:['Protocollo','Tipo','Descrizione','Periodo','Giorni','Anno seguente','Totale €','Quota €'],b,n:2}
}
const adjustAccounts={'Rateo attivo':'3305005','Rateo passivo':'5505005','Risconto attivo':'3310005','Risconto passivo':'5510005'}
function releaseForm(id){
 const r=local.find(x=>x[6]===id)
 const releases=new Set(local.filter(x=>x[11]?.release===r[1]).map(x=>x[1]))
 const effective=local.filter(x=>releases.has(x[11]?.reverses)).reduce((d,x)=>d>x[0]?d:x[0],(+r[0].slice(0,4)+1)+'-01-01')
 modal('Giroconto · '+r[1],'<p>'+esc(r[3])+' · Scrittura inversa di € '+money(Math.abs(r[4]))+' al '+date(effective)+'</p>','Registra giroconto',()=>persist('release',{target:r[1],date:effective},16))
}
function adjustForm(){
 const y=+yearNow()
 modal('Assestamento al 31/12/'+y,'<div class=fields><label>Tipo<select id=kind>'+opts(Object.fromEntries(Object.keys(adjustAccounts).map(k=>[k,k])))+'</select></label><label>Dal<input type=date id=fromDay value="'+y+'-12-01"></label><label>Al<input type=date id=toDay value="'+(y+1)+'-01-31"></label><label>Totale periodo €<input id=totalPeriod inputmode=decimal></label><label>Conto economico<input id=economic list=list></label><label>Descrizione<input id=memo maxlength=150></label></div><p id=plan></p><p>Giorni effettivi, estremi inclusi. Rateo per la parte maturata, risconto per quella futura. Simulazione senza IVA.</p>','Registra assestamento',()=>{
 const data=preview()
 if(data&&data.note)persist('adjust',data,16)
 else showError('Verifica periodo, importo, conto e descrizione.')
 })
 function preview(){
 const start=val('fromDay'),end=val('toDay'),kind=val('kind'),code=val('economic'),total=cents(val('totalPeriod'))
 const span=(Date.parse(end)-Date.parse(start))/86400000+1,tail=(Date.parse(end)-Date.parse(y+'-12-31'))/86400000
 const days=kind.startsWith('Rateo')?span-tail:tail
 const quota=Math.round(total*days/span)
 if(!start.startsWith(y+'-')||!end.startsWith((y+1)+'-')||!quota||!income.includes(code)){
 $('plan').textContent='Indica il periodo a cavallo dei due esercizi, il totale e un conto economico.';return
 }
 const pair=[adjustAccounts[kind],code]
 if(kind.endsWith('passivo'))pair.reverse()
 $('plan').textContent=days+' / '+span+' giorni · € '+money(quota)+' · Dare '+pair[0]+' '+accounts[pair[0]]+' · Avere '+pair[1]+' '+accounts[pair[1]]
 return {start,end,kind,code,total,note:val('memo')}
 }
 box.oninput=preview;preview()
}
