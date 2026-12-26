;(()=>{
 const lessons=[
  ['Controlla l’IVA di gennaio','Leggi il registro e verifica il saldo senza modificare i dati.',11,'01',
   'Apri IVA, seleziona gennaio 2032 e confronta IVA a debito e a credito. Inserisci qui la differenza in euro.',
   'Leggi il registro IVA di gennaio 2032. Indicami debito, credito, differenza e numero di documenti. Spiega il calcolo. Non modificare nulla.'],
  ['Registra due fatture','Dalla bozza alla prima nota per Cliente 1.',8,'03',
   'In Vendite crea VERA-01 e VERA-02 per Cliente 1. Data e scadenza 01/03/2032, descrizione Mele, conto 5805005, imponibile 100 € e IVA 10% ciascuna. Salva ogni bozza, apri il protocollo in Bozze e scegli Contabilizza.',
   'Controlla Vendite e Bozze prima di procedere. Prepara solo le fatture mancanti VERA-01 e VERA-02 per Cliente 1, data e scadenza 01/03/2032, Mele, conto 5805005, imponibile 100 € ciascuna e IVA 10%. Mostrami le scritture in bozza. Dopo la mia conferma contabilizzale e verifica le scadenze.'],
  ['Rettifica un reso','Collega una nota di credito alla prima fattura.',8,'03',
   'In Vendite apri il protocollo di VERA-01, seleziona Nota di credito e inserisci NC-VERA, 01/03/2032, imponibile 20 €, motivo Reso. Verifica i 2 € di IVA. Contabilizza e controlla Scadenze.',
   'Verifica che NC-VERA non esista. Prepara sulla fattura VERA-01 una nota di credito NC-VERA del 01/03/2032 per reso di 20 € imponibili. Mostrami IVA e residuo. Dopo la mia conferma contabilizza la nota e verifica il registro IVA.'],
  ['Abbina un incasso','Ripartisci una sola riga di banca su due fatture.',12,'03',
   'In Banca scegli Importa estratto. Incolla la riga qui sotto una sola volta. Scegli Importa, poi Ripartisci e Cliente 1. Assegna 88 € a VERA-01 e 62 € a VERA-02. Scegli Registra e abbina.',
   'Controlla se esiste già l’incasso VERA-INC. Se manca, importa in Banca la riga 02/03/2032;VERA-INC;150,00 . Ripartisci su Cliente 1, prima salda VERA-01 e assegna il resto a VERA-02. Mostrami il piano e attendi la mia conferma prima di registrare e abbinare. Verifica la differenza bancaria.'],
  ['Spiega il risultato','Riconcilia saldo cliente, IVA, utile e banca.',17,'03',
   'Apri il dettaglio di marzo in Analisi mensile, poi controlla IVA, Banca e Scadenze. Inserisci il residuo complessivo delle due fatture. Verifica anche il risultato di marzo.',
   'Senza scrivere nulla, riconcilia le due fatture VERA-01 e VERA-02 con NC-VERA e VERA-INC. Mostrami il residuo per fattura, il risultato economico di marzo 2032, il flusso banca e il saldo IVA. Spiega perché incasso e risultato differiscono. Cita i protocolli.']
 ]
 const get=id=>document.getElementById(id)
 if(get('lessons')){
  if(readonly)get('directions').textContent='Profilo revisore · Puoi svolgere il controllo IVA e consultare i passaggi successivi. Le registrazioni richiedono il ruolo Contabile.'
  get('lessons').innerHTML=lessons.map(([title,desc],i)=>'<a href="/orbita/lab#'+(i+1)+'"><span>0'+(i+1)+'</span><span>'+title+'<small>'+desc+'</small></span><span>→</span></a>').join('')
  return
 }
 const panel=get('training')
 if(!panel)return
 document.title='Orbita · Laboratorio di Vera'
 get('reset').textContent='Ripristina laboratorio'
 const reset=get('reset').onclick
 get('reset').onclick=()=>{reset();box.querySelector('h2').textContent='Ripristinare il laboratorio?';box.querySelector('p').textContent='Elimini tutte le prove del laboratorio. La tua Galactic personale resta invariata.'}
 const answer=id=>{const raw=val(id).replace(/\s*€$/,'');return cents(/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(raw)?raw.replaceAll('.',''):raw)}
 function check(n){
 const active=local.filter(r=>r[10]&&!reversed(r))
 const march=active.filter(r=>r[0].startsWith('2032-03'))
 const lines=r=>march.filter(x=>x[1]===r[1])
 const find=num=>march.find(r=>isInvoice(r)&&r[11]?.number===num&&r[0]==='2032-03-01'&&r[11].due===r[0]&&people.Cliente[r[8]]==='Cliente 1'&&r[4]===11000&&lines(r).some(x=>x[2]==='5805005'&&x[4]===-10000&&x[5]==='V010'))
 const a=find('VERA-01'),b=find('VERA-02')
 if(n===1){
 const january=groupByVoucher(all().filter(r=>r[0].startsWith('2032-01'))).filter(g=>/Fattura|Nota di credito/.test(g[0][7])).flat()
 const debit=-sum(january.filter(r=>/^520504[5-8]$/.test(r[2])),r=>r[4])
 const credit=sum(january.filter(r=>/^272000[5-8]$/.test(r[2])),r=>r[4])
 return january.length&&answer('answer')===Math.abs(debit-credit)?'Gennaio verificato · '+money(debit)+' − '+money(credit)+' = '+money(debit-credit)+' €':null
 }
 if(!a||!b)return null
 if(n===2)return 'Due fatture contabilizzate · 220 €'
 const nc=march.find(r=>r[11]?.credit===String(a[6])&&r[11].number==='NC-VERA'&&r[4]===-2200&&r[0]===a[0]&&lines(r).some(x=>x[2]==='5205045'&&x[4]===200))
 if(!nc)return null
 if(n===3)return 'Nota collegata · 20 € + 2 € IVA'
 const pos=(books.bank||[]).findIndex(r=>r[0]==='2032-03-02'&&r[1]==='VERA-INC'&&r[2]===15000)
 const inc=march.find(x=>String(x[6])===books.matches?.[pos]&&x[2]==='3205001'&&x[4]===15000)
 if(!inc||residual(a)!==0||residual(b)!==4800||![a,b].every(inv=>lines(inc).some(r=>books.links?.[r[6]]?.[0]===String(inv[6])&&r[4]===(inv===a?-8800:-6200))))return null
 if(n===4)return 'Incasso abbinato · 88 € + 62 €'
 if(answer('answer')!==4800||answer('profit')!==18000)return null
 const posted=all().filter(r=>r[0].startsWith('2032-03'))
 if(sum(posted.filter(r=>income.includes(r[2])),r=>r[4])!==-18000||sum(posted.filter(r=>r[2]==='3205001'),r=>r[4])!==15000)return null
 return 'Prova completata · 180 € + 18 € IVA − 150 € incassati = 48 €'
 }
 function show(){
 const n=/^#[1-5]$/.test(location.hash)?Number(location.hash.slice(1)):1
 const [title,,tab,month,steps,prompt]=lessons[n-1]
 const ask=n===1||n===5
 panel.innerHTML='<p class=eyebrow>Laboratorio separato · '+n+' / 5'+(readonly?' · Sola lettura':'')+'</p><h2>'+title+'</h2><p>'+steps+'</p>'+
 (n===4?'<p><code>02/03/2032;VERA-INC;150,00</code></p>':'')+
 '<div class=lab-controls><button class=primary id=copyPrompt>Copia per Vera</button><button id=focusLesson>Apri sezione</button><a href="/orbita">Indice</a>'+(n>1?'<a href="#'+(n-1)+'">← Indietro</a>':'')+(n<5?'<a href="#'+(n+1)+'">Avanti →</a>':'')+'</div>'+
 '<details><summary>Leggi la richiesta per Vera</summary><textarea id=promptText readonly></textarea></details><div class=lab-controls>'+
 (ask?'<label>'+(n===1?'IVA netta':'Residuo')+' € <input id=answer inputmode=decimal placeholder="0,00"></label>':'')+
 (n===5?'<label>Risultato € <input id=profit inputmode=decimal></label>':'')+
 '<button id=verify>Verifica</button><output id=feedback aria-live=polite></output></div>'
 get('promptText').value='@Vera usa solo la scheda Chrome del laboratorio di Orbita su https://mparanza.com/orbita/lab#'+n+' per Galactic Apple Factory. Non usare la copia personale, altri gestionali o API. Non ripristinare dati. Se non hai accesso al browser, fermati. '+(readonly&&n>1?'Descrivi i passaggi di questo esercizio senza scrivere nulla. '+title:prompt)
 get('copyPrompt').onclick=async()=>{
 try{await navigator.clipboard.writeText(get('promptText').value);get('copyPrompt').textContent='Copiato · Incolla in Vera'}
 catch{panel.querySelector('details').open=true;get('promptText').select();get('copyPrompt').textContent='Selezionato · Copia manualmente'}
 }
 function verify(explicit){
 const result=check(n)
 get('feedback').className=result?'ok':''
 get('feedback').textContent=result|| (explicit?(n===1?'Controlla gennaio 2032 e sottrai il credito dal debito.':'Controlla gli esercizi precedenti, i numeri documento e gli importi di marzo.'): 'In attesa di verifica')
 }
 window.refreshGuide=()=>verify(false)
 panel.oninput=window.refreshGuide
 get('verify').onclick=()=>verify(true)
 get('focusLesson').onclick=()=>{get('year').value='2032';go(tab);get('month').value=month;render()}
 get('focusLesson').click()
 }
 window.addEventListener('hashchange',show)
 show()
})()
