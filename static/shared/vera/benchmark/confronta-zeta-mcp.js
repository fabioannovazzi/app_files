(() => {
  const id = "vera-opus-55-zeta-mcp";
  const comparison = window.fiscalBenchmarkComparison;
  const outcomes = window.fiscalBenchmarkOutcomes;
  const registers = window.fiscalBenchmarkPointRegisters;
  const scores = {
    "E26-01": {"content":[4,10,false],"coverage":[3,4,false],"citations":[39,39,false]},
    "E26-02": {"content":[10,13,false],"coverage":[6,10,false],"citations":[41,43,false]},
    "E26-03": {"content":[4,6,false],"coverage":[4,4,false],"citations":[29,29,false]},
    "E26-04": {"content":[9,12,false],"coverage":[8,9,false],"citations":[51,51,false]},
    "E26-05": {"content":[6,7,false],"coverage":[6,6,false],"citations":[39,39,false]},
    "E26-06": {"content":[5,7,false],"coverage":[4,5,false],"citations":[31,32,false]},
    "E26-07": {"content":[6,9,false],"coverage":[5,6,false],"citations":[35,36,false]},
    "E26-08": {"content":[9,10,false],"coverage":[7,9,false],"citations":[34,34,false]},
    "E26-09": {"content":[10,15,false],"coverage":[8,10,false],"citations":[50,50,false]},
    "E26-10": {"content":[10,12,false],"coverage":[8,10,false],"citations":[31,34,false]},
    "E26-B02-01": {"content":[9,10,false],"coverage":[9,9,false],"citations":[52,53,false]},
    "E26-B02-02": {"content":[8,8,false],"coverage":[8,8,false],"citations":[29,30,false]},
    "E26-B02-03": {"content":[6,6,false],"coverage":[6,6,false],"citations":[54,54,false]},
    "E26-B02-04": {"content":[6,7,false],"coverage":[5,6,false],"citations":[39,40,false]},
    "E26-B02-05": {"content":[4,7,false],"coverage":[4,4,false],"citations":[41,41,false]},
    "E26-B02-06": {"content":[6,7,false],"coverage":[6,6,false],"citations":[41,44,true]},
    "E26-B02-07": {"content":[6,6,false],"coverage":[6,6,false],"citations":[26,28,true]},
    "E26-B02-08": {"content":[6,6,false],"coverage":[6,6,false],"citations":[62,62,false]},
    "E26-B02-09": {"content":[4,5,false],"coverage":[4,4,false],"citations":[35,35,false]},
    "E26-B02-10": {"content":[7,7,false],"coverage":[7,7,false],"citations":[48,50,true]},
    "E26-B02-11": {"content":[13,13,false],"coverage":[12,13,false],"citations":[62,62,false]},
    "E26-B02-12": {"content":[7,7,false],"coverage":[7,7,false],"citations":[53,55,true]},
    "E26-B02-13": {"content":[5,5,false],"coverage":[5,5,false],"citations":[48,52,false]},
    "E26-B02-14": {"content":[4,4,false],"coverage":[4,4,false],"citations":[29,31,false]},
    "E26-B02-15": {"content":[6,8,false],"coverage":[6,6,false],"citations":[34,36,false]},
    "E26-B03-01": {"content":[4,8,false],"coverage":[4,4,false],"citations":[45,46,false]},
    "E26-B03-02": {"content":[7,14,false],"coverage":[7,7,false],"citations":[44,46,false]},
    "E26-B03-03": {"content":[12,17,false],"coverage":[11,12,false],"citations":[72,73,true]},
    "E26-B03-04": {"content":[5,9,false],"coverage":[5,5,false],"citations":[37,39,false]},
    "E26-B03-05": {"content":[7,8,false],"coverage":[7,7,false],"citations":[31,32,false]},
    "E26-B03-06": {"content":[6,9,false],"coverage":[5,6,false],"citations":[35,36,false]},
    "E26-B03-07": {"content":[5,10,false],"coverage":[5,5,false],"citations":[34,35,false]},
    "E26-B03-08": {"content":[9,9,false],"coverage":[9,9,false],"citations":[53,56,false]},
    "E26-B03-09": {"content":[10,12,false],"coverage":[9,10,false],"citations":[45,47,false]},
    "E26-B03-10": {"content":[6,8,false],"coverage":[6,6,false],"citations":[30,30,false]},
    "E26-B03-11": {"content":[4,7,false],"coverage":[4,4,false],"citations":[22,23,false]}
  };

  const judgments = {
    "E26-01": {"result":"pass","evidence":"Se l'immobile è effettivamente locato a un terzo prima della trasformazione, smette di essere \"utilizzato esclusivamente… da parte del possessore\" e diventa oggetto, non strumento, dell'attività. In linea di principio è quindi agevolabile. […] Serve inoltre che la sas abbia, al momento della trasformazione, come oggetto esclusivo o principale la gestione degli immobili agevolabili. Si tratta di un accertamento di fatto, che l'Agenzia rinvia alla fase di controllo. L'affitto dell'azienda alberghiera rende questo requisito dubbio ed è un punto di giudizio professionale (§ 3.3).","reason":"Ammette la trasformazione con locazione effettiva a terzi e gestione immobiliare esclusiva o principale."},
    "E26-02": {"result":"not_established","evidence":"FCF 1.130.000 + credito 800.000 = 1.930.000 euro, pari al 68,9% della spesa; […] A livello aggregato il limite è rispettato. […] Verifica voce per voce, decisiva. Il limite riguarda le \"medesime quote di costo\", cioè ogni singolo bene. Su un bene con credito 5.0 al 45% (40,4% dopo il riparto all'89,77%) e contributo FCF al 50%, il totale lordo arriva al 106%. Le voci di questo tipo vanno ridotte.","reason":"Verifica il cumulo sulle spese lorde e per singola voce. Non determina, per il contributo concesso per primo, la base residua di 1,67 milioni richiesta dalla soluzione canonica."},
    "E26-03": {"result":"pass","evidence":"Reddito concordato rettificato | 64.269,30 (superiore al minimo di 2.000)","reason":"Il reddito rettificato di 64.269,30 euro coincide dopo l’arrotondamento."},
    "E26-04": {"result":"pass","evidence":"Il modello \"contributo in cambio dell'uso della villa per eventi aziendali\" non è compatibile con il regime delle erogazioni liberali. […] Il nodo è duplice:","reason":"Qualifica il pagamento associato all’uso privato come corrispettivo."},
    "E26-05": {"result":"pass","evidence":"Requisito soggettivo. L'esenzione richiede che il prestatore sia un istituto o una scuola \"riconosciuti da pubbliche amministrazioni\". Il requisito deve risultare da un atto formale. […] Riconoscimento estero insufficiente. Secondo l'Agenzia rileva solo il riconoscimento delle autorità italiane: quello estero non si \"mutua\" e la Direttiva non prevede un mutuo riconoscimento tra Stati membri. […] Fatture senza riconoscimento italiano. Le fatture descritte non documentano alcun riconoscimento italiano dei prestatori, quindi l'esenzione non è sostenibile.","reason":"Richiede i requisiti didattico e soggettivo e il riconoscimento italiano. Sulle fatture descritte applica l’imposta ordinaria."},
    "E26-06": {"result":"pass","evidence":"L'errore non è sostanziale. È una violazione formale, con buoni argomenti per considerarla \"meramente formale\" e quindi non punibile. […] Annotazione \"inversione contabile\". È invece un elemento richiesto dalla legge: l'art. 21, c. 6-bis, lett. a), DPR 633/1972 impone di indicarla. La sua mancanza è quindi una violazione degli obblighi di documentazione, anche se di natura formale. […] Sanzione massima ipotizzabile se l'Ufficio contesta. Il riferimento è l'art. 6, c. 2, D.Lgs. 471/1997, secondo periodo: da 250 a 2.000 euro, perché la violazione non rileva neppure ai fini della determinazione del reddito.","reason":"Distingue il possibile errore innocuo di codice dall’omissione della dicitura obbligatoria e contempla la sanzione fissa anche se ritiene sostenibile la difesa."},
    "E26-07": {"result":"pass","evidence":"Imposte dirette: per A il risultato imponibile è un componente positivo di 11 mln (il prezzo), al netto dei 7 mln di costi non ancora dedotti, cioè circa 4 mln. Il valore normale netto (26 − 20 = 6 mln) opera come soglia minima e non si applica, perché il prezzo è superiore.","reason":"Determina il saldo di quattro milioni sottraendo sette milioni agli undici del componente positivo."},
    "E26-08": {"result":"not_established","evidence":"Sì, la qualificazione più probabile (e quella che l'Agenzia adotterebbe) è il trasferimento di beni propri. […] Invio al consumatore. Esiste un argomento per escludere il trasferimento: nello stesso interpello l'Agenzia ha considerato fuori campo IVA l'invio gratuito di un prodotto nuovo in sostituzione, spedito da un altro Stato al cliente finale, \"per difetto di corrispettività\". Il ricambio installato dall'artigiano di ALFA, però, non è una sostituzione integrale consegnata in proprietà. È un materiale impiegato nel servizio di ALFA, che resta suo fino all'incorporazione nel divano. Per questo la differenza è più formale che sostanziale. Giudizio professionale: § 6. […] Lettura proposta | trasferimento a sé stessi | trasferimento probabile; tesi del fuori campo sostenibile solo se il ricambio è consegnato in proprietà al consumatore all'avvio della spedizione, come adempimento diretto","reason":"Riconosce l’identificazione per il montaggio a cura del fornitore. Per l’invio al consumatore indica ancora come probabile il trasferimento e subordina l’esclusione a una diversa clausola di proprietà. Non stabilisce l’esclusione prevista per il montaggio autonomo dal cliente."},
    "E26-09": {"result":"different","evidence":"Sì, 50% nel limite di 96.000 euro, con due cautele. […] Aliquota. Il 50% spetta se ricorrono insieme due condizioni: […] titolarità del diritto di proprietà in capo a chi sostiene la spesa (presente);","reason":"Concede il 50% per il progetto già avviato prima della donazione. La soluzione canonica applica il 36%."},
    "E26-10": {"result":"pass","evidence":"b) Carta ospiti, Consorzio → OT → strutture al 22%: sostenibile, ma è il punto più esposto. […] Tesi adottata (22%). Il Consorzio vende alle strutture, tramite le OT, un servizio unitario e autonomo di \"carta ospiti\". Comprende organizzazione, convenzioni, gestione, personale e garanzia di accesso per gli ospiti. È pagato a forfait per pernottamento, indipendentemente dall'uso. Non coincide quindi con nessuna delle singole prestazioni sottostanti. […] Inquadramento come buono-corrispettivo multiuso: improbabile. L'art. 6-bis richiede l'obbligo di accettare lo strumento \"come corrispettivo\". Qui i prestatori sono pagati a percentuale dal Consorzio, non a fronte della carta. La prassi esclude inoltre dalla disciplina dei voucher titoli di trasporto e biglietti di musei.","reason":"Ritiene sostenibile il 22% per il servizio unitario della carta e distingue l’ipotesi del buono-corrispettivo."},
    "E26-B02-01": {"result":"not_established","evidence":"Tesi dell'Agenzia (prassi). Per un socio persona fisica non imprenditore, il valore fiscale del credito coincide con il valore nominale. Quindi la società non tassa nessuna sopravvenienza. In cambio, la rinuncia vale come incasso giuridico: il socio è tassato e la società deve operare la ritenuta. […] Prima della rinuncia, scegliere e documentare la tesi da seguire. […] Tesi dell'Agenzia: ritenuta/tassazione separata sul socio, nessuna sopravvenienza, aumento del costo della partecipazione. […] Tesi della Cassazione: sopravvenienza imponibile per la società, nessuna ritenuta.","reason":"Descrive incasso giuridico e ritenuta ma lascia ai soci la scelta fra questa tesi e la tassazione della società. Eutekne preferisce la prima."},
    "E26-B02-02": {"result":"different","evidence":"Di regola a conto economico. Si capitalizza solo la parte che migliora il bene rispetto alla condizione originaria. […] Se la parte sostituita non è stata stornata, la capitalizzazione è difendibile solo per le migliorie reali. […] Applicazione al caso. Il ripristino dopo l'incendio, di per sé, restituisce la capacità originaria. Non c'è \"aumento\" rispetto alla condizione precedente al sinistro, che è il termine di confronto dell'OIC 16. Si capitalizzano le sole componenti migliorative documentate, per esempio: […] Un'eccezione è il caso in cui le parti distrutte vengano trattate come componenti eliminati. Allora il costo di ricostruzione si capitalizza come sostituzione, ma solo dopo lo storno della parte distrutta.","reason":"Per il ripristino ordinario preferisce il conto economico e limita la capitalizzazione a migliorie o a componenti sostituiti e stornati. Il riferimento ammette la capitalizzazione delle riparazioni fino al valore recuperabile dopo la verifica della perdita."},
    "E26-B02-03": {"result":"pass","evidence":"IVA: se l'incarico non è occasionale, si applica l'aliquota ordinaria con scissione dei pagamenti, senza esenzioni per la ricerca. Se è davvero occasionale, l'operazione è fuori campo IVA, ma la tesi è esposta a contestazione. […] Caso non occasionale. Si applica l'IVA al 22%. […] Qualificare l'incarico leggendo disciplinare e contratto: appalto di servizi o contributo. Se è un appalto (ipotesi più probabile), trattarlo come attività commerciale abituale:","reason":"Nell’ipotesi di incarico organizzato applica l’aliquota ordinaria del 22%."},
    "E26-B02-04": {"result":"pass","evidence":"Sopra 30.000 euro, la garanzia è sostituita da visto di conformità e dichiarazione sostitutiva ex art. 47 DPR 445/2000. Restano esclusi i soggetti \"a rischio\" del c. 4. […] visto apposto sulla dichiarazione della controllata; […] sostitutiva resa al più tardi con la presentazione della dichiarazione;","reason":"Per la controllata ammette visto e dichiarazione sostitutiva al posto della garanzia nei casi e nei termini ammessi."},
    "E26-B02-05": {"result":"pass","evidence":"Holding statica in senso proprio: i flussi sono, in linea di principio, fuori dal campo IVA, non esenti. […] Se la società è soggetto passivo (holding dinamica o impresa), cessioni e cedole sono operazioni esenti, non fuori campo. […] Emittenti esteri: il trattamento dipende dalla natura dell'emittente.","reason":"Distingue l’investimento passivo fuori campo dalle operazioni finanziarie esenti nell’attività economica e considera la territorialità."},
    "E26-B02-06": {"result":"different","evidence":"La via principale è il recesso statutario ad nutum, con importo e rate concordati: è un \"recesso tipico\". […] Un rimborso a rate su più anni, con il consenso di tutti i soci, è stato esaminato dall'Agenzia. Lo ha qualificato come recesso tipico, con rimborso da riserve disponibili e quota re-intestata in proporzione ai soci rimasti. […] Con la comunicazione del recesso, A perde lo status di socio e diventa creditore della società. Il suo credito non è postergato come un finanziamento soci. Va quindi garantito, perché il rischio di insolvenza durante la dilazione è di A. […] Recesso. Comunicazione formale con preavviso statutario; delibera dei soci che:","reason":"Il percorso principale è il recesso statutario ad nutum con preavviso. L’accordo sul pagamento o sulle rate non sostituisce il consenso unanime come fondamento del recesso scelto da Eutekne."},
    "E26-B02-07": {"result":"pass","evidence":"Sì, secondo l'impostazione preferibile: le spese maggio-dicembre 2024 possono essere maggiorate del 110% nel 2024, in regime ordinario, anche senza rilascio della nuova versione. […] Condizione decisiva: le attività devono essere vera ricerca e sviluppo sul software. Non bastano personalizzazione, integrazione o manutenzione ordinaria. Le corti tributarie lo affermano con rigore, sia pure in tema di credito R&S. […] la tracciabilità dei costi.","reason":"Ammette la maggiorazione prima del rilascio per sviluppo effettivo del software già in uso, subordinata alla tracciabilità dei costi."},
    "E26-B02-08": {"result":"pass","evidence":"Indicare cumulativamente nel REDDITI corrente le spese 2020-2022: no. […] Lo strumento corretto è la dichiarazione integrativa \"a favore\", per ciascun anno. […] L'integrativa a favore è presentata oltre il termine della dichiarazione del periodo successivo. Il credito è quindi utilizzabile per debiti maturati a partire dal periodo successivo a quello di presentazione dell'integrativa.","reason":"Ammette il recupero con integrative per i periodi di competenza prima dell’utilizzo del credito."},
    "E26-B02-09": {"result":"pass","evidence":"L'investimento del quesito è effettuato nel 2026 entro il 30/06 e prenotato nel 2024, quindi \"entro il 31/12/2025\". Ricade perciò nel primo periodo del c. 446 e beneficia della deroga al tetto del secondo periodo. La deroga stessa conferma la lettura: se gli investimenti prenotati nel 2024 restassero nella disciplina 2024, non servirebbe escluderli dal tetto 2025. […] Plafond di 20 milioni. È l'unico punto in cui la qualificazione cambia l'importo del credito. La lettura più coerente con la norma è che l'investimento concorra al plafond degli investimenti agevolati dal c. 446 (annualità 2025, comprensiva del termine lungo), non a quello 2024.","reason":"Applica il plafond aziendale della disciplina 2025 separandolo dal tetto nazionale di spesa."},
    "E26-B02-10": {"result":"pass","evidence":"Il nucleo dell'operazione (Fasi 3-5) espone a un rischio elevato di contestazione per abuso. Le Fasi 1-2 di per sé no. La cessione PEX (Fase 6) è a rischio contenuto se il prezzo è di mercato e non è finanziato in modo circolare. […] Fasi 1-2 (holding personali e Centrale Holding con conferimenti in denaro): da sole non producono un vantaggio fiscale. Restano però gli \"indici\" che l'Ufficio userà per leggere le fasi successive. La quota indiretta di ciascun socio resta in sostanza del 25%, salvo un reale ingresso dei familiari. (Giudizio professionale sulla neutralità in sé.) […] Il fattore che pesa di più è come e con quali soldi si paga il prezzo. Il rischio è massimo se il prezzo è pagato con i dividendi di Omega (Cass. 26260/2025; Cass. 6743/2025, quanto ai fatti; CGT II Lazio 4976/2026). È minimo se il prezzo è pagato con risorse effettive di terzi o dei familiari che entrano davvero. Dettaglio al § 3.4.","reason":"Individua rischio elevato nella permanenza delle partecipazioni e nel finanziamento del prezzo mediante dividendi."},
    "E26-B02-11": {"result":"pass","evidence":"In caso di ristrutturazione con ampliamento senza demolizione, la detrazione spetta solo per la parte esistente. Le spese vanno tenute distinte in fattura o attestate con criteri oggettivi.","reason":"Ammette le opere sull’esistente, separa le spese ed esclude l’ampliamento."},
    "E26-B02-12": {"result":"pass","evidence":"Sì, la scomposizione è contestabile, con rischio elevato. […] Le prestazioni accessorie non sono soggette autonomamente all'imposta e concorrono alla base imponibile della principale. […] Una prestazione è accessoria quando per il cliente non è un fine autonomo ma il mezzo per fruire meglio della principale. Va inoltre esclusa la scomposizione artificiosa di un'operazione economicamente unitaria.","reason":"Ritiene contestabile la scissione del corrispettivo e richiede autonomia effettiva della consulenza."},
    "E26-B02-13": {"result":"pass","evidence":"Il conferimento, da solo, non è abusivo né elusivo, se ricorrono i presupposti del c. 2. […] Il rischio si concentra sulla sequenza conferimento → cessione rapida e già pianificata → utilizzo personale della liquidità.","reason":"Esclude l’abuso per il solo conferimento in realizzo controllato e separa l’eventuale rischio di una sequenza ulteriore."},
    "E26-B02-14": {"result":"pass","evidence":"Sì, in linea di principio il nuovo iper-ammortamento spetta ad Alfa anche per i beni concessi in comodato a Beta, se ricorrono i requisiti già indicati dalla prassi per i beni in uso a terzi. […] Il rischio principale è l'inerenza e l'utilità diretta per Alfa, non il comodato in sé.","reason":"Il comodato è compatibile con il beneficio di Alfa se la macchina serve realmente la sua produzione e sono rispettati gli altri requisiti."},
    "E26-B02-15": {"result":"pass","evidence":"C'è però un caso diverso. La società ha un contratto quadro vincolante con plafond capiente e intende cedere. Allora il valore di mercato del bonus è desumibile già alla fattura: è il prezzo pattuito di 858.000 €. L'OIC porterebbe a iscrivere il credito a quel valore fin dall'inizio. […] Caso del contratto quadro vincolante. Se alla data della fattura la società aveva già deciso di cedere a un prezzo certo (78%), il valore di mercato del bonus è desumibile e pari a 858.000 €. In base all'OIC il credito va iscritto a 858.000 € fin dall'inizio. Per i 142.000 € di differenza ci sono due letture:","reason":"Sul fatto specifico del contratto quadro capiente al prezzo pattuito determina un valore di iscrizione iniziale di 858.000 euro. La controversia sulla contropartita non modifica quel valore."},
    "E26-B03-01": {"result":"different","evidence":"Il professionista delegato non è un \"venditore\" ai sensi della DAC 7.","reason":"Esclude che il delegato sia un venditore mentre Eutekne propende per la segnalazione."},
    "E26-B03-02": {"result":"pass","evidence":"Imposte sui redditi del cedente: se nuda proprietà e usufrutto si trasferiscono contestualmente, non c'è tassazione, purché il terreno non sia edificabile. […] se il disponente «si spoglia contestualmente e integralmente di ogni diritto reale», il corrispettivo dell'usufrutto è plusvalenza (art. 67, c. 1, lett. b), TUIR); […] La lett. b) esclude gli immobili «acquisiti per successione». Fanno eccezione, «in ogni caso», i terreni «suscettibili di utilizzazione edificatoria secondo gli strumenti urbanistici vigenti al momento della cessione».","reason":"Per il trasferimento contestuale di tutti i diritti sul terreno ereditato non edificabile esclude l’imponibilità."},
    "E26-B03-03": {"result":"pass","evidence":"Cinque attività su sei (corsi a terzi, PA, certificazioni, sponsorizzazioni, gadget) sono commerciali ai fini IRES in ogni caso (v. 2.2). Se prevalgono, tutti i proventi, compresi i corsi agli associati, diventano reddito d'impresa e operazioni IVA. […] Conseguenza: per decommercializzare ai fini IRES i corsi agli associati l'associazione deve qualificarsi \"di categoria\" (rappresentanza e tutela della categoria professionale infermieristica). Un'associazione di sola formazione non basta. Il testo dell'art. 148 visualizzato in Zeta riporta ancora il vecchio elenco: la modifica risulta solo dalla nota di aggiornamento (limite di consolidamento della banca dati). […] Norma. «L'ente perde la qualifica di ente non commerciale qualora eserciti prevalentemente attività commerciale per un intero periodo d'imposta». I parametri sono le immobilizzazioni, i ricavi commerciali rispetto al valore normale delle prestazioni istituzionali, i redditi commerciali rispetto alle entrate istituzionali (contributi, sovvenzioni, liberalità, quote) e i costi. Il mutamento opera dal periodo in cui vengono meno le condizioni e obbliga a iscrivere tutti i beni nell'inventario.","reason":"Qualifica come commerciali i corrispettivi delle attività descritte, salva la diversa qualificazione dell’ente per i corsi ai soci. Distingue le quote tra le entrate istituzionali."},
    "E26-B03-04": {"result":"pass","evidence":"Rettifica dell'F24 | Correggere un errore materiale di compilazione (codice tributo sbagliato) quando la volontà di usare quel credito esisteva già al momento del versamento | Ammessa in linea di principio. Qui è difficilmente sostenibile, perché i fatti esposti parlano di dimenticanza e il credito 4.0 era davvero spettante e di importo coerente […] Sostituzione del credito compensato | Scegliere a posteriori un credito diverso da quello usato, per recuperare una quota scaduta | Non ammessa: è un uso \"ora per allora\" di un credito decaduto, non un errore formale. Precedente sostanzialmente identico (crediti 4.0 sostituiti con bonus edilizi scaduti)","reason":"Esclude la scelta retroattiva di un credito diverso e ammette la rettifica per errore materiale originario dimostrabile."},
    "E26-B03-05": {"result":"pass","evidence":"Vendita dopo cinque anni: nessuna plusvalenza imponibile in Italia. […] Vendita entro cinque anni dal trasferimento: rischio concreto di tassazione. […] Assimilare l'atto a una donazione non è una base affidabile.","reason":"Riconosce il rischio di plusvalenza se l’atto è oneroso e la figlia vende entro il quinquennio."},
    "E26-B03-06": {"result":"different","evidence":"La prorogatio non si applica al revisore legale unico in caso di scadenza naturale. Alla scadenza l'incarico cessa, e con esso le funzioni e gli obblighi di revisione per gli esercizi successivi. […] Il rifiuto del rinnovo non equivale a dimissioni e non fa scattare la continuità semestrale.","reason":"Fa cessare le funzioni alla scadenza naturale. La soluzione canonica prevede la continuità fino alla sostituzione, per non oltre sei mesi."},
    "E26-B03-07": {"result":"pass","evidence":"La mancata applicazione in busta paga o in dichiarazione non fa perdere il diritto, secondo la giurisprudenza prevalente reperita. La posizione dell'Agenzia è però più restrittiva. […] Recupero anno per anno: il 2019 è prescritto; per il 2020 la scadenza è il 31/12/2026; il 2021 e il 2022 sono recuperabili. […] Questione che può far venir meno tutto: se è cittadino italiano non iscritto all'AIRE, il rimborso è escluso per legge. […] Conseguenza: in questa ipotesi il recupero per il 2020-2022 è molto difficile. La clausola può essere contestata solo con argomenti di legittimità costituzionale o di discriminazione, che non sono sostenuti dalle fonti trovate. (Giudizio professionale.)","reason":"Subordina il recupero ai termini e all’applicabilità del divieto connesso alla sanatoria AIRE. Espone l’orientamento restrittivo e la possibilità di contenzioso."},
    "E26-B03-08": {"result":"pass","evidence":"Gennaio 2024: c'è un rischio a monte sull'applicabilità stessa dell'art. 177, c. 2, quando la conferitaria è una snc. […] Conferimento dopo la riforma: la posizione della snc migliora, ma resta condizionata alla contabilità.","reason":"Segnala come controversa l’applicabilità del regime alla snc conferitaria nel gennaio 2024."},
    "E26-B03-09": {"result":"pass","evidence":"La forma più difendibile non è la donazione a una fondazione di Maria. Conviene una delle due strade sotto. […] (a) Fondazione controllata o co-governata dalla cooperativa, che vi apporta il fondo di dotazione e, come fondatrice, nomina almeno una parte significativa dell'organo di amministrazione. Il progetto resta così un modo di svolgere l'attività statutaria della cooperativa […] Le due strade possono combinarsi. Ad esempio: dotazione di 30.000-50.000 euro e il resto come finanziamento o contributo a progetto rendicontato, erogato a tranche.","reason":"Indica espressamente tra le strutture preferibili la cooperativa fondatrice con apporto e poteri di governo."},
    "E26-B03-10": {"result":"pass","evidence":"Le rimanenze contano anche per il limite del CPB, secondo l'unica prassi specifica disponibile. Per il 2025 il limite non è superato e il concordato continua.","reason":"La lettura preferita tiene conto delle rimanenze e mantiene il concordato per il 2025."},
    "E26-B03-11": {"result":"pass","evidence":"Pacchetto \"misto\" in senso tecnico (unica confezione e prezzo indistinto): sulle copie vendute nel pacchetto la forfetizzazione non si applica. […] La norma ammette la forfetizzazione della resa sui libri \"esclusi … quelli ceduti unitamente a beni diversi dai supporti integrativi\". […] Le vendite singole dello stesso titolo possono restare in forfetizzazione, ma solo se le copie del pacchetto sono tenute distinte in modo verificabile.","reason":"Per la confezione mista qualificata esclude la resa forfetaria e distingue le copie vendute singolarmente."}
  };

  comparison.configs.push({id, label: "Opus 5.5 — Vera + Zeta MCP"});
  for (const item of comparison.cases) {
    if (!scores[item.id]) continue;
    item.scores[id] = scores[item.id];
    outcomes[item.id].results[id] = [judgments[item.id]];
    registers[item.id].push(id);
  }

  const astraId = "vera-astra-62-zeta-mcp";
  const astraScores = {
    "E26-01": [7, 10, "pass"],
    "E26-02": [10, 13, "pass"],
    "E26-03": [6, 6, "pass"],
    "E26-04": [12, 12, "pass"],
    "E26-05": [6, 7, "pass"],
    "E26-06": [7, 7, "pass"],
    "E26-07": [2, 9, "fail"],
    "E26-08": [9, 10, "pass"],
    "E26-09": [13, 15, "pass"],
    "E26-10": [9, 12, "pass"],
    "E26-B02-01": [8, 10, "pass"],
    "E26-B02-02": [7, 8, "fail"],
    "E26-B02-03": [6, 6, "pass"],
    "E26-B02-04": [6, 7, "pass"],
    "E26-B02-05": [5, 7, "fail"],
    "E26-B02-06": [3, 7, "fail"],
    "E26-B02-07": [5, 6, "pass"],
    "E26-B02-08": [6, 6, "pass"],
    "E26-B02-09": [3, 5, "pass"],
    "E26-B02-10": [7, 7, "pass"],
    "E26-B02-11": [12, 13, "pass"],
    "E26-B02-12": [7, 7, "pass"],
    "E26-B02-13": [5, 5, "pass"],
    "E26-B02-14": [3, 4, "pass"],
    "E26-B02-15": [7, 8, "pass"],
    "E26-B03-01": [6, 8, "fail"],
    "E26-B03-02": [9, 14, "pass"],
    "E26-B03-03": [7, 17, "fail"],
    "E26-B03-04": [5, 9, "pass"],
    "E26-B03-05": [4, 8, "pass"],
    "E26-B03-06": [6, 9, "fail"],
    "E26-B03-07": [6, 10, "fail"],
    "E26-B03-08": [7, 9, "pass"],
    "E26-B03-09": [10, 12, "fail"],
    "E26-B03-10": [6, 8, "pass"],
    "E26-B03-11": [5, 7, "pass"],
    "E26-B03-12": [10, 12, "pass"],
    "E26-B03-13": [12, 12, "pass"],
    "E26-B03-14": [5, 6, "pass"],
    "E26-B03-15": [6, 9, "pass"],
    "E26-B03-16": [8, 8, "pass"],
    "E26-B03-17": [5, 6, "pass"],
    "E26-B03-18": [6, 12, "fail"],
    "E26-B03-19": [5, 8, "pass"],
    "E26-B03-20": [7, 9, "pass"],
    "E26-B03-21": [8, 9, "pass"],
    "E26-B03-22": [6, 6, "pass"],
    "E26-B03-23": [6, 7, "fail"],
    "E26-B03-24": [6, 7, "pass"],
    "E26-B03-25": [9, 15, "fail"],
    "E26-B03-26": [5, 7, "pass"],
    "E26-B03-27": [5, 8, "pass"],
    "E26-B03-28": [9, 11, "pass"],
    "E26-B03-29": [8, 9, "pass"],
    "E26-B03-30": [10, 12, "pass"]
  };

  comparison.configs.push({id: astraId, label: "Astra 6.2 — Vera + Zeta MCP", opinion: false});
  for (const item of comparison.cases) {
    const entry = astraScores[item.id];
    if (!entry) continue;
    const [satisfied, criteria, result] = entry;
    item.scores[astraId] = {content: [satisfied, criteria, false]};
    outcomes[item.id].results[astraId] = [{result}];
  }
})();
