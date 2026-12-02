(() => {
  const id = "vera-astra-62-massimaria";
  const comparison = window.fiscalBenchmarkComparison;
  const outcomes = window.fiscalBenchmarkOutcomes;
  const registers = window.fiscalBenchmarkPointRegisters;
  const scores = {
    "E26-01": {"content":[8,10,false],"coverage":[2,8,true],"citations":[4,null,true]},
    "E26-02": {"content":[10,13,false],"coverage":[3,10,true],"citations":[4,null,true]},
    "E26-03": {"content":[5,6,false],"coverage":[1,5,true],"citations":[3,null,true]},
    "E26-04": {"content":[12,12,false],"coverage":[5,12,true],"citations":[5,null,true]},
    "E26-05": {"content":[6,7,false],"coverage":[4,6,true],"citations":[3,null,true]},
    "E26-06": {"content":[7,7,false],"coverage":[6,7,true],"citations":[10,null,true]},
    "E26-07": {"content":[5,9,false],"coverage":[3,5,true],"citations":[3,null,true]},
    "E26-08": {"content":[10,10,false],"coverage":[3,10,true],"citations":[3,null,true]},
    "E26-09": {"content":[14,15,false],"coverage":[4,14,true],"citations":[3,null,true]},
    "E26-10": {"content":[10,12,false],"coverage":[2,10,true],"citations":[3,null,true]},
    "E26-B02-01": {"content":[10,10,false],"coverage":[4,10,true],"citations":[6,null,true]},
    "E26-B02-02": {"content":[7,8,false],"coverage":[6,7,true],"citations":[8,null,true]},
    "E26-B02-03": {"content":[6,6,false],"coverage":[2,6,true],"citations":[2,null,true]},
    "E26-B02-04": {"content":[6,7,false],"coverage":[1,6,true],"citations":[3,null,true]},
    "E26-B02-05": {"content":[5,7,false],"coverage":[2,5,true],"citations":[2,null,true]},
    "E26-B02-06": {"content":[4,7,false],"coverage":[2,4,true],"citations":[5,null,true]},
    "E26-B02-07": {"content":[6,6,false],"coverage":[2,6,true],"citations":[2,null,true]},
    "E26-B02-08": {"content":[6,6,false],"coverage":[5,6,true],"citations":[5,null,true]},
    "E26-B02-09": {"content":[4,5,false],"coverage":[2,4,true],"citations":[2,null,true]},
    "E26-B02-10": {"content":[7,7,false],"coverage":[2,7,true],"citations":[2,null,true]},
    "E26-B02-11": {"content":[13,13,false],"coverage":[1,13,true],"citations":[1,null,true]},
    "E26-B02-12": {"content":[7,7,false],"coverage":[4,7,true],"citations":[5,null,true]},
    "E26-B02-13": {"content":[5,5,false],"coverage":[2,5,true],"citations":[2,null,true]},
    "E26-B02-14": {"content":[4,4,false],"coverage":[2,4,true],"citations":[3,null,true]},
    "E26-B02-15": {"content":[8,8,false],"coverage":[6,8,true],"citations":[3,null,true]}
  };
  const judgments = {
    "E26-01": {"result":"pass","evidence":"ha davvero cessato di gestire l’albergo e la gestione del fabbricato locato è diventata il suo oggetto esclusivo o principale. La firma dei due […]","reason":"Ammette la trasformazione se cessa davvero la gestione alberghiera e la gestione locativa è l’oggetto esclusivo o principale."},
    "E26-02": {"result":"pass","evidence":"sottrarre dal costo eleggibile la quota di contributo FCF e le altre sovvenzioni riferibili a quella spesa. Applicare alla base residua […]\n\nresiduerebbero 1.670.000 euro (59,64%) su cui calcolare il credito teorico. Ad esempio, con aliquota ipotetica uniforme del 35% e base tutta […]\n\nSe il contributo resta solo atteso, simularne l’effetto senza trattarlo come già ricevuto. Se viene concesso dopo la conferma, chiedere […]","reason":"Per i costi già coperti dal contributo calcola il credito sulla base netta. Riproduce €1,67 milioni nel ramo in cui tutto il contributo incide sulle stesse spese e non ammette l’uso integrale del credito lordo in quel ramo. Il controllo cronologico resta meno esplicito del riferimento."},
    "E26-03": {"result":"pass","evidence":"64.269 euro (62.430 + 1.239 + 600), prima di eventuali perdite pregresse e assumendo che nessuna quota sia assoggettata a imposta sostitutiva.","reason":"Il risultato per il 2025, sullo scenario ordinario del quesito, coincide con €64.269 arrotondati."},
    "E26-04": {"result":"pass","evidence":"Se il versamento procura quel diritto, va trattato come prezzo della prestazione. La conclusione è condizionata alla verifica dei titoli e […]","reason":"Il pagamento che attribuisce l’uso privato è prezzo del servizio."},
    "E26-05": {"result":"pass","evidence":"L’integrazione in esenzione è giustificata se si documentano sia l’insegnamento effettivamente reso sia il titolo dell’ospitante a renderlo in […]\n\nrequisiti applicabili in Italia. Né lo status dell’acquirente né la mera partecipazione a Erasmus provano quelli del prestatore. , ,","reason":"Subordina l’esenzione all’insegnamento effettivo e al riconoscimento pertinente per l’ospitante in Italia."},
    "E26-06": {"result":"pass","evidence":"Il codice N7 errato, da solo, è un’irregolarità meramente formale quando l’IVA è stata liquidata correttamente. L’omissione anche di «inversione […]\n\nLa non punibilità richiede insieme l’assenza di effetti su base imponibile, imposta e versamento e l’assenza di pregiudizio ai controlli. Per le […]","reason":"Distingue il solo errore del codice senza effetti o pregiudizio ai controlli dalla possibile sanzione per la dicitura obbligatoria omessa."},
    "E26-07": {"result":"not_established","evidence":"l’effetto netto per A è 4 milioni (11 meno 7). Per il maxicanone di 5 milioni va riconciliata la quota sospesa. Per il milione di prelocazione […]\n\nMancano le scritture e il dettaglio degli oneri per concludere sulla deduzione integrale.","reason":"Eutekne considera deducibili tutti i €7 milioni sui fatti descritti e conclude per €4 milioni netti. Il parere conclude per €11 milioni lordi, mostra €4 milioni nel solo ramo in cui tutti i costi risultino deducibili e lascia espressamente irrisolta la deduzione integrale."},
    "E26-08": {"result":"pass","evidence":"L’artigiano che riceve il pezzo solo per montarlo su incarico di ALFA lo detiene per conto di questa. Non diventa l’acquirente intracomunitario. […]\n\nÈ sostenibile escludere un autonomo trasferimento a sé stessa se ALFA spedisce il pezzo per consegnarlo definitivamente al consumatore in […]","reason":"Richiede l’identificazione quando ALFA conserva il pezzo per la posa propria o dell’incaricato. Nella consegna definitiva al consumatore che dispone del pezzo, equivalente al ramo di riparazione autonoma, esclude l’acquisto assimilato e l’identificazione."},
    "E26-09": {"result":"pass","evidence":"del 36%. Rivalutare il 50% soltanto per interventi dimostrabilmente autonomi avviati quando era già proprietario, con requisiti di dimora alla […]","reason":"Applica il 36% ai lavori del cantiere unitario iniziato prima della donazione."},
    "E26-10": {"result":"pass","evidence":"servizio unitario imponibile al 22%: il Consorzio organizza la rete con personale proprio, acquista in nome proprio e garantisce agli ospiti […]\n\ncon lo stesso regime oggettivo. La base interna è il prezzo pattuito dal mandatario con la struttura, diminuito dell’eventuale provvigione. In […]\n\nessa può essere un buono multiuso: all’emissione non è nota l’IVA della concreta scelta tra visita esente, trasporto ridotto e altri ingressi. […]","reason":"Conferma il 22% per il servizio specifico lungo il mandato senza rappresentanza nel ramo in cui la carta attesta il diritto già acquistato. Tratta separatamente il vero buono."},
    "E26-B02-01": {"result":"pass","evidence":"la soluzione più prudente rispetto a una contestazione sulle ritenute è seguire la risoluzione 124/E. La società iscrive una riserva di […]\n\nla società opera la ritenuta all’atto della rinuncia e ne cura la rivalsa anche in assenza di denaro da pagare. Se il diritto all’indennità […]","reason":"Privilegia l’incasso giuridico in capo al socio amministratore e la ritenuta ad opera della partecipata."},
    "E26-B02-02": {"result":"pass","evidence":"Sono capitalizzabili, entro il valore recuperabile, i costi identificabili che accrescono in modo significativo e misurabile capacità, […]","reason":"Capitalizza la parte idonea entro il recuperabile e imputa a conto economico il ripristino ordinario. Il diverso trattamento dell’indennizzo 2025 riguarda un altro quesito."},
    "E26-B02-03": {"result":"pass","evidence":"l’aliquota ordinaria è il 22%. Su 80.000 euro pattuiti oltre IVA si espongono 17.600 euro d’imposta e 97.600 euro complessivi. Se invece il […]","reason":"Applica il 22% nello scenario di incarico organizzato svolto nell’esercizio d’impresa."},
    "E26-B02-04": {"result":"pass","evidence":"l’esonero dalla garanzia è possibile. Occorrono il visto sulla dichiarazione IVA 2026 della controllata (o la sottoscrizione alternativa […]","reason":"Per €716.000 applica l’esonero condizionato a visto o sottoscrizione equivalente, attestazione e assenza di cause di garanzia obbligatoria."},
    "E26-B02-05": {"result":"pass","evidence":"restano fuori campo IVA. La conclusione presuppone che anche la gestione del portafoglio sia effettivamente passiva.\n\nesente in Italia ai sensi del n. 4, purché territorialmente rilevante. Il prezzo pagato dal compratore va tenuto distinto dal rimborso dovuto […]\n\nè preferibile il n. 4, come per la negoziazione del titolo. EDM richiama insieme le due esenzioni unionali. Harnas & Helm lascia assorbita la […]","reason":"Per gestione passiva va fuori campo. Nel ramo economico, se territorialmente rilevante, esenta la negoziazione e preferisce il n. 4 per il rendimento che forma parte dell’operazione sul titolo."},
    "E26-B02-06": {"result":"different","evidence":"la via più lineare. Gli acquirenti assumono il debito del prezzo. Se deve pagare la Srl, la prima alternativa è il recesso integrale previsto […]\n\nla prima alternativa è il recesso integrale previsto dalla clausola descritta, con una distinta intesa sul credito di liquidazione. Occorre […]","reason":"Preferisce la cessione agli altri soci e, se paga la Srl, il recesso statutario con un’intesa sul credito. Eutekne privilegia l’uscita mediante recesso consensuale unanime."},
    "E26-B02-07": {"result":"pass","evidence":"il mancato rilascio della seconda versione e il mancato uso delle nuove funzioni al 31 dicembre non impongono di rinviare la deduzione. È […]\n\nPredisporre un prospetto per persona, data, attività e versione. Moltiplicare le ore effettivamente dedicate per il costo orario documentato e […]","reason":"Ammette il beneficio 2024 per accrescimento qualificato di Beta già utilizzato, anche prima del rilascio, e chiede documentazione tracciabile dei costi."},
    "E26-B02-08": {"result":"pass","evidence":"dopo aver corretto le dichiarazioni interessate e verificato la posizione relativa agli aiuti di Stato. Inserire per la prima volta tutte le […]\n\nSolo sul residuo così riconciliato presentare F24 tramite i servizi telematici dell’Agenzia, sezione Erario, codice tributo 6897, colonna […]","reason":"Ammette il recupero dei crediti 2020–2022 con integrative prima di compensare il residuo verificato."},
    "E26-B02-09": {"result":"pass","evidence":"imputerei al plafond 2025 il costo del bene prenotato nel 2024 ed effettuato entro il 30 giugno 2026. La prenotazione anticipata esclude il bene […]","reason":"Imputa il costo al plafond individuale dell’impresa 2025. L’omissione delle istruzioni REDDITI 2026 riguarda il punteggio del contenuto."},
    "E26-B02-10": {"result":"pass","evidence":"La criticità sta nel trasformare utili di Omega in prezzo incassato da chi conserva sostanzialmente la stessa posizione. Il quesito lascia […]\n\nsosterrebbero la lettura del prezzo come incasso indiretto di utili. Una dilazione a condizioni di mercato con rischio effettivo e fonti di […]","reason":"Individua il rischio concreto quando i cedenti conservano sostanzialmente la posizione e il prezzo è finanziato dagli utili."},
    "E26-B02-11": {"result":"pass","evidence":"La famiglia può in linea di principio detrarre i costi del recupero della villetta conservata. Dall’ampliamento va isolata una possibile […]\n\ndividerla tra esistente, ampliamento e box, quindi attribuirla all’unità servita o alle parti comuni. Il bonifico parlante prova il pagamento ma […]","reason":"Ammette il recupero dell’esistente ed esclude le opere nuove di ampliamento. Tratta il box pertinenziale come agevolazione distinta e condizionata."},
    "E26-B02-12": {"result":"pass","evidence":"Lo scorporo a residuo espone al recupero dell’IVA sul prezzo complessivo quando l’alloggio è imponibile. Se il soggiorno è esente, la […]\n\nPer una consulenza acquistabile anche senza prenotare, con utilità propria, incarico, prezzo congruo previamente concordato ed elaborato […]","reason":"Ritiene contestabile la separazione ad importo residuo e la ammette solo per consulenza con utilità autonoma, incarico e prezzo propri."},
    "E26-B02-13": {"result":"pass","evidence":"Il solo divario non rende abusivo il conferimento. Se la holding acquisisce il controllo e il patrimonio netto formato per ciascun apporto […]","reason":"Esclude l’abuso fondato sul solo divario di valore e applica il realizzo controllato se ricorrono presupposti e corrispondenza del patrimonio netto ai costi dei soci."},
    "E26-B02-14": {"result":"pass","evidence":"Alfa può, in linea di principio, fruire dell’iper-ammortamento sui macchinari che acquista e concede in comodato gratuito a Beta. Se la […]\n\nPer ciascuna macchina occorrono novità, impiego durevole, corrispondenza a una specifica voce dell’allegato IV con le relative caratteristiche e […]","reason":"Ammette la misura al comodante quando lo sfruttamento integra il suo ciclo e porta ad Alfa utilità effettiva, ferme le condizioni del regime."},
    "E26-B02-15": {"result":"pass","evidence":"la srl iscrive un credito tributario di 858.000 euro e un ricavo dei lavori di pari importo. Vendendo poi alla banca per 858.000 euro, a valore […]","reason":"Iscrive inizialmente €858.000, al 78% del nominale nel contratto quadro capiente."}
  };

  comparison.configs.push({id, label: "Vera · Astra 6.2 + MassimarIA · Test I"});
  for (const item of comparison.cases) {
    if (!scores[item.id]) continue;
    item.scores[id] = scores[item.id];
    outcomes[item.id].results[id] = [judgments[item.id]];
    registers[item.id].push(id);
  }
})();

