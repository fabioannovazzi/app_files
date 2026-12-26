// Read the uncompressed XML locally. Only the confirmed accounting fields are saved.
function readInvoiceXML(raw,sale){
 const check=(ok,msg='XML incompleto o non supportato')=>{if(!ok)throw Error(msg)}
 check(raw.length<=2000000&&!/<!DOCTYPE|<!ENTITY/i.test(raw),'XML troppo grande o con dichiarazioni non ammesse')
 const doc=new DOMParser().parseFromString(raw,'application/xml')
 const nodes=(root,key)=>Array.from(root.getElementsByTagNameNS('*',key))
 const one=(root,key)=>{const found=nodes(root,key);check(found.length===1,'Verifica il campo '+key);return found[0]}
 const field=(root,key)=>one(root,key).textContent.trim()
 const euro=s=>{check(/^\d{1,10}(?:\.\d{1,2}0*)?$/.test(s),'Importo XML non supportato');return cents(s.replace(/(\.\d\d)0+$/,'$1'))}
 check(doc.documentElement.localName==='FatturaElettronica'&&!nodes(doc,'parsererror').length)
 const body=one(doc,'FatturaElettronicaBody'),header=one(doc,'FatturaElettronicaHeader')
 const general=one(body,'DatiGeneraliDocumento'),type=field(general,'TipoDocumento')
 check(['TD01','TD24'].includes(type)&&field(general,'Divisa')==='EUR','Sono ammesse fatture TD01 e TD24 in euro')
 check(!['DatiRitenuta','DatiBollo','DatiCassaPrevidenziale','Arrotondamento','Natura','SpeseAccessorie'].some(k=>nodes(body,k).length)&&nodes(body,'EsigibilitaIVA').every(x=>x.textContent.trim()==='I'),'Regime IVA o rettifiche non gestiti. Inserisci manualmente.')
 const identity=tag=>{
 const role=nodes(header,tag)
 if(!role.length)return ''
 const id=nodes(one(header,tag),'IdFiscaleIVA')
 if(!id.length)return ''
 check(id.length===1)
 return (field(id[0],'IdPaese')+field(id[0],'IdCodice')).toUpperCase()
 }
 const seller=identity('CedentePrestatore'),buyer=identity('CessionarioCommittente')
 const entity=one(one(header,sale?'CessionarioCommittente':'CedentePrestatore'),'Anagrafica')
 const party=nodes(entity,'Denominazione').length?field(entity,'Denominazione'):field(entity,'Nome')+' '+field(entity,'Cognome')
 const number=field(general,'Numero'),date=field(general,'Data'),total=euro(field(general,'ImportoTotaleDocumento'))
 check(party&&party.length<=180&&number&&number.length<=40&&total>0)
 const goods=one(body,'DatiBeniServizi')
 const detail=nodes(goods,'DettaglioLinee')
 check(detail.length>0&&!nodes(general,'ScontoMaggiorazione').length,'Servono righe di dettaglio senza sconti globali')
 const totals=new Map()
 for(const row of detail){
 const rate=Number(field(row,'AliquotaIVA'))
 totals.set(rate,(totals.get(rate)||0)+euro(field(row,'PrezzoTotale')))
 }
 const items=nodes(goods,'DatiRiepilogo').map(r=>{
 const base=euro(field(r,'ImponibileImporto')),tax=euro(field(r,'Imposta')),rate=Number(field(r,'AliquotaIVA'))
 check(base>0&&[4,5,10,22].includes(rate)&&Math.round(base*rate/100)===tax,'Controlla aliquota e imposta dei riepiloghi IVA')
 return {base,tax,rate:String(rate)}
 })
 check(items.length&&items.length<=20&&sum(items,r=>r.base+r.tax)===total,'Totale documento diverso dai riepiloghi IVA')
 for(const item of items)totals.set(+item.rate,(totals.get(+item.rate)||0)-item.base)
 check([...totals.values()].every(n=>n===0),'Dettaglio e riepiloghi IVA non coincidono')
 const payments=nodes(body,'DettaglioPagamento')
 check(payments.length<=1&&(!payments.length||euro(field(payments[0],'ImportoPagamento'))===total),'Rate o pagamento non coincidente con il totale')
 let due=nodes(body,'DataScadenzaPagamento').length?field(body,'DataScadenzaPagamento'):date
 const terms={basis:nodes(body,'DataScadenzaPagamento').length?'explicit':'proposed',days:0,start:date}
 if(nodes(body,'GiorniTerminiPagamento').length){
 const days=field(body,'GiorniTerminiPagamento')
 check(/^\d{1,4}$/.test(days))
 terms.start=field(body,'DataRiferimentoTerminiPagamento')
 terms.days=Number(days)
 const start=new Date(terms.start+'T00:00:00Z')
 check(Number.isFinite(start.getTime())&&start.toISOString().slice(0,10)===terms.start,'Data di riferimento non valida')
 start.setUTCDate(start.getUTCDate()+Number(days))
 const calculated=start.toISOString().slice(0,10)
 check(terms.basis!=='explicit'||due===calculated,'Scadenza e termini non coincidono')
 due=calculated;terms.basis='relative'
 }
 check(date.startsWith(yearNow()+'-')&&due>=date,'Seleziona l’esercizio della fattura e controlla la scadenza')
 check(detail.length<=20,'Oltre 20 righe di dettaglio. Richiesta verifica manuale.')
 const lines=detail.map(r=>({line:field(r,'NumeroLinea'),description:field(r,'Descrizione'),base:euro(field(r,'PrezzoTotale')),rate:String(Number(field(r,'AliquotaIVA')))}))
 return {number,date,due,items,party,type,total,seller,buyer,terms,detail:lines}
}
function xmlForm(sale){
 const registration=typeof retainedBooks!=='undefined'&&retainedBooks?'<p>Prima di salvare la bozza registra l’originale nella copia locale con orbita_local.register_xml.</p>':''
 modal('Importa XML · '+(sale?'Vendite':'Acquisti'),registration+'<p>FatturaPA TD01 o TD24 in euro, IVA immediata 4, 5, 10 o 22%. Un documento per file, massimo 2 MB. Il file resta sul dispositivo.</p><label>File XML<input id=xmlFile type=file accept=".xml"></label><label>Oppure incolla XML<textarea id=xmlText rows=6 style="width:100%"></textarea></label>','Controlla documento',async()=>{
 try{
 const file=$('xmlFile').files[0]
 if(file&&file.size>2000000)throw Error('Limite di 2 MB')
 if(file&&val('xmlText'))throw Error('Usa il file oppure il testo')
 const raw=file?new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()):val('xmlText')
 if(!box.open||!$('xmlText'))return
 invoiceForm(sale,readInvoiceXML(raw,sale))
 }catch(e){showError(e.message)}
 })
}
function fillXML(xml,preview){
 $('issued').value=xml.date;$('numberDoc').value=xml.number;$('due').value=xml.due
 $('due').readOnly=xml.terms.basis!=='proposed'
 $('memo').value=('XML '+xml.type+' · '+xml.number+' · '+xml.party).slice(0,150)
 for(const id of ['issued','numberDoc'])$(id).readOnly=true
 $('items').innerHTML=''
 for(const item of xml.detail){
 $('addItem').click()
 const row=$('items').lastElementChild
 row.insertAdjacentHTML('afterbegin','<span>'+esc(item.line)+' · '+esc(item.description)+'</span>')
 const input=row.querySelector('.base');input.value=(item.base/100).toFixed(2);input.readOnly=true
 const select=row.querySelector('select');select.value=item.rate;select.disabled=true
 row.querySelector('button').remove()
 }
 $('addItem').hidden=true
 box.querySelector('h2').insertAdjacentHTML('afterend','<p><b>'+esc(xml.party)+'</b> · '+esc(xml.seller)+' → '+esc(xml.buyer)+' · Identità non verificata · '+xml.type+' · € '+money(xml.total)+'</p><p>Seleziona la corrispondente anagrafica Galactic e verifica i conti. Un conto per riga. IVA arrotondata per aliquota. Senza scadenza si propone la data documento.</p>')
 box.querySelector('h2').insertAdjacentHTML('afterend','<details><summary>Dettaglio XML</summary>'+xml.detail.map(r=>'<p>'+esc(r.line)+' · '+esc(r.description)+' · '+money(r.base)+' · IVA '+esc(r.rate)+'%</p>').join('')+'</details>')
 preview()
}
function creditable(inv){
 return local.filter(r=>r[1]===inv[1]&&income.includes(r[2])&&/^[AV]0(00|04|05|10|22)$/.test(r[5])).map(r=>{
 const used=sum(local.filter(x=>x[11]?.line===String(r[6])&&x[2]===r[2]&&!reversed(x)),x=>Math.abs(x[4]))
 return {r,used,left:Math.abs(r[4])-used}
 }).filter(x=>x.left>0)
}
function creditForm(id){
 const inv=local.find(x=>x[6]===id),lines=creditable(inv)
 modal('Nota di credito · '+inv[1],'<p>'+esc(partyName(inv))+' · Residuo € '+money(residual(inv))+'</p><label>Riga originale<select id=sourceLine>'+lines.map(({r,left},i)=>'<option value="'+i+'">'+(i+1)+' · '+esc(accounts[r[2]])+' · '+esc(r[5])+' · € '+money(left)+'</option>').join('')+'</select></label><div class=fields><label>Data<input id=ncDate type=date value="'+[inv[0],selectedDay()].sort().pop()+'"></label><label>Numero nota<input id=ncNumber maxlength=40></label><label>Imponibile €<input id=ncBase inputmode=decimal></label><label>Motivo<input id=reason maxlength=150></label></div><p id=ncPlan></p>','Contabilizza nota',()=>{
 const {r}=lines[+val('sourceLine')]
 if(!val('ncDate').startsWith(yearNow()+'-')||locked(yearNow())||val('ncDate')<inv[0])return showError('Scegli una data valida nell’esercizio aperto selezionato.')
 persist('credit',{invoice:String(id),line:String(r[6]),date:val('ncDate'),base:cents(val('ncBase')),number:val('ncNumber'),note:val('reason')},10)
 })
 function preview(){
 const {r,used,left}=lines[+val('sourceLine')],base=cents(val('ncBase')),rate=Number(r[5].slice(1))
 const offset=inv[11]?.tax_offsets?.[r[6]]||0
 const vat=Math.round((offset+used+base)*rate/100)-Math.round((offset+used)*rate/100)
 const rest=residual(inv)-base-vat
 $('ncPlan').textContent='IVA € '+money(vat)+' · Totale nota € '+money(base+vat)+' · Nuovo residuo € '+money(rest)
 $('commit').disabled=!base||base>left||rest<0||!val('ncNumber')||!val('reason')
 }
 $('sourceLine').onchange=()=>{$('ncBase').value=(lines[+val('sourceLine')].left/100).toFixed(2);preview()}
 box.oninput=preview;$('sourceLine').onchange()
}
function splitForm(pos){
 const [day,note,value]=books.bank[pos],side=value>0?'2310':'4510'
 let intended=[]
 const required=typeof retainedBooks!=='undefined'&&retainedBooks
 const reference=required?'<label>Riferimento istruzione<input id=remittance data-testid="remittance-reference" maxlength=128 required></label><p>Inserisci le quote indicate nella disposizione per ciascuna fattura.</p>':''
 const refs=books.statement_history?.[pos]||[]
 const prior=new Set(local.filter(r=>r[11]?.statement===pos||refs.includes(String(r[6]))).map(r=>r[1]))
 const effective=local.filter(r=>prior.has(r[11]?.reverses)).reduce((d,r)=>d>r[0]?d:r[0],day)
 const docs=all().filter(r=>isInvoice(r)&&r[2]===side&&r[0]<=effective&&!reversed(r)&&residual(r)>0)
 const party=r=>r[value>0?8:9]
 const choices=Object.fromEntries(docs.map(r=>[party(r),partyName(r)]))
 modal('Ripartisci e contabilizza','<p>'+date(day)+(effective!==day?' · Contabilizzazione al '+date(effective):'')+' · '+esc(note)+' · € '+money(value)+'</p><p>Genera una nuova scrittura e abbina la banca. Se il pagamento è già in contabilità usa Abbina. Verifica le fatture storiche prima di procedere.</p><label>Anagrafica<select id=splitParty><option value="">Scegli…</option>'+opts(choices)+(value<0?'<option value="*">Bonifico cumulativo · più fornitori</option>':'')+'</select></label>'+reference+'<div id=shares></div><p id=remaining></p>','Registra e abbina',()=>persist('split',{pos,parts:parts(),...(required?{instruction:{reference:val('remittance').trim(),parts:intended}}:{}),batch:val('splitParty')==='*'},12))
 const parts=()=>Array.from($('shares').querySelectorAll('input')).filter(x=>x.value.trim()).map(x=>({invoice:x.dataset.invoice,value:cents(x.value.trim())}))
 function preview(){
 const rows=parts(),left=Math.abs(value)-sum(rows,r=>r.value)
 $('remaining').textContent='Ancora da assegnare € '+money(left)
 $('commit').disabled=(required&&!val('remittance').trim())||left!==0||rows.some(x=>!x.value||x.value>residual(docs.find(r=>String(r[6])===x.invoice)))
 }
 $('splitParty').onchange=()=>{
 intended=[]
 const group=docs.filter(r=>val('splitParty')==='*'||party(r)===val('splitParty')).sort((a,b)=>Number(a[6]<900000)-Number(b[6]<900000)||a[0].localeCompare(b[0]))
 $('shares').innerHTML=table(['Data','Documento','Residuo €','Assegna €'],group.map(r=>[date(r[0]),esc(partyName(r))+' · '+esc(r[1])+' · '+esc(r[11]?.number||'storico da verificare'),money(residual(r)),'<input inputmode=decimal aria-label="Quota '+esc(r[1])+'" data-invoice="'+esc(r[6])+'">']))
 preview()
 }
 if(required)$('remittance').oninput=preview
 $('shares').oninput=()=>{intended=parts();preview()};preview()
}
function monthlyReport(y,m,match,summary){
 const rows=all(),metrics=(year,month)=>{
 const period=rows.filter(r=>r[0].startsWith(year+'-'+month))
 const economic=period.filter(r=>income.includes(r[2])),bank=period.filter(r=>r[2]==='3205001')
 const profit=-sum(economic,r=>r[4]),cash=sum(bank,r=>r[4])
 return {profit,cash,positive:-sum(economic.filter(r=>r[4]<0),r=>r[4]),negative:sum(economic.filter(r=>r[4]>0),r=>r[4])}
 }
 const lastMonth=rows.reduce((n,r)=>r[0].startsWith(y)?Math.max(n,Number(r[0].slice(5,7))):n,0)
 const months=Array.from({length:lastMonth},(_,i)=>String(i+1).padStart(2,'0')).filter(k=>(!m||k===m)&&match([$('month').options[+k].text,k]))
 const prior=months.length>0&&rows.some(r=>r[0].startsWith(String(+y-1)))
 const list=months.map(k=>({k,...metrics(y,k),last:metrics(+y-1,k).profit}))
 const result=sum(list,r=>r.profit),previous=sum(list,r=>r.last)
 return {cards:[summary('Risultato '+y,result),['Risultato '+(+y-1)+' · €',prior?money(previous):'—'],['Variazione · €',prior?money(result-previous):'—'],summary('Flusso banca',sum(list,r=>r.cash))],
 hint:(lastMonth?'Confronto sugli stessi mesi fino a '+$('month').options[lastMonth].text+' '+y+'. ':'Nessun movimento annuale. ')+'Sono incluse rettifiche e chiusure. I mesi intermedi senza movimenti valgono zero. Seleziona il mese per analizzare i conti. Il flusso riguarda solo la banca 3205001.',
 h:['Mese','CE avere €','CE dare €','Risultato €','Anno prec. €','Differenza €','Flusso banca €'],n:6,
 b:list.map(r=>[act($('month').options[+r.k].text,"openMonth('"+r.k+"')"),money(r.positive),money(r.negative),money(r.profit),prior?money(r.last):'—',prior?money(r.profit-r.last):'—',money(r.cash)])}
}
function openMonth(k){
 $('month').value=k
 const totals=new Map()
 for(const r of all())if(r[0].startsWith(yearNow()+'-'+k)&&(income.includes(r[2])||r[2]==='3205001'))totals.set(r[2],(totals.get(r[2])||0)+r[4])
 modal($('month').options[+k].text+' '+yearNow(),'<p>Movimenti netti del mese. Seleziona un conto per il mastrino.</p>'+table(['Conto','Descrizione','Dare €','Avere €'],Array.from(totals,([code,v])=>[link(code),esc(accounts[code]),...both(v)]),2))
 render()
}
