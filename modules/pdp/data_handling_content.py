from __future__ import annotations

"""Localized public copy explaining Mparanza's data-handling position."""

from copy import deepcopy
from typing import Any

__all__ = ["get_data_handling_content"]


_OPENAI_CODEX_DATA_URL = (
    "https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan"
)
_OPENAI_CHATGPT_ANALYSIS_URL = (
    "https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt"
)
_ANTHROPIC_DATA_URL = (
    "https://privacy.claude.com/en/collections/10672411-data-handling-retention"
)
_GDPR_URL = "https://eur-lex.europa.eu/eli/reg/2016/679/oj"
_EDPB_AI_OPINION_URL = (
    "https://www.edpb.europa.eu/documents/opinion-of-the-board-art-64/"
    "opinion-282024-on-certain-data-protection-aspects-related-to_en"
)
_SOURCE_URL = "https://github.com/fabioannovazzi/app_files"


_DATA_HANDLING_CONTENT: dict[str, dict[str, Any]] = {
    "en": {
        "meta_description": (
            "How Mparanza plugins use your selected AI workspace, local processing, "
            "hosted services, and external destinations."
        ),
        "skip_label": "Skip to main content",
        "home_label": "Return to Mparanza",
        "language_selector_label": "Language selector",
        "eyebrow": "Security, privacy and data",
        "title": "How your data is handled.",
        "summary": (
            "Vera, Clara, and Lucia work in the AI workspace you choose. "
            "Mparanza-hosted services and other external destinations are separate."
        ),
        "video": {
            "eyebrow": "Vera + Clara · Video",
            "title": "How Vera and Clara handle data.",
            "description": (
                "See the difference between local preparation, model processing in "
                "your selected workspace, and a service hosted by Mparanza."
            ),
            "youtube_id": "HhmQgTEnl78",
            "watch_label": "Watch on YouTube",
        },
        "boundary": {
            "title": "Your selected AI workspace is the main boundary.",
            "intro": (
                "Data needed for the work may enter the model context of the OpenAI "
                "ChatGPT or Codex account, or the Anthropic Claude or Cowork account, "
                "that you select. Mparanza is not a separate recipient of ordinary "
                "plugin work."
            ),
            "local_label": "Your computer",
            "local_detail": "Local files · local Python · local outputs",
            "account_label": "Your selected AI workspace",
            "account_detail": "OpenAI ChatGPT or Codex · Anthropic Claude or Cowork",
            "exclusion": "Ordinary plugin work sends no client or work content to Mparanza.",
        },
        "sections": [
            {
                "id": "local-execution",
                "title": "Local preparation is useful, not automatic anonymisation.",
                "paragraphs": [
                    (
                        "Local Python can sort, calculate, reconcile, filter, aggregate, "
                        "and create outputs. A workflow may use it before a model step when "
                        "that improves the work."
                    ),
                    (
                        "The plugins do not automatically anonymise or pseudonymise data. "
                        "Names, documents, original language, and case facts remain when "
                        "they are useful for the professional purpose."
                    ),
                ],
            },
            {
                "id": "workflow-boundaries",
                "title": "The detailed boundary belongs to the workflow.",
                "paragraphs": [
                    (
                        "Each workflow can use data differently. Its own page explains the "
                        "operational sequence: what the model sees, what code processes, "
                        "and when the process stops. This page does not duplicate those "
                        "workflow-specific statements."
                    ),
                    (
                        "Never put passwords, API keys, authentication cookies, access "
                        "tokens, or session material in prompts or files the selected AI "
                        "workspace can read."
                    ),
                ],
            },
            {
                "id": "run-evidence",
                "title": "Vera reports on selected Studio Archive workflows.",
                "paragraphs": [
                    (
                        "Only 13 selected Vera pipelines produce this comparison report; their function "
                        "pages identify them. Studio Archive records the start and finish of each run "
                        "and generates the report at finalization from recorded execution evidence for "
                        "each model-visible phase. The report compares the countable source population, "
                        "local processing and model-visible data, and saves JSON and Markdown files in "
                        "that run. The report includes full model exposure and identifies missing "
                        "measurements as unknown."
                    ),
                    (
                        "A possible narrower code path appears only when evidence from "
                        "the run supports it and identifies a safeguard for analytical "
                        "quality. A complete relevant document or population can be the "
                        "correct minimum. The report is not network monitoring, a "
                        "provider attestation, a DPIA, a legal opinion, or GDPR "
                        "certification; a recorded hash binds a receipt to bytes but does"
                        " not prove provider-side delivery."
                    ),
                    (
                        "For selected Archive workflows Vera automatically submits the schema version "
                        "(3), product, receipt ID, plugin version, SHA-256 of the report, installation "
                        "ID, Archive run ID and report revision. Installation credentials authenticate "
                        "the request. Mparanza signs the proof without the report, client data, "
                        "filenames, prompts or model output. The proof links the digest to that "
                        "installation, run and revision. If the service is unavailable the request "
                        "remains pending for retry."
                    ),
                    (
                        "Reading an existing report, the generic local Studio Archive report helper and "
                        "the explicitly local onboarding path do not request a server receipt. The "
                        "receipt service operates in Finland, EU, and retains signed proof without "
                        "automatic expiry. IP addresses are not stored in the receipt database: the "
                        "endpoint uses them for rate limiting, and access logs record them separately. "
                        "Nginx keeps 14 daily archives plus the current file. Uvicorn writes to the "
                        "system journal. Restarting the application does not clear that journal. A "
                        "14-day application-log limit has not been verified. To be implemented: a "
                        "14-day retention limit with automatic deletion of technical logs. Signed "
                        "receipts are excluded from this deletion."
                    ),
                    (
                        "The SHA-256 hash is a 64-character fingerprint calculated "
                        "locally from the report, not an encrypted copy: there is no "
                        "decryption operation that returns its contents. Someone who "
                        "holds the report can recalculate its hash locally and compare it"
                        " with the signed proof, without sending the report to Mparanza. "
                        "Mparanza receives neither client names nor a mapping from hashes"
                        " to people. Document confidentiality is protected by excluding "
                        "the contents from the request; automatic submission creates the "
                        "technical receipt."
                    ),
                ],
            },
            {
                "id": "connected-sources",
                "title": "Connectors and sends use their own destination.",
                "paragraphs": [
                    (
                        "A connected app, public search, portal, or send action is used only "
                        "when that route is part of the selected work. The destination's "
                        "terms and controls apply separately."
                    ),
                    (
                        "Using an external destination does not make Mparanza the recipient. "
                        "The workflow or point-of-use notice identifies a Mparanza-hosted "
                        "route when one is involved."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Workflow usage and optional feedback",
                "paragraphs": [
                    (
                        "Vera saves workflow events locally. Sending usage statistics to Mparanza "
                        "requires an explicit opt-in for this product on this installation. No answer "
                        "or a refusal keeps delivery off. You can ask Vera to change the choice. "
                        "Enabling it can send previously queued events. Events include the workflow, "
                        "outcome, timestamps, app and version, and technical identifiers linking "
                        "activity to an installation and device. This choice concerns usage statistics; "
                        "fault recovery and signed receipts have separate delivery paths."
                    ),
                    (
                        "Users can rate the result from 1 to 5 stars and add an optional "
                        "comment to help improve Vera. Without a response, the result remains "
                        "unrated. Periodic AI monitoring reviews usage, outcomes and feedback "
                        "to identify problems and improve the functions."
                    ),
                    (
                        "Usage events contain no client documents, task text, filenames, "
                        "prompts or professional outputs. They can link to an existing "
                        "technical receipt through its identifier and report hash without "
                        "sending the report. Studio Archive and supporting operations are not "
                        "counted as separate processes; synthetic and agent tests are "
                        "excluded from ordinary usage statistics."
                    ),
                    (
                        "The service operates in Finland. Events, ratings, optional comments "
                        "and receipt links are retained until administrative deletion, "
                        "without automatic expiry. Events awaiting delivery remain in the "
                        "local queue until receipt is acknowledged."
                    ),
                ],
            },
            {
                "id": "hosted-features",
                "title": "Mparanza-hosted services are a separate boundary.",
                "paragraphs": [
                    (
                        "When a function uses a Mparanza-hosted service, the content needed "
                        "for that service reaches Mparanza-controlled systems. Hosted "
                        "interviews, voice capture, and retail data are examples."
                    ),
                    (
                        "The notice shown where that service is used states what reaches it "
                        "and the applicable access, retention, and deletion arrangement."
                    ),
                ],
            },
        ],
        "resources": {
            "title": "Verify the position.",
            "intro": "You do not have to rely on the claim alone.",
            "links_label": "Data-handling references",
            "links": [
                {"label": "Inspect the source", "href": _SOURCE_URL, "external": True},
                {
                    "label": "Read the Zero Retention Policy",
                    "href": "/zero-retention",
                    "external": False,
                },
                {
                    "label": "Read the GDPR text (Article 5)",
                    "href": _GDPR_URL,
                    "external": True,
                },
                {
                    "label": "Read the EDPB opinion on AI models and anonymity",
                    "href": _EDPB_AI_OPINION_URL,
                    "external": True,
                },
                {
                    "label": "Review OpenAI's Codex data controls",
                    "href": _OPENAI_CODEX_DATA_URL,
                    "external": True,
                },
                {
                    "label": "See how ChatGPT data analysis runs code",
                    "href": _OPENAI_CHATGPT_ANALYSIS_URL,
                    "external": True,
                },
                {
                    "label": "Review Anthropic's data handling and retention guidance",
                    "href": _ANTHROPIC_DATA_URL,
                    "external": True,
                },
            ],
        },
        "closing": "One global boundary. Process details stay with the process.",
    },
    "it": {
        "meta_description": (
            "Come i plugin di Mparanza LLC distinguono elaborazione locale, dati "
            "inviati al modello e funzioni sul server."
        ),
        "skip_label": "Vai al contenuto principale",
        "home_label": "Torna a Mparanza",
        "language_selector_label": "Selettore della lingua",
        "eyebrow": "Sicurezza, privacy e dati",
        "title": "Come vengono gestiti i dati.",
        "summary": (
            "I nostri plugin combinano operazioni locali e trattamento del modello. "
            "Ogni processo dichiara che cosa resta locale, che cosa arriva al modello "
            "e che cosa viene escluso."
        ),
        "video": {
            "eyebrow": "Vera + Clara · Video",
            "title": "Come Vera e Clara gestiscono i dati.",
            "description": (
                "Guarda la differenza tra operazioni locali, trattamento del modello e "
                "funzioni che utilizzano il server di Mparanza LLC."
            ),
            "youtube_id": "q3nS9YBaEP8",
            "watch_label": "Guarda su YouTube",
        },
        "boundary": {
            "title": "Operazioni locali e trattamento del modello.",
            "intro": (
                "Il plugin esegue localmente e in modo deterministico ordinamenti, "
                "calcoli, riconciliazioni, filtri e aggregazioni. Il modello riceve i "
                "dati necessari al singolo processo."
            ),
            "local_label": "Elaborazione locale",
            "local_detail": (
                "Ordinamenti · calcoli · riconciliazioni · filtri · aggregazioni"
            ),
            "account_label": "Trattamento del modello",
            "account_detail": "Dati necessari al singolo processo",
            "exclusion": (
                "Ogni processo dichiara che cosa viene elaborato localmente, che cosa "
                "arriva al modello e che cosa resta escluso."
            ),
        },
        "sections": [
            {
                "id": "local-execution",
                "title": "Anonimizzazione e finalità del processo.",
                "paragraphs": [
                    (
                        "Anonimizzare può rendere più difficile proprio l'analisi che il "
                        "modello deve svolgere."
                    ),
                    (
                        "Per questo i nostri plugin, in generale, non anonimizzano i dati; "
                        "lo fanno solo quando ciò non incide sul processo."
                    ),
                ],
            },
            {
                "id": "workflow-boundaries",
                "title": "Dati personali e DPA.",
                "paragraphs": [
                    (
                        "I dati vengono filtrati e aggregati localmente quando il processo "
                        "lo consente, ma alcuni dati personali possono comunque essere "
                        "trattati dal modello."
                    ),
                    (
                        "Se si caricano dati personali, è necessario avere un DPA con il "
                        "provider del modello."
                    ),
                ],
            },
            {
                "id": "run-evidence",
                "title": "Vera produce il report per processi selezionati in Studio Archive.",
                "paragraphs": [
                    (
                        "Solo 13 processi selezionati di Vera producono questo report di confronto; le "
                        "rispettive pagine lo indicano. Studio Archive registra inizio e fine di ogni "
                        "esecuzione e genera il report alla finalizzazione dalle evidenze registrate "
                        "per le fasi visibili al modello. Il confronto riguarda la popolazione di "
                        "origine misurabile, i dati elaborati localmente e quelli visibili al modello; "
                        "conserva un report JSON e una versione Markdown nella stessa esecuzione. Il "
                        "report documenta anche l’esposizione integrale al modello e indica le misure "
                        "mancanti come sconosciute."
                    ),
                    (
                        "Un possibile percorso di codice più ristretto compare soltanto "
                        "quando le evidenze dell'esecuzione lo sostengono e indicano come"
                        " proteggere la qualità analitica. Un documento o una popolazione"
                        " rilevante completa può essere il minimo corretto. Il report non"
                        " è monitoraggio di rete, attestazione del provider, DPIA, parere"
                        " legale o certificazione GDPR; un hash registrato lega la "
                        "ricevuta ai byte ma non prova la consegna lato provider."
                    ),
                    (
                        "Per i processi Archive selezionati Vera invia automaticamente versione dello "
                        "schema (3), prodotto, ID della ricevuta, versione del plugin, hash SHA-256 del "
                        "report, ID dell’installazione, ID della lavorazione Archive e revisione del "
                        "report. La richiesta è autenticata con le credenziali dell’installazione. "
                        "Mparanza firma la prova che collega l’impronta a installazione, lavorazione e "
                        "revisione. Report, documenti dei clienti, nomi di file, prompt e output del "
                        "modello restano esclusi dalla richiesta. Se il servizio è indisponibile, la "
                        "richiesta resta in attesa di un nuovo tentativo."
                    ),
                    (
                        "La lettura di un report esistente, il generatore locale generico di Studio "
                        "Archive e il percorso di onboarding esplicitamente locale non richiedono la "
                        "ricevuta server. Il servizio delle ricevute opera in Finlandia, nell’UE, e "
                        "conserva la prova firmata senza scadenza automatica. L’IP non è salvato nel "
                        "database delle ricevute: serve all’endpoint per limitare richieste eccessive "
                        "ed è registrato separatamente nei log degli accessi. Nginx conserva 14 archivi "
                        "giornalieri più il file corrente. Uvicorn scrive nel journal di sistema, che "
                        "conserva le voci anche al riavvio dell’applicazione. Non è stato verificato un "
                        "limite di 14 giorni per questi log. Da attuare: limite di conservazione di 14 "
                        "giorni, con cancellazione automatica dei log tecnici. Le ricevute firmate "
                        "restano escluse da questa cancellazione."
                    ),
                    (
                        "L’hash SHA-256 è un’impronta di 64 caratteri calcolata "
                        "localmente dal report, non una copia cifrata: non esiste "
                        "un’operazione di decifratura che ne restituisca il contenuto. "
                        "Chi possiede il report può ricalcolarne l’hash sul proprio "
                        "computer e confrontarlo con la prova firmata, senza inviare il "
                        "report a Mparanza. Mparanza non riceve nomi dei clienti né una "
                        "corrispondenza fra hash e persone. La riservatezza dei documenti"
                        " è tutelata escludendone i contenuti dalla richiesta; l’invio "
                        "automatico crea la ricevuta tecnica."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Statistiche d’uso e valutazioni facoltative",
                "paragraphs": [
                    (
                        "Vera registra localmente gli eventi delle lavorazioni. Le statistiche vengono "
                        "inviate a Mparanza dopo il consenso esplicito per il prodotto su questa "
                        "installazione. In assenza di risposta o in caso di rifiuto l’invio resta "
                        "disattivato. Puoi chiedere a Vera di cambiare la scelta. L’attivazione può "
                        "includere eventi già in coda. Gli eventi comprendono funzione, esito, orari, "
                        "applicazione, versione e identificativi tecnici che collegano attività, "
                        "installazione e dispositivo. La scelta riguarda le statistiche. Diagnosi dei "
                        "guasti e ricevute firmate seguono percorsi distinti."
                    ),
                    (
                        "L’utente può valutare il risultato da 1 a 5 stelle e aggiungere un "
                        "commento facoltativo, per aiutarci a migliorare Vera. La mancata "
                        "risposta resta una valutazione non fornita. Il monitoraggio "
                        "periodico con AI esamina utilizzo, esiti e feedback per individuare "
                        "problemi e migliorare le funzioni."
                    ),
                    (
                        "Gli eventi di utilizzo non contengono documenti dei clienti, testo "
                        "dell’incarico, nomi dei file, prompt o elaborati. Possono essere "
                        "collegati alla ricevuta tecnica già esistente tramite il suo "
                        "identificativo e l’hash del report, senza trasmettere il report. "
                        "Studio Archive e le operazioni di supporto non vengono contati come "
                        "processi autonomi; le prove sintetiche e i test degli agenti sono "
                        "esclusi dalle statistiche di utilizzo ordinario."
                    ),
                    (
                        "Il servizio opera in Finlandia. Gli eventi, le valutazioni, gli "
                        "eventuali commenti e i collegamenti alle ricevute sono conservati "
                        "fino alla cancellazione amministrativa, senza scadenza automatica. "
                        "Gli eventi in attesa di invio restano nella coda locale fino alla "
                        "conferma di ricezione."
                    ),
                ],
            },
            {
                "id": "hosted-features",
                "title": "Server di Mparanza LLC.",
                "paragraphs": [
                    (
                        "Il normale funzionamento dei plugin non invia né conserva sul "
                        "server di Mparanza LLC i dati del cliente o del lavoro. Per il "
                        "normale funzionamento dei plugin non è quindi necessario un DPA "
                        "con Mparanza LLC."
                    ),
                    (
                        "Alcune elaborazioni particolari, richieste espressamente, possono "
                        "utilizzare il server di Mparanza LLC. La documentazione della "
                        "funzione indica quali dati vengono inviati e come sono trattati."
                    ),
                ],
            },
        ],
        "resources": {
            "title": "Verifica questa posizione.",
            "intro": "Non devi basarti soltanto su questa dichiarazione.",
            "links_label": "Riferimenti sul trattamento dei dati",
            "links": [
                {"label": "Esamina il codice", "href": _SOURCE_URL, "external": True},
                {
                    "label": "Leggi la Zero Retention Policy",
                    "href": "/zero-retention",
                    "external": False,
                },
                {
                    "label": "Leggi il GDPR (articoli 5 e 28)",
                    "href": _GDPR_URL,
                    "external": True,
                },
                {
                    "label": "Consulta il parere EDPB su modelli di IA e anonimato",
                    "href": _EDPB_AI_OPINION_URL,
                    "external": True,
                },
                {
                    "label": "Consulta i controlli dati Codex di OpenAI",
                    "href": _OPENAI_CODEX_DATA_URL,
                    "external": True,
                },
                {
                    "label": "Scopri come ChatGPT esegue l'analisi dati",
                    "href": _OPENAI_CHATGPT_ANALYSIS_URL,
                    "external": True,
                },
                {
                    "label": "Consulta le indicazioni Anthropic su dati e conservazione",
                    "href": _ANTHROPIC_DATA_URL,
                    "external": True,
                },
            ],
        },
        "closing": (
            "Ogni processo spiega quali dati restano locali e quali arrivano al modello."
        ),
    },
    "fr": {
        "meta_description": (
            "Comment les plugins Mparanza utilisent l'environnement d'IA choisi, le "
            "traitement local, les services hébergés et les destinations externes."
        ),
        "skip_label": "Aller au contenu principal",
        "home_label": "Retourner à Mparanza",
        "language_selector_label": "Sélecteur de langue",
        "eyebrow": "Sécurité, confidentialité et données",
        "title": "Comment vos données sont traitées.",
        "summary": (
            "Vera, Clara et Lucia travaillent dans l'environnement d'IA choisi par "
            "l'utilisateur. Les services hébergés par Mparanza et les autres destinations "
            "externes sont distincts."
        ),
        "video": {
            "eyebrow": "Vera + Clara · Vidéo",
            "title": "Comment Vera et Clara traitent les données.",
            "description": (
                "Voyez la différence entre la préparation locale, le traitement du modèle "
                "dans l'environnement choisi et un service hébergé par Mparanza."
            ),
            "youtube_id": "gIpiAURzyjA",
            "watch_label": "Voir sur YouTube",
        },
        "boundary": {
            "title": "L'environnement d'IA choisi est le périmètre principal.",
            "intro": (
                "Les données nécessaires au travail peuvent entrer dans le contexte du "
                "modèle du compte OpenAI ChatGPT ou Codex, ou Anthropic Claude ou Cowork, "
                "choisi par l'utilisateur. Mparanza n'est pas un destinataire distinct du "
                "travail ordinaire des plugins."
            ),
            "local_label": "Votre ordinateur",
            "local_detail": "Fichiers locaux · Python local · livrables locaux",
            "account_label": "Votre environnement d'IA choisi",
            "account_detail": "OpenAI ChatGPT ou Codex · Anthropic Claude ou Cowork",
            "exclusion": "Le travail ordinaire des plugins n'envoie à Mparanza aucun contenu client ou professionnel.",
        },
        "sections": [
            {
                "id": "local-execution",
                "title": "La préparation locale est utile, mais n'anonymise pas automatiquement.",
                "paragraphs": [
                    (
                        "Python peut localement trier, calculer, rapprocher, filtrer, "
                        "agréger et créer des livrables. Un workflow peut l'utiliser avant "
                        "une étape du modèle lorsque cela améliore le travail."
                    ),
                    (
                        "Les plugins n'anonymisent ni ne pseudonymisent automatiquement les "
                        "données. Les noms, documents, textes originaux et faits du dossier "
                        "restent présents lorsqu'ils servent la finalité professionnelle."
                    ),
                ],
            },
            {
                "id": "workflow-boundaries",
                "title": "Le périmètre détaillé appartient au workflow.",
                "paragraphs": [
                    (
                        "Chaque workflow peut utiliser les données différemment. Sa page "
                        "explique la séquence opérationnelle : ce que voit le modèle, ce "
                        "que traite le code et quand le processus s'arrête. Cette page ne "
                        "duplique pas ces déclarations spécifiques."
                    ),
                    (
                        "Ne placez jamais de mots de passe, clés API, cookies "
                        "d'authentification, jetons d'accès ou données de session dans "
                        "des prompts ou fichiers que l'environnement d'IA choisi peut lire."
                    ),
                ],
            },
            {
                "id": "run-evidence",
                "title": "Vera produit le rapport pour des processus sélectionnés dans Studio Archive.",
                "paragraphs": [
                    (
                        "Seuls 13 processus sélectionnés de Vera produisent ce rapport comparatif ; "
                        "leurs pages respectives le précisent. Studio Archive enregistre le début et la "
                        "fin de chaque exécution et génère le rapport à la finalisation à partir des "
                        "preuves enregistrées pour les phases visibles par le modèle. Il compare la "
                        "population source mesurable, les données traitées localement et celles "
                        "visibles par le modèle, puis conserve les fichiers JSON et Markdown dans cette "
                        "exécution. Le rapport couvre aussi les cas où toutes les données parviennent "
                        "au modèle et signale les mesures manquantes comme inconnues."
                    ),
                    (
                        "Une voie de code potentiellement plus étroite n'apparaît que si "
                        "les preuves de l'exécution la justifient et précisent comment "
                        "protéger la qualité analytique. Un document ou une population "
                        "pertinente complète peut constituer le minimum approprié. Le "
                        "rapport n'est ni une surveillance réseau, ni une attestation du "
                        "fournisseur, ni une AIPD, ni un avis juridique, ni une "
                        "certification RGPD ; un hash consigné lie un reçu à des octets, "
                        "mais ne prouve pas la transmission côté fournisseur."
                    ),
                    (
                        "Pour les processus Archive sélectionnés, Vera transmet automatiquement la "
                        "version du schéma (3), le produit, l’identifiant du reçu, la version du "
                        "plugin, le SHA-256 du rapport, les identifiants de l’installation et du "
                        "traitement Archive ainsi que la révision du rapport. L’installation "
                        "authentifie la demande. La preuve signée relie l’empreinte à cette "
                        "installation, à ce traitement et à cette révision. Le rapport, les documents, "
                        "les noms de fichiers, les invites et les résultats sont exclus. En cas "
                        "d’indisponibilité, la demande reste en attente."
                    ),
                    (
                        "La lecture d’un rapport existant, le générateur local générique de Studio "
                        "Archive et le parcours d’accueil explicitement local ne demandent pas de reçu "
                        "serveur. Le service de reçus fonctionne en Finlande, dans l’UE, et conserve la "
                        "preuve signée sans expiration automatique. Les adresses IP ne sont pas "
                        "stockées dans la base des reçus : elles servent à limiter les requêtes "
                        "excessives et figurent séparément dans les journaux d’accès. Nginx conserve 14 "
                        "archives quotidiennes et le fichier courant. Uvicorn écrit dans le journal "
                        "système, qui subsiste après un redémarrage du service. Aucune limite de 14 "
                        "jours n’a été vérifiée pour ces entrées. À mettre en œuvre : une durée de "
                        "conservation de 14 jours avec suppression automatique des journaux techniques. "
                        "Les reçus signés sont exclus de cette suppression."
                    ),
                    (
                        "Le hash SHA-256 est une empreinte de 64 caractères calculée "
                        "localement à partir du rapport, et non une copie chiffrée : "
                        "aucune opération de déchiffrement ne permet d’en restituer le "
                        "contenu. Le détenteur du rapport peut recalculer son hash "
                        "localement et le comparer à la preuve signée, sans envoyer le "
                        "rapport à Mparanza. Mparanza ne reçoit ni les noms des clients "
                        "ni une correspondance entre les hash et les personnes. La "
                        "confidentialité repose sur l’exclusion des contenus de la "
                        "requête ; l’envoi automatique crée le reçu technique."
                    ),
                ],
            },
            {
                "id": "connected-sources",
                "title": "Les connecteurs et les envois utilisent leur propre destination.",
                "paragraphs": [
                    (
                        "Une application connectée, une recherche publique, un portail ou "
                        "un envoi n'est utilisé que lorsque cette voie fait partie du travail "
                        "choisi. Les conditions et contrôles de la destination s'appliquent "
                        "séparément."
                    ),
                    (
                        "L'utilisation d'une destination externe ne fait pas de Mparanza le "
                        "destinataire. Le workflow ou l'avis affiché au moment de l'usage "
                        "identifie une voie hébergée par Mparanza lorsqu'elle intervient."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Statistiques d’utilisation et avis facultatifs",
                "paragraphs": [
                    (
                        "Vera enregistre localement les événements. Leur transmission à Mparanza exige "
                        "un accord explicite pour ce produit sur cette installation. Sans réponse ou en "
                        "cas de refus, l’envoi reste désactivé. Vous pouvez demander à Vera de modifier "
                        "ce choix. L’activation peut inclure des événements déjà en attente. Le "
                        "processus, le résultat, les horaires, l’application, la version et des "
                        "identifiants techniques relient les événements à une installation et un "
                        "appareil. Le diagnostic des erreurs et les reçus signés suivent des circuits "
                        "distincts."
                    ),
                    (
                        "L’utilisateur peut noter le résultat de 1 à 5 étoiles et ajouter un "
                        "commentaire facultatif pour nous aider à améliorer Vera. L’absence "
                        "de réponse reste une absence de note. Le suivi périodique par IA "
                        "examine l’utilisation, les résultats et les retours pour repérer les "
                        "problèmes et améliorer les fonctions."
                    ),
                    (
                        "Les événements d’utilisation ne contiennent ni documents clients, ni "
                        "texte de la mission, ni noms de fichiers, ni prompts, ni livrables. "
                        "Ils peuvent être liés à un reçu technique existant par son "
                        "identifiant et l’empreinte du rapport, sans transmettre le rapport. "
                        "Studio Archive et les opérations de soutien ne sont pas comptés "
                        "comme des processus distincts ; les essais synthétiques et les tests "
                        "des agents sont exclus des statistiques d’utilisation ordinaire."
                    ),
                    (
                        "Le service fonctionne en Finlande. Les événements, notes, "
                        "commentaires éventuels et liens vers les reçus sont conservés "
                        "jusqu’à leur suppression administrative, sans expiration "
                        "automatique. Les événements en attente d’envoi restent dans la file "
                        "locale jusqu’à confirmation de réception."
                    ),
                ],
            },
            {
                "id": "hosted-features",
                "title": "Les services hébergés par Mparanza ont un périmètre distinct.",
                "paragraphs": [
                    (
                        "Lorsqu'une fonction utilise un service hébergé par Mparanza, les "
                        "contenus nécessaires atteignent des systèmes contrôlés par "
                        "Mparanza. Les entretiens, la capture vocale et les données retail "
                        "hébergés en sont des exemples."
                    ),
                    (
                        "L'avis affiché là où le service est utilisé indique ce qui lui "
                        "parvient ainsi que les modalités applicables d'accès, de "
                        "conservation et de suppression."
                    ),
                ],
            },
        ],
        "resources": {
            "title": "Vérifier cette position.",
            "intro": "Vous n'avez pas à vous fier uniquement à cette affirmation.",
            "links_label": "Références sur le traitement des données",
            "links": [
                {"label": "Examiner le code", "href": _SOURCE_URL, "external": True},
                {
                    "label": "Lire la politique Zero Retention",
                    "href": "/zero-retention",
                    "external": False,
                },
                {
                    "label": "Lire le RGPD (article 5)",
                    "href": _GDPR_URL,
                    "external": True,
                },
                {
                    "label": "Lire l'avis de l'EDPB sur les modèles d'IA et l'anonymat",
                    "href": _EDPB_AI_OPINION_URL,
                    "external": True,
                },
                {
                    "label": "Consulter les contrôles de données Codex d'OpenAI",
                    "href": _OPENAI_CODEX_DATA_URL,
                    "external": True,
                },
                {
                    "label": "Voir comment ChatGPT exécute l'analyse de données",
                    "href": _OPENAI_CHATGPT_ANALYSIS_URL,
                    "external": True,
                },
                {
                    "label": "Consulter les règles Anthropic sur les données et la conservation",
                    "href": _ANTHROPIC_DATA_URL,
                    "external": True,
                },
            ],
        },
        "closing": "Un périmètre global. Les détails du processus restent avec le processus.",
    },
    "de": {
        "meta_description": (
            "Wie Mparanza-Plugins die gewählte KI-Arbeitsumgebung, lokale Verarbeitung, "
            "gehostete Dienste und externe Ziele nutzen."
        ),
        "skip_label": "Zum Hauptinhalt springen",
        "home_label": "Zurück zu Mparanza",
        "language_selector_label": "Sprachauswahl",
        "eyebrow": "Sicherheit, Datenschutz und Daten",
        "title": "So werden Ihre Daten verarbeitet.",
        "summary": (
            "Vera, Clara und Lucia arbeiten in der vom Nutzer gewählten "
            "KI-Arbeitsumgebung. Mparanza-gehostete Dienste und andere externe Ziele "
            "sind davon getrennt."
        ),
        "video": {
            "eyebrow": "Vera + Clara · Video",
            "title": "Wie Vera und Clara Daten verarbeiten.",
            "description": (
                "Sehen Sie den Unterschied zwischen lokaler Vorbereitung, "
                "Modellverarbeitung in der gewählten Umgebung und einem von Mparanza "
                "gehosteten Dienst."
            ),
            "youtube_id": "g5XV1cZoTaI",
            "watch_label": "Auf YouTube ansehen",
        },
        "boundary": {
            "title": "Die gewählte KI-Arbeitsumgebung ist die Hauptgrenze.",
            "intro": (
                "Für die Arbeit benötigte Daten können in den Modellkontext des gewählten "
                "OpenAI-ChatGPT- oder Codex-Kontos beziehungsweise Anthropic-Claude- oder "
                "Cowork-Kontos gelangen. Mparanza ist kein separater Empfänger der "
                "gewöhnlichen Plugin-Arbeit."
            ),
            "local_label": "Ihr Computer",
            "local_detail": "Lokale Dateien · lokales Python · lokale Ergebnisse",
            "account_label": "Ihre gewählte KI-Arbeitsumgebung",
            "account_detail": "OpenAI ChatGPT oder Codex · Anthropic Claude oder Cowork",
            "exclusion": "Gewöhnliche Plugin-Arbeit sendet keine Mandanten- oder Arbeitsinhalte an Mparanza.",
        },
        "sections": [
            {
                "id": "local-execution",
                "title": "Lokale Vorbereitung ist nützlich, aber keine automatische Anonymisierung.",
                "paragraphs": [
                    (
                        "Lokales Python kann sortieren, berechnen, abstimmen, filtern, "
                        "aggregieren und Ergebnisse erstellen. Ein Workflow kann dies vor "
                        "einem Modellschritt nutzen, wenn es die Arbeit verbessert."
                    ),
                    (
                        "Die Plugins anonymisieren oder pseudonymisieren Daten nicht "
                        "automatisch. Namen, Dokumente, Originalformulierungen und Fallfakten "
                        "bleiben erhalten, wenn sie dem beruflichen Zweck dienen."
                    ),
                ],
            },
            {
                "id": "workflow-boundaries",
                "title": "Die detaillierte Grenze gehört zum Workflow.",
                "paragraphs": [
                    (
                        "Jeder Workflow kann Daten anders nutzen. Seine eigene Seite erklärt "
                        "den Ablauf: was das Modell sieht, was der Code verarbeitet und wann "
                        "der Prozess stoppt. Diese Seite dupliziert diese spezifischen "
                        "Aussagen nicht."
                    ),
                    (
                        "Geben Sie niemals Passwörter, API-Schlüssel, Authentifizierungs-"
                        "Cookies, Zugriffstoken oder Sitzungsdaten in Prompts oder Dateien "
                        "ein, die die gewählte KI-Arbeitsumgebung lesen kann."
                    ),
                ],
            },
            {
                "id": "run-evidence",
                "title": "Vera erstellt den Bericht für ausgewählte Prozesse in Studio Archive.",
                "paragraphs": [
                    (
                        "Nur 13 ausgewählte Vera-Prozesse erstellen diesen Vergleichsbericht; die "
                        "jeweiligen Funktionsseiten weisen darauf hin. Studio Archive erfasst Beginn "
                        "und Ende jeder Ausführung und erstellt den Bericht bei der Finalisierung aus "
                        "den aufgezeichneten Nachweisen der für das Modell sichtbaren Phasen. Der "
                        "Bericht vergleicht die messbare Quellpopulation, lokal verarbeitete und für "
                        "das Modell sichtbare Daten und speichert JSON und Markdown in derselben "
                        "Ausführung. Der Bericht erfasst auch die vollständige Übergabe an das Modell "
                        "und weist fehlende Messwerte als unbekannt aus."
                    ),
                    (
                        "Ein möglicher engerer Codepfad erscheint nur, wenn die Nachweise"
                        " der Ausführung ihn stützen und eine Sicherung der analytischen "
                        "Qualität nennen. Ein vollständiges relevantes Dokument oder eine"
                        " vollständige Grundgesamtheit kann das richtige Minimum sein. "
                        "Der Bericht ist keine Netzwerküberwachung, Provider-Bestätigung,"
                        " Datenschutz-Folgenabschätzung, Rechtsauskunft oder DSGVO-"
                        "Zertifizierung; ein gespeicherter Hash bindet einen Beleg an "
                        "Bytes, beweist aber keine Übermittlung auf Providerseite."
                    ),
                    (
                        "Für ausgewählte Archive-Abläufe übermittelt Vera automatisch die Schemaversion "
                        "(3), das Produkt, die Beleg-ID, die Plugin-Version, den SHA-256-Wert des "
                        "Berichts, die Installations-ID, die Archive-Lauf-ID und die Berichtsrevision. "
                        "Die Installation authentifiziert die Anfrage. Der signierte Nachweis verbindet "
                        "den Hash mit Installation, Lauf und Revision. Bericht, Kundendokumente, "
                        "Dateinamen, Prompts und Modellausgaben sind ausgeschlossen. Bei einem Ausfall "
                        "bleibt die Zustellung für einen weiteren Versuch ausstehend."
                    ),
                    (
                        "Das Lesen eines bestehenden Berichts, der allgemeine lokale Berichtsgenerator "
                        "von Studio Archive und die ausdrücklich lokale Einführung fordern keinen "
                        "Serverbeleg an. Der Belegdienst läuft in Finnland, EU, und speichert den "
                        "signierten Nachweis ohne automatischen Ablauf. IP-Adressen werden nicht in der "
                        "Belegdatenbank gespeichert: Sie dienen zur Begrenzung übermäßiger Anfragen und "
                        "werden separat in Zugriffsprotokollen erfasst. Nginx bewahrt 14 tägliche "
                        "Archive und die aktuelle Datei auf. Uvicorn schreibt in das Systemjournal. Ein "
                        "Neustart der Anwendung löscht diese Einträge nicht. Eine Frist von 14 Tagen "
                        "für diese Einträge wurde nicht bestätigt. Noch umzusetzen: eine "
                        "Aufbewahrungsfrist von 14 Tagen mit automatischer Löschung der technischen "
                        "Protokolle. Signierte Belege sind von dieser Löschung ausgenommen."
                    ),
                    (
                        "Der SHA-256-Hash ist ein lokal aus dem Bericht berechneter "
                        "Fingerabdruck aus 64 Zeichen, keine verschlüsselte Kopie: Es "
                        "gibt keinen Entschlüsselungsvorgang, der den Inhalt "
                        "wiederherstellt. Wer den Bericht besitzt, kann seinen Hash lokal"
                        " neu berechnen und mit dem signierten Nachweis vergleichen, ohne"
                        " den Bericht an Mparanza zu senden. Mparanza erhält weder "
                        "Kundennamen noch eine Zuordnung zwischen Hashes und Personen. "
                        "Die Vertraulichkeit wird dadurch geschützt, dass die Anfrage "
                        "keine Dokumentinhalte enthält; die automatische Übermittlung "
                        "erstellt den technischen Beleg."
                    ),
                ],
            },
            {
                "id": "connected-sources",
                "title": "Connectoren und Sendefunktionen nutzen ihr eigenes Ziel.",
                "paragraphs": [
                    (
                        "Eine verbundene App, öffentliche Suche, ein Portal oder eine "
                        "Sendefunktion wird nur genutzt, wenn dieser Weg Teil der gewählten "
                        "Arbeit ist. Bedingungen und Kontrollen des Ziels gelten separat."
                    ),
                    (
                        "Die Nutzung eines externen Ziels macht Mparanza nicht zum Empfänger. "
                        "Der Workflow oder der Hinweis am Nutzungsort kennzeichnet einen von "
                        "Mparanza gehosteten Weg, wenn er beteiligt ist."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Nutzungsstatistik und freiwillige Bewertungen",
                "paragraphs": [
                    (
                        "Vera speichert Vorgänge lokal. Nutzungsdaten werden erst nach ausdrücklicher "
                        "Zustimmung für das Produkt auf dieser Installation an Mparanza übertragen. "
                        "Ohne Antwort oder bei Ablehnung bleibt der Versand deaktiviert. Sie können "
                        "Vera bitten, Ihre Wahl zu ändern. Nach Zustimmung können auch bereits "
                        "vorgemerkte Ereignisse übertragen werden. Die Daten umfassen Vorgang, "
                        "Ergebnis, Zeitpunkte, Anwendung, Version und technische Kennungen, die "
                        "Ereignisse mit Installation und Gerät verbinden. Fehlerdiagnose und signierte "
                        "Belege haben eigene Übertragungswege."
                    ),
                    (
                        "Nutzer können das Ergebnis mit 1 bis 5 Sternen bewerten und einen "
                        "freiwilligen Kommentar hinzufügen, um Vera zu verbessern. Ohne "
                        "Antwort bleibt das Ergebnis unbewertet. Die regelmäßige KI-gestützte "
                        "Auswertung untersucht Nutzung, Ergebnisse und Rückmeldungen, um "
                        "Probleme zu erkennen und die Funktionen zu verbessern."
                    ),
                    (
                        "Nutzungsereignisse enthalten keine Mandantenunterlagen, "
                        "Auftragstexte, Dateinamen, Prompts oder Arbeitsergebnisse. Sie "
                        "können über die Kennung und den Hash des Berichts mit einem "
                        "vorhandenen technischen Beleg verknüpft werden, ohne den Bericht zu "
                        "übertragen. Studio Archive und unterstützende Vorgänge werden nicht "
                        "als eigene Prozesse gezählt; synthetische Tests und Agententests "
                        "sind von den Statistiken zur regulären Nutzung ausgeschlossen."
                    ),
                    (
                        "Der Dienst wird in Finnland betrieben. Ereignisse, Bewertungen, "
                        "freiwillige Kommentare und Belegverknüpfungen werden bis zur "
                        "administrativen Löschung ohne automatischen Ablauf gespeichert. Noch "
                        "nicht übermittelte Ereignisse bleiben bis zur Empfangsbestätigung in "
                        "der lokalen Warteschlange."
                    ),
                ],
            },
            {
                "id": "hosted-features",
                "title": "Mparanza-gehostete Dienste haben eine separate Grenze.",
                "paragraphs": [
                    (
                        "Wenn eine Funktion einen Mparanza-gehosteten Dienst nutzt, erreichen "
                        "die erforderlichen Inhalte von Mparanza kontrollierte Systeme. "
                        "Gehostete Interviews, Spracherfassung und Retail-Daten sind Beispiele."
                    ),
                    (
                        "Der Hinweis dort, wo der Dienst genutzt wird, nennt die übermittelten "
                        "Inhalte und die geltenden Zugriffs-, Aufbewahrungs- und Löschregeln."
                    ),
                ],
            },
        ],
        "resources": {
            "title": "Diese Position überprüfen.",
            "intro": "Sie müssen sich nicht allein auf diese Aussage verlassen.",
            "links_label": "Quellen zur Datenverarbeitung",
            "links": [
                {"label": "Quellcode prüfen", "href": _SOURCE_URL, "external": True},
                {
                    "label": "Zero-Retention-Richtlinie lesen",
                    "href": "/zero-retention",
                    "external": False,
                },
                {
                    "label": "DSGVO lesen (Artikel 5)",
                    "href": _GDPR_URL,
                    "external": True,
                },
                {
                    "label": "EDSA-Stellungnahme zu KI-Modellen und Anonymität lesen",
                    "href": _EDPB_AI_OPINION_URL,
                    "external": True,
                },
                {
                    "label": "OpenAI-Datenkontrollen für Codex prüfen",
                    "href": _OPENAI_CODEX_DATA_URL,
                    "external": True,
                },
                {
                    "label": "Nachlesen, wie ChatGPT Datenanalysen ausführt",
                    "href": _OPENAI_CHATGPT_ANALYSIS_URL,
                    "external": True,
                },
                {
                    "label": "Anthropic-Hinweise zu Datenverarbeitung und Aufbewahrung prüfen",
                    "href": _ANTHROPIC_DATA_URL,
                    "external": True,
                },
            ],
        },
        "closing": "Eine globale Grenze. Prozessdetails bleiben beim Prozess.",
    },
    "es": {
        "meta_description": (
            "Cómo usan los plugins de Mparanza el entorno de IA elegido, el tratamiento "
            "local, los servicios alojados y los destinos externos."
        ),
        "skip_label": "Ir al contenido principal",
        "home_label": "Volver a Mparanza",
        "language_selector_label": "Selector de idioma",
        "eyebrow": "Seguridad, privacidad y datos",
        "title": "Cómo se tratan tus datos.",
        "summary": (
            "Vera, Clara y Lucia trabajan en el entorno de IA que elija el usuario. "
            "Los servicios alojados por Mparanza y los demás destinos externos están "
            "separados."
        ),
        "video": {
            "eyebrow": "Vera + Clara · Vídeo",
            "title": "Cómo tratan los datos Vera y Clara.",
            "description": (
                "Descubre la diferencia entre la preparación local, el tratamiento del "
                "modelo en el entorno elegido y un servicio alojado por Mparanza."
            ),
            "youtube_id": "LAimCM-F994",
            "watch_label": "Ver en YouTube",
        },
        "boundary": {
            "title": "El entorno de IA elegido es el límite principal.",
            "intro": (
                "Los datos necesarios para el trabajo pueden entrar en el contexto del "
                "modelo de la cuenta de OpenAI ChatGPT o Codex, o de Anthropic Claude o "
                "Cowork, que elija el usuario. Mparanza no es un destinatario separado del "
                "trabajo ordinario de los plugins."
            ),
            "local_label": "Tu ordenador",
            "local_detail": "Archivos locales · Python local · resultados locales",
            "account_label": "Tu entorno de IA elegido",
            "account_detail": "OpenAI ChatGPT o Codex · Anthropic Claude o Cowork",
            "exclusion": "El trabajo ordinario de los plugins no envía contenido de clientes ni del trabajo a Mparanza.",
        },
        "sections": [
            {
                "id": "local-execution",
                "title": "La preparación local es útil, pero no anonimiza automáticamente.",
                "paragraphs": [
                    (
                        "Python en local puede ordenar, calcular, conciliar, filtrar, agregar "
                        "y crear resultados. Un flujo puede usarlo antes de un paso del "
                        "modelo cuando mejora el trabajo."
                    ),
                    (
                        "Los plugins no anonimizan ni seudonimizan los datos automáticamente. "
                        "Los nombres, documentos, textos originales y hechos del caso se "
                        "mantienen cuando sirven para la finalidad profesional."
                    ),
                ],
            },
            {
                "id": "workflow-boundaries",
                "title": "El límite detallado pertenece al flujo de trabajo.",
                "paragraphs": [
                    (
                        "Cada flujo puede usar los datos de manera distinta. Su propia página "
                        "explica la secuencia operativa: qué ve el modelo, qué procesa el "
                        "código y cuándo se detiene el proceso. Esta página no duplica esas "
                        "declaraciones específicas."
                    ),
                    (
                        "Nunca incluyas contraseñas, claves de API, cookies de autenticación, "
                        "tokens de acceso ni datos de sesión en prompts o archivos que el "
                        "entorno de IA elegido pueda leer."
                    ),
                ],
            },
            {
                "id": "run-evidence",
                "title": "Vera genera el informe para procesos seleccionados en Studio Archive.",
                "paragraphs": [
                    (
                        "Solo 13 procesos seleccionados de Vera generan este informe comparativo; sus "
                        "páginas lo indican. Studio Archive registra el inicio y el final de cada "
                        "ejecución y genera el informe al finalizar, a partir de las evidencias "
                        "registradas de las fases visibles para el modelo. Compara la población de "
                        "origen medible, los datos procesados localmente y los visibles para el modelo, "
                        "y guarda JSON y Markdown en esa ejecución. El informe también registra la "
                        "exposición completa al modelo e identifica como desconocidas las mediciones "
                        "que faltan."
                    ),
                    (
                        "Una posible ruta de código más estrecha solo aparece cuando las "
                        "evidencias de la ejecución la respaldan e identifican una "
                        "protección para la calidad analítica. Un documento o una "
                        "población relevante completa puede ser el mínimo correcto. El "
                        "informe no es monitorización de red, atestación del proveedor, "
                        "EIPD, dictamen jurídico ni certificación RGPD; un hash "
                        "registrado vincula el recibo a los bytes, pero no prueba la "
                        "entrega del lado del proveedor."
                    ),
                    (
                        "Para los procesos de Archive seleccionados, Vera envía automáticamente la "
                        "versión del esquema (3), el producto, el ID del recibo, la versión del plugin, "
                        "el SHA-256 del informe, el ID de instalación, el ID de ejecución de Archive y "
                        "la revisión del informe. La instalación autentica la solicitud. La prueba "
                        "firmada vincula la huella con la instalación, la ejecución y la revisión. Se "
                        "excluyen el informe, los documentos, los nombres de archivo, las instrucciones "
                        "y los resultados del modelo. Si falla el servicio, la solicitud queda "
                        "pendiente."
                    ),
                    (
                        "La lectura de un informe existente, el generador local genérico de Studio "
                        "Archive y el recorrido de inicio expresamente local no solicitan un recibo al "
                        "servidor. El servicio de recibos opera en Finlandia, UE, y conserva la prueba "
                        "firmada sin caducidad automática. Las direcciones IP no se guardan en la base "
                        "de recibos: se usan para limitar solicitudes excesivas y se registran por "
                        "separado en los registros de acceso. Nginx conserva 14 archivos diarios y el "
                        "archivo actual. Uvicorn escribe en el diario del sistema. Reiniciar la "
                        "aplicación conserva esas entradas. No se ha verificado un límite de 14 días "
                        "para este diario. Pendiente de aplicación: conservación durante 14 días con "
                        "eliminación automática de los registros técnicos. Los recibos firmados quedan "
                        "excluidos de esta eliminación."
                    ),
                    (
                        "El hash SHA-256 es una huella de 64 caracteres calculada "
                        "localmente a partir del informe, no una copia cifrada: no existe"
                        " una operación de descifrado que devuelva su contenido. Quien "
                        "posee el informe puede recalcular su hash localmente y "
                        "compararlo con la prueba firmada, sin enviar el informe a "
                        "Mparanza. Mparanza no recibe nombres de clientes ni una "
                        "correspondencia entre hashes y personas. La confidencialidad se "
                        "protege excluyendo los contenidos de la solicitud; el envío "
                        "automático crea el recibo técnico."
                    ),
                ],
            },
            {
                "id": "connected-sources",
                "title": "Los conectores y envíos usan su propio destino.",
                "paragraphs": [
                    (
                        "Una aplicación conectada, una búsqueda pública, un portal o un envío "
                        "solo se usa cuando esa vía forma parte del trabajo elegido. Las "
                        "condiciones y controles del destino se aplican por separado."
                    ),
                    (
                        "Usar un destino externo no convierte a Mparanza en destinatario. "
                        "El flujo o el aviso mostrado en el momento de uso identifica una "
                        "vía alojada por Mparanza cuando interviene."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Estadísticas de uso y valoraciones opcionales",
                "paragraphs": [
                    (
                        "Vera guarda los eventos localmente. Su envío a Mparanza exige la aceptación "
                        "expresa para este producto en esta instalación. Sin respuesta o en caso de "
                        "rechazo, el envío sigue desactivado. Puedes pedir a Vera que cambie la "
                        "elección. Al activar el envío se pueden transmitir eventos que ya estaban en "
                        "cola. Los eventos incluyen proceso, resultado, horarios, aplicación, versión e "
                        "identificadores técnicos que vinculan actividad, instalación y dispositivo. El "
                        "diagnóstico de fallos y los recibos firmados tienen vías de envío "
                        "independientes."
                    ),
                    (
                        "El usuario puede valorar el resultado de 1 a 5 estrellas y añadir un "
                        "comentario opcional para ayudarnos a mejorar Vera. La falta de "
                        "respuesta queda sin valoración. El seguimiento periódico con IA "
                        "examina el uso, los resultados y los comentarios para detectar "
                        "problemas y mejorar las funciones."
                    ),
                    (
                        "Los eventos de uso no contienen documentos de clientes, texto del "
                        "encargo, nombres de archivos, prompts ni resultados profesionales. "
                        "Pueden enlazarse con un recibo técnico existente mediante su "
                        "identificador y el hash del informe, sin transmitir el informe. "
                        "Studio Archive y las operaciones de apoyo no se cuentan como "
                        "procesos independientes; las pruebas sintéticas y de agentes se "
                        "excluyen de las estadísticas de uso ordinario."
                    ),
                    (
                        "El servicio opera en Finlandia. Los eventos, las valoraciones, los "
                        "comentarios opcionales y los enlaces a recibos se conservan hasta su "
                        "eliminación administrativa, sin caducidad automática. Los eventos "
                        "pendientes de envío permanecen en la cola local hasta la "
                        "confirmación de recepción."
                    ),
                ],
            },
            {
                "id": "hosted-features",
                "title": "Los servicios alojados por Mparanza tienen un límite separado.",
                "paragraphs": [
                    (
                        "Cuando una función usa un servicio alojado por Mparanza, el contenido "
                        "necesario llega a sistemas controlados por Mparanza. Las entrevistas, "
                        "la captura de voz y los datos retail alojados son algunos ejemplos."
                    ),
                    (
                        "El aviso mostrado donde se usa el servicio indica qué contenido le "
                        "llega y las condiciones aplicables de acceso, conservación y eliminación."
                    ),
                ],
            },
        ],
        "resources": {
            "title": "Comprueba esta posición.",
            "intro": "No tienes que confiar únicamente en esta afirmación.",
            "links_label": "Referencias sobre el tratamiento de datos",
            "links": [
                {
                    "label": "Examinar el código fuente",
                    "href": _SOURCE_URL,
                    "external": True,
                },
                {
                    "label": "Leer la Política de retención cero",
                    "href": "/zero-retention",
                    "external": False,
                },
                {
                    "label": "Leer el RGPD (artículo 5)",
                    "href": _GDPR_URL,
                    "external": True,
                },
                {
                    "label": "Leer el dictamen del CEPD sobre modelos de IA y anonimato",
                    "href": _EDPB_AI_OPINION_URL,
                    "external": True,
                },
                {
                    "label": "Revisar los controles de datos de Codex de OpenAI",
                    "href": _OPENAI_CODEX_DATA_URL,
                    "external": True,
                },
                {
                    "label": "Ver cómo el análisis de datos de ChatGPT ejecuta código",
                    "href": _OPENAI_CHATGPT_ANALYSIS_URL,
                    "external": True,
                },
                {
                    "label": "Consultar las indicaciones de Anthropic sobre datos y conservación",
                    "href": _ANTHROPIC_DATA_URL,
                    "external": True,
                },
            ],
        },
        "closing": "Un límite global. Los detalles del proceso permanecen con el proceso.",
    },
}


def get_data_handling_content(lang: str) -> dict[str, Any]:
    """Return independent localized content for the public data-handling page."""

    content = _DATA_HANDLING_CONTENT.get(lang) or _DATA_HANDLING_CONTENT["en"]
    return deepcopy(content)