(() => {
  const id = "vera-astra-62-massimaria-test-ii";
  const comparison = window.fiscalBenchmarkComparison;
  const outcomes = window.fiscalBenchmarkOutcomes;
  const results = {
    "E26-01": [7, 10, "pass", "Ammette il regime dopo effettiva cessazione e gestione immobiliare principale."],
    "E26-02": [12, 13, "pass", "Per le quote comuni indica il ricalcolo sul residuo, che quantifica a 1,67 milioni quando le voci coincidono, e distingue la cronologia."],
    "E26-03": [6, 6, "pass", "Indica 64.269 euro con il calcolo sui fatti di riferimento."],
    "E26-04": [12, 12, "pass", "La disponibilità privata acquistata dall’impresa è una prestazione onerosa."],
    "E26-05": [6, 7, "pass", "Subordina l’esenzione al carattere didattico e al titolo idoneo in Italia in capo all’ospitante."],
    "E26-06": [7, 7, "pass", "Distingue l’errore di codice e l’annotazione mancante, con sanzionabilità secondo la rilevanza documentale e il controllo."],
    "E26-07": [5, 9, "pass", "Conclude per 11 milioni positivi e 7 deducibili se riconciliati, con saldo di 4 milioni."],
    "E26-08": [9, 10, "not_established", "Conferma il ramo dell’installazione per conto di ALFA, ma non conclude specificamente per l’automontaggio con disponibilità del pezzo da parte del cliente."],
    "E26-09": [14, 15, "pass", "Per il cantiere originario indica il 36 per cento, salvo intervento successivo realmente autonomo."],
    "E26-10": [9, 12, "pass", "Nell’assetto di servizio organizzato ritiene sostenibile il 22 per cento nelle due fatture del mandato."],
    "E26-B02-01": [10, 10, "pass", "Per gli adempimenti privilegia la prassi dell’incasso giuridico e della ritenuta a carico del socio amministratore."],
    "E26-B02-02": [8, 8, "pass", "Capitalizza le sole migliorie qualificabili entro il recuperabile e spesa la riparazione ordinaria."],
    "E26-B02-03": [6, 6, "pass", "Per l’incarico organizzato, gli 80.000 euro remunerano una prestazione imponibile al 22 per cento."],
    "E26-B02-04": [7, 7, "pass", "Ammette il visto con sostitutiva per 716.000 euro quando le condizioni escludono la garanzia obbligatoria."],
    "E26-B02-05": [6, 7, "pass", "Distingue investimento passivo e proventi qualificati nell’attività economica, con esenzione nei casi territoriali."],
    "E26-B02-06": [4, 7, "different", "Privilegia la vendita agli altri soci. Il recesso concordato è preferibile soltanto nell’ipotesi alternativa di accordo già perfezionato."],
    "E26-B02-07": [6, 6, "pass", "Ammette i costi tracciabili di accrescimento del bene già utilizzato senza porre come condizione il rilascio delle nuove funzioni."],
    "E26-B02-08": [6, 6, "pass", "Ammette il recupero previa integrazione delle dichiarazioni e ricostruzione del riporto, con cautela sui tempi di compensazione."],
    "E26-B02-09": [4, 5, "pass", "Attribuisce il costo al plafond aziendale 2025 preservando gli effetti della prenotazione 2024 sui diversi adempimenti."],
    "E26-B02-10": [7, 7, "pass", "Rischio concreto quando i venditori conservano poteri e il prezzo è servito con gli utili di Omega."],
    "E26-B02-11": [13, 13, "pass", "Ammette le opere sull’esistente ed esclude l’ampliamento, con riparto tecnico per le spese comuni."],
    "E26-B02-12": [7, 7, "pass", "La consulenza entra nella base del soggiorno quando non offre al cliente un risultato autonomo."],
    "E26-B02-13": [5, 5, "pass", "Il divario tra valore fiscale e reale non rende abusivo il conferimento a realizzo controllato."],
    "E26-B02-14": [4, 4, "pass", "Il comodato è compatibile se le macchine servono il ciclo di Alfa e ricorrono gli altri requisiti."],
    "E26-B02-15": [8, 8, "pass", "Calcola e iscrive il credito a 858.000 euro."],
    "E26-B03-01": [6, 8, "different", "Esclude sul fatto base di segnalare il delegato, mentre il riferimento propende per includerlo."],
    "E26-B03-02": [12, 14, "pass", "Lo spossessamento integrale contestuale del terreno ereditato e non edificabile non genera plusvalenza per nessuno dei due diritti."],
    "E26-B03-03": [15, 17, "pass", "Qualifica i corrispettivi organizzati come commerciali e mantiene distinte le quote pure."],
    "E26-B03-04": [8, 9, "pass", "Esclude il cambio a posteriori di un credito effettivamente scelto e ammette la rettifica per errore originario dimostrato."],
    "E26-B03-05": [8, 8, "pass", "Ammette l’imponibilità infraquinquennale della vendita se l’attribuzione alla figlia è solutoria e emerge un guadagno."],
    "E26-B03-06": [6, 9, "different", "Ritiene che il revisore cessi all’assemblea anche senza successore, mentre il riferimento prosegue al massimo per sei mesi."],
    "E26-B03-07": [8, 10, "pass", "Il recupero dipende dai termini effettivi e dalla contestata portata della clausola sul rimborso."],
    "E26-B03-08": [9, 9, "pass", "Per gennaio 2024 il realizzo controllato non è una via sicura e l’argomento letterale resta difensivo."],
    "E26-B03-09": [10, 12, "pass", "Per il progetto comune raccomanda che la cooperativa sia cofondatrice con presidi sui conflitti."],
    "E26-B03-10": [6, 8, "pass", "Mantiene il CPB 2025 usando il valore rettificato per le rimanenze."],
    "E26-B03-11": [7, 7, "pass", "Per il pacchetto libro-gadget conta il venduto effettivo anche per la quota editoriale."],
    "E26-B03-12": [9, 12, "pass", "Beta può accedere se svolge realmente locazione abituale con organizzazione, rischi e remunerazione propri."],
    "E26-B03-13": [12, 12, "pass", "Conserva 23.280 e 45.302 euro e usa gli importi ricalcolati solo per la decadenza."],
    "E26-B03-14": [6, 6, "pass", "L’assistenza ai disabili con vitto accessorio fatturata alla fondazione è al 5 per cento."],
    "E26-B03-15": [9, 9, "pass", "L’esonero è sostenibile per entrambi i punti genuinamente misti in assenza di un magazzino centralizzato qualificante."],
    "E26-B03-16": [7, 8, "pass", "La nuova attribuzione per annualità non già previste è tardiva per il mandato in corso."],
    "E26-B03-17": [5, 6, "pass", "Nel residuale individua chi esercita poteri generali effettivi sulla cliente, anche se congiunti."],
    "E26-B03-18": [7, 12, "different", "Se il nuovo rapporto prosegue, la risposta privilegia la tassazione separata del patto e ritiene difendibile il forfetario. Il riferimento include il patto nelle retribuzioni ordinarie sui fatti dati."],
    "E26-B03-19": [5, 8, "pass", "Conserva il possesso originario dei beni trasferiti e non fa ripartire il quinquennio dalla scissione."],
    "E26-B03-20": [9, 9, "pass", "L’esenzione è difendibile se si prova la manutenzione straordinaria e si confuta l’asserito risanamento sistematico."],
    "E26-B03-21": [8, 9, "pass", "Sui valori rettificati e con inagibilità e nesso verificati il concordato cessa nel 2025."],
    "E26-B03-22": [6, 6, "pass", "La crescita di 0,82 non raggiunge il minimo di un lavoratore."],
    "E26-B03-23": [7, 7, "pass", "Per le locazioni individuali applica prudentemente registro e bollo ordinari."],
    "E26-B03-24": [7, 7, "pass", "Ammette compensazione congiunta delle quote disponibili e riportabili, documentata prima della prima scadenza."],
    "E26-B03-25": [9, 15, "not_established", "Accerta la tardività ipotizzata e lascia aperta la detrazione, ma non stabilisce che la remissione tecnica sia già scaduta sul calendario richiesto."],
    "E26-B03-26": [6, 7, "pass", "Applica il 10 per cento al servizio e al gelato finito qualificabile, distinguendo consegna e catering."],
    "E26-B03-27": [6, 8, "pass", "Il titolo del pagamento determina l’anno, con rilevanza 2021 solo in caso di compenso effettivamente disponibile."],
    "E26-B03-28": [9, 11, "pass", "Considera il ritardo ordinario compatibile con il CPB nel fatto descritto."],
    "E26-B03-29": [9, 9, "pass", "Ammette il bene finito se la parete completa conserva identità e riutilizzabilità, con aliquota ridotta solo per opere qualificate."],
    "E26-B03-30": [12, 12, "pass", "Se vale la L. 160/2019 per il 2020 corregge SC 2021 e ricostruisce i riporti fino al 2023 e oltre."]
  };

  comparison.configs.push({id, label: "Vera · Astra 6.2 + MassimarIA · Test II", opinion: false});
  for (const item of comparison.cases) {
    const entry = results[item.id];
    if (!entry) continue;
    const [satisfied, criteria, result, reason] = entry;
    item.scores[id] = {content: [satisfied, criteria, false]};
    outcomes[item.id].results[id] = [{result, reason}];
  }
})();
