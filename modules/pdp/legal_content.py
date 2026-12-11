from __future__ import annotations

"""Legal page copy for the public Mparanza site."""

from typing import Any

__all__ = [
    "CONTACT_EMAIL",
    "LEGAL_EFFECTIVE_DATE",
    "LEGAL_PAGES",
    "SUPPORT_EMAIL",
    "ZERO_RETENTION_EFFECTIVE_DATE",
    "get_legal_page",
]

CONTACT_EMAIL = "fabio@mparanza.com"
SUPPORT_EMAIL = "fabio@mparanza.com"
LEGAL_EFFECTIVE_DATE = "July 31, 2026"
ZERO_RETENTION_EFFECTIVE_DATE = "October 17, 2026"

LEGAL_PAGES: dict[str, dict[str, Any]] = {
    "zero-retention": {
        "title": "Zero Retention Policy",
        "eyebrow": "Mparanza LLC · Privacy notice",
        "effective_date": ZERO_RETENTION_EFFECTIVE_DATE,
        "summary": (
            "Mparanza LLC's products use two processing categories: ordinary plugin "
            "functions and Mparanza LLC-hosted services. Ordinary plugin functions "
            "run in the OpenAI Codex or Anthropic Cowork account and workspace you "
            "choose. Mparanza LLC does not receive or retain Customer Content merely "
            "because you use these functions, and the plugins do not automatically "
            "anonymize that content. Mparanza LLC-hosted services receive the Customer "
            "Content needed to provide those services and handle it according to the "
            "retention and deletion rules described below."
        ),
        "sections": [
            {
                "id": "commitment",
                "title": "What Zero Retention Means",
                "paragraphs": [
                    (
                        "Zero retention is a design objective for Customer Content "
                        "on systems that Mparanza LLC controls, not a claim that every "
                        "hosted service stores nothing. Customer Content means files, "
                        "datasets, prompts, instructions, recordings, transcripts, "
                        "reports, comments, and workflow outputs submitted for processing."
                    ),
                    (
                        "Ordinary plugin functions run in your selected OpenAI Codex "
                        "or Anthropic Cowork account and workspace without sending "
                        "Customer Content to Mparanza LLC. "
                        "Mparanza LLC-hosted services receive the content described for each "
                        "service and follow the retention and deletion arrangements below."
                    ),
                    (
                        "Authentication, delivery, security, legal, saved-service, "
                        "and external-service records are also addressed below."
                    ),
                ],
            },
            {
                "id": "scope",
                "title": "Scope",
                "paragraphs": [
                    (
                        "This policy applies to mparanza.com, Mparanza LLC-hosted "
                        "tools, downloadable plugins, authentication and download "
                        "flows, support communications, and other Mparanza LLC services "
                        "that link to it. It explains both retention and the wider "
                        "handling of personal information."
                    ),
                    (
                        "Mparanza LLC-controlled systems are systems that Mparanza LLC "
                        "operates or can directly administer. Your own device, "
                        "selected Codex or Cowork account and workspace, connected "
                        "services, email provider, "
                        "and other externally operated systems are not "
                        "Mparanza LLC-controlled systems."
                    ),
                    (
                        "If you use Mparanza LLC for an organization, you are "
                        "responsible for giving required notices and obtaining "
                        "the rights and permissions needed for information you "
                        "choose to process."
                    ),
                ],
            },
            {
                "id": "local-plugins",
                "title": "Ordinary Plugin Functions",
                "paragraphs": [
                    (
                        "Ordinary plugin functions run in your "
                        "selected OpenAI Codex or Anthropic Cowork "
                        "account and workspace. Files, scripts, and "
                        "outputs may stay on your computer, while "
                        "content the selected host reads can enter "
                        "its model context under that account. "
                        "Mparanza LLC does not receive, access, or "
                        "retain that Customer Content merely "
                        "because you use the plugin, and the plugin "
                        "does not automatically anonymize it."
                    ),
                    (
                        "Your selected Codex or Cowork account, "
                        "workspace settings, connectors, and other "
                        "services process information under their "
                        "own arrangements. If a plugin clearly "
                        "invokes a Mparanza LLC-hosted service, "
                        "that category is covered by the next "
                        "section."
                    ),
                    (
                        "Vera and Clara are available as plugins "
                        "for Codex and Cowork. They work with "
                        "material supplied in the session and with "
                        "callable connected apps. Direct folder "
                        "access, persistent project files, local "
                        "tools, and durable deliverables depend on "
                        "the selected host and its capabilities. "
                        "Vera also works with Google Antigravity "
                        "and, subject to available tools and model "
                        "capabilities, local-model environments."
                    ),
                    (
                        "Vera's Studio Archive uses two non-hosted "
                        "message routes. Gmail is searched through "
                        "a separately connected Gmail connector in "
                        "ChatGPT, Codex, or Cowork. WhatsApp is "
                        "inspected only from Codex Desktop with "
                        "Computer Use in the WhatsApp Desktop app "
                        "already opened and authenticated by the "
                        "professional. Neither route creates a "
                        "Gmail or WhatsApp message store on "
                        "Mparanza LLC-controlled systems. Content "
                        "read by the selected host may still enter "
                        "the model context under the user's OpenAI "
                        "or Anthropic account."
                    ),
                ],
            },
            {
                "id": "hosted-features",
                "title": "Mparanza LLC-Hosted Services",
                "paragraphs": [
                    (
                        "When you explicitly use a Mparanza LLC-hosted service, the "
                        "content needed for that service reaches Mparanza LLC-controlled "
                        "systems. Hosted processing may create uploads, temporary "
                        "files, session or job state, extracted content, generated "
                        "outputs, recordings, transcripts, or review artifacts."
                    ),
                    (
                        "Some hosted services process a request without intentionally "
                        "preserving durable feature state. Others intentionally "
                        "save a deck, template, checking session, interview, report, "
                        "or output so it can be resumed, reviewed, shared, retried, "
                        "or retrieved. Those saved records are exceptions to the "
                        "zero-retention objective until they are deleted."
                    ),
                    (
                        "Closing a browser, completing a job, archiving a project, "
                        "or allowing a link to expire does not necessarily delete "
                        "the underlying hosted data. Mparanza LLC's product development "
                        "is focused on ordinary plugin functions and reducing these "
                        "hosted retention exceptions."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Workflow usage and optional feedback",
                "paragraphs": [
                    (
                        "Vera, Clara and Lucia save workflow events locally. Sending usage statistics "
                        "to Mparanza LLC requires an explicit opt-in for this product on this installation. "
                        "No answer or a refusal keeps delivery off. You can ask Vera to change the "
                        "choice. Enabling it can send previously queued events. Events include the "
                        "workflow, outcome, timestamps, app and version, and technical identifiers "
                        "linking activity to an installation and device. This choice concerns usage "
                        "statistics; fault recovery and signed receipts have separate delivery paths."
                    ),
                    (
                        "Users can rate the result from 1 to 5 stars and add an optional "
                        "comment to help improve the product. Without a response, the result "
                        "remains unrated. Periodic "
                        "AI monitoring reviews usage, outcomes and feedback to identify "
                        "problems and improve the functions."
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
                "links": [
                    {
                        "label": "Vera usage monitoring",
                        "href": "/static/shared/vera-compliance/index.html#monitoraggio-utilizzo",
                    },
                    {
                        "label": "Technical description and transmitted fields",
                        "href": "https://github.com/fabioannovazzi/app_files/blob/af52ef999/plugins/vera/privacy/services/workflow-usage.json",
                    },
                ],
            },
            {
                "id": "run-receipts",
                "title": "Product Technical Receipts",
                "paragraphs": [
                    (
                        "For selected Archive workflows Vera automatically submits the schema version "
                        "(3), product, receipt ID, plugin version, SHA-256 of the report, installation "
                        "ID, Archive run ID and report revision. Installation credentials authenticate "
                        "the request. Mparanza LLC signs the proof without the report, client data, "
                        "filenames, prompts or model output. The proof links the digest to that "
                        "installation, run and revision. If the service is unavailable the request "
                        "remains pending for retry. Older schema-1 proofs contain four fields; schema 2 "
                        "also includes the product name. Reading an existing report or using the "
                        "local-only path does not request a new receipt."
                    ),
                    (
                        "The service operates on servers in Finland, in the European "
                        "Union. It adds a server timestamp and signature and retains the "
                        "signed proof without automatic expiry or deletion. The receipt "
                        "establishes existence, server time and integrity of the matching"
                        " report; it does not certify GDPR compliance, provider delivery "
                        "or the identity of the person who submitted the digest."
                    ),
                    (
                        "Mparanza LLC has no names, client identifiers or correspondence "
                        "between those hashes and the people described in the local "
                        "reports. On these premises, we consider the stored hashes "
                        "anonymous in relation to the people in those reports. Connection"
                        " logs are separate from this proof."
                    ),
                    (
                        "An IP address is not needed to create or verify a receipt and is not stored in "
                        "the receipt database. The endpoint uses it to limit excessive requests; access "
                        "logs also record it. Nginx retains 14 daily archives plus the current file. "
                        "Uvicorn writes to the system journal. Restarting the application does not "
                        "clear that journal. A 14-day application-log limit has not been verified. "
                        "These log rules do not set an expiry for receipts. The technical check on 7 "
                        "October 2026 observed the IP address, requested URL and HTTP status in the "
                        "application log. A verification URL may include the receipt ID and the hash "
                        "submitted for comparison; it contains neither the report nor the client’s "
                        "documents."
                    ),
                    (
                        "The SHA-256 hash is a 64-character fingerprint calculated on the user’s "
                        "computer from the local report. It is not an encrypted copy: there is no "
                        "decryption operation that returns the report’s contents. For example, the "
                        "studio keeps its report and Mparanza keeps the signed proof of its "
                        "fingerprint. To check the correspondence later, the studio recalculates the "
                        "hash locally and compares it with the signed proof. The report need not be "
                        "sent to Mparanza for this comparison. The random ID identifies the receipt, "
                        "not a client. Document confidentiality is protected by excluding the contents "
                        "from the request; automatic submission creates the technical proof. An "
                        "explicitly local-only Archive run does not request a signed receipt."
                    ),
                    (
                        "Mparanza LLC acts as an independent controller for its own "
                        "service’s technical logs, for security and abuse prevention. "
                        "The identified legal basis is legitimate interests under "
                        "Article 6(1)(f) GDPR, subject to necessity and proportionality. "
                        "Mparanza LLC contact and company representative: Fabio "
                        "Annovazzi, Anières, Switzerland."
                    ),
                    (
                        "To be implemented: a 14-day retention limit with automatic deletion of "
                        "technical logs. Signed receipts are excluded from this deletion."
                    ),
                ],
            },
            {
                "id": "information-we-retain",
                "title": "Limited Information We Retain",
                "paragraphs": [
                    "Depending on how you use Mparanza LLC, we may retain:",
                ],
                "bullets": [
                    (
                        "account and authentication information, such as your email "
                        "address and profile details used to sign in;"
                    ),
                    (
                        "Customer Content and feature state that you explicitly "
                        "submit to or create with a Mparanza LLC-hosted service;"
                    ),
                    (
                        "limited download, transactional-message, and delivery "
                        "records, including email addresses or protected email "
                        "identifiers and relevant timestamps;"
                    ),
                    (
                        "communications, feedback, support requests, and other "
                        "messages you send to us; and"
                    ),
                    (
                        "technical and security information such as IP address, "
                        "browser information, request path, timestamps, cookie or "
                        "session identifiers, error logs, and security events."
                    ),
                ],
            },
            {
                "id": "how-we-use-information",
                "title": "How We Use Information",
                "paragraphs": [
                    "We use retained information for:",
                ],
                "bullets": [
                    "to perform the workflow or provide the feature you requested;",
                    (
                        "to authenticate users, secure sessions, prevent abuse, "
                        "and protect the Service;"
                    ),
                    ("to deliver requested downloads and transactional messages;"),
                    ("to troubleshoot failures and provide support;"),
                    (
                        "to measure Vera, Clara and Lucia process usage, outcomes and satisfaction and improve its functions; and"
                    ),
                    (
                        "to comply with law, enforce terms, and protect rights, "
                        "safety, and security."
                    ),
                ],
            },
            {
                "id": "uses-we-reject",
                "title": "Uses We Reject",
                "paragraphs": [
                    (
                        "Mparanza LLC does not sell personal information, share it for "
                        "cross-context behavioral advertising, or use Customer "
                        "Content to train a generalized AI model. We do not claim "
                        "ownership of Customer Content."
                    ),
                    (
                        "Mparanza LLC will not use Customer Content for a materially "
                        "different purpose unless that purpose is clearly disclosed "
                        "and separately authorized where required."
                    ),
                ],
            },
            {
                "id": "retention",
                "title": "Retention Today",
                "paragraphs": [
                    (
                        "Retention differs by service. The following describes the "
                        "current behavior:"
                    ),
                ],
                "bullets": [
                    (
                        "Ordinary plugin functions: Mparanza LLC retention is zero for "
                        "content Mparanza LLC does not receive. Content that Codex or "
                        "Cowork reads is handled under the terms and data controls of "
                        "your selected OpenAI or Anthropic account and workspace; "
                        "local storage is not anonymization."
                    ),
                    (
                        "Plugin updates and feedback: startup checks request the public "
                        "plugin-version manifest and may poll the status of a previously "
                        "submitted request. Those checks contain no Customer Content, "
                        "although the technical records described below may be logged. "
                        "Feedback or suggestion content is transmitted only through the "
                        "explicit submission workflow and remains a support record until "
                        "administrative deletion."
                    ),
                    (
                        "Vera, Clara and Lucia usage monitoring: process events, optional ratings and "
                        "comments, and receipt links remain until administrative "
                        "deletion, without automatic expiry. The service stores no "
                        "client documents, prompts or professional outputs in usage events."
                    ),
                    (
                        "Request-scoped hosted tools: the application does not "
                        "intentionally preserve a durable feature copy after the "
                        "response, although temporary system handling and technical "
                        "logs may occur."
                    ),
                    (
                        "Check Entries: the workflow does not call a Mparanza LLC-hosted "
                        "service and creates no working files on Mparanza LLC-controlled "
                        "servers. It reads journal and supporting-document inputs and "
                        "writes its outputs in the local folders available to your "
                        "selected Codex or Cowork environment. If you use an optional "
                        "authorized accounting-system connector, that provider "
                        "materializes an export locally before Check Entries runs, and "
                        "the provider's own terms and data controls apply."
                    ),
                    (
                        "Hosted Voice call capture: live video remains in the "
                        "browser and is not uploaded to Mparanza LLC. Uploaded audio, "
                        "upload chunks, and transcription work files are deleted "
                        "before a completed package can be returned. On terminal "
                        "package retrieval, transcript and package job state are "
                        "scrubbed before the server sends the response; if that "
                        "scrub fails, retrieval is blocked. When an authenticated "
                        "launch includes compact case context, it is held in "
                        "owner-bound opaque-token metadata and used to guide "
                        "transcription. Token access expires after eight hours; "
                        "startup and periodic cleanup remove expired launch metadata "
                        "and abandoned call-capture state after interrupted processing."
                    ),
                    (
                        "Retail data bridge: Scraped retailer evidence used by Retailer "
                        "Signals and Brand Fit, together with mapping worksets, mapping "
                        "submissions, structured product records, taxonomy, and accepted "
                        "mappings, is retained as durable service data. Product-image "
                        "bytes and generated reports are not uploaded by the plugin."
                    ),
                    (
                        "Saved Mparanza LLC-hosted content: slide projects, templates, "
                        "and hosted interviews are retained until manual or "
                        "administrative deletion. Archiving a deck or expiration "
                        "of an interview link is not deletion."
                    ),
                    (
                        "Authentication: signed sessions normally expire after "
                        "12 hours. Sign-in links are single-use and normally expire "
                        "after 15 minutes, although related delivery and technical "
                        "records may remain separately."
                    ),
                    (
                        "Technical records: web access logs currently use 14 daily "
                        "rotations. Other application logs, download records, "
                        "message records, caches, exports, and backups do not yet "
                        "share one automatic deletion schedule and remain until "
                        "rotation, cleanup, or administrative deletion."
                    ),
                    (
                        "Diagnostic recording: where replay or diagnostic recording "
                        "is enabled for a hosted workflow, prompts and outputs may "
                        "remain until administrative deletion. Such a workflow is "
                        "not a zero-retention workflow."
                    ),
                ],
            },
            {
                "id": "external-services",
                "title": "External Services",
                "paragraphs": [
                    (
                        "Ordinary plugin functions run in your selected OpenAI Codex "
                        "or Anthropic Cowork account and workspace. Mparanza LLC does not "
                        "control that account or workspace or make promises about its "
                        "handling of data; the relevant provider's terms and data "
                        "controls apply separately."
                    ),
                    (
                        "When a Mparanza LLC-hosted service uses an external service, the "
                        "content described for that hosted service may be transmitted "
                        "to it. External systems are not Mparanza LLC-controlled systems, "
                        "and their terms apply separately."
                    ),
                    (
                        "For Studio Archive, a separately connected Gmail connector "
                        "accesses the mailbox selected by the user in ChatGPT, Codex, "
                        "or Cowork, while Codex Desktop Computer Use can inspect the "
                        "WhatsApp Desktop interface on the user's own computer. The "
                        "WhatsApp route runs only in Codex Desktop. Gmail, WhatsApp, "
                        "OpenAI, and Anthropic are external systems under their own "
                        "terms and controls. The professional signs in to those "
                        "services directly; Vera must not request passwords, QR codes, "
                        "authentication cookies, tokens, or one-time codes through chat."
                    ),
                ],
            },
            {
                "id": "sharing",
                "title": "When Information May Be Shared",
                "paragraphs": [
                    "Mparanza LLC may share information only:",
                ],
                "bullets": [
                    (
                        "with service providers and contractors as needed to "
                        "perform the purposes described in this policy;"
                    ),
                    (
                        "with your organization or workspace administrator when "
                        "you use an organization-controlled account or project;"
                    ),
                    (
                        "to comply with law, legal process, or an enforceable "
                        "request from a public authority;"
                    ),
                    ("to protect rights, property, security, or safety;"),
                    ("in connection with a corporate transaction; or"),
                    "with your consent or at your direction.",
                ],
            },
            {
                "id": "deletion-and-rights",
                "title": "Deletion Requests and Privacy Rights",
                "paragraphs": [
                    (
                        "You may ask Mparanza LLC to identify, access, correct, or "
                        "delete information associated with you. We may verify "
                        "your identity and ask for the feature, approximate date, "
                        "or identifier needed to locate the information."
                    ),
                    (
                        "A deletion request covers Mparanza LLC-controlled systems. "
                        "It does not remotely delete files in your workspace, "
                        "messages already delivered to recipients, recipient "
                        "copies, or information held in systems that Mparanza LLC "
                        "does not control. Limited information may also be retained "
                        "where required for law, security, fraud prevention, or "
                        "the protection of another person's rights."
                    ),
                    (
                        "Depending on where you live, you may also have rights to "
                        "portability, restriction, objection, withdrawal of consent, "
                        "or appeal. Users in the EEA, UK, or Switzerland may complain "
                        "to their local data-protection authority. Applicable legal "
                        "bases may include performance of a contract, legitimate "
                        "interests, consent, and compliance with legal obligations."
                    ),
                    (
                        "For California residents, Mparanza LLC does not sell personal "
                        "information or share it for cross-context behavioral "
                        "advertising."
                    ),
                ],
            },
            {
                "id": "security-and-transfers",
                "title": "Security and Processing Location",
                "paragraphs": [
                    (
                        "We use administrative, technical, and organizational "
                        "measures designed to protect information. No online "
                        "service, transmission, storage system, or model-based "
                        "workflow can be guaranteed to be fully secure. Keep "
                        "independent copies of important content and secure your "
                        "account and devices."
                    ),
                    (
                        "Mparanza LLC is incorporated in Delaware. Its hosted servers "
                        "are located in Finland, in the European Union, where data "
                        "is processed and stored."
                    ),
                    (
                        "External AI platforms and other connected services have "
                        "their own processing locations, terms, and data controls, "
                        "separate from Mparanza LLC's hosting in Finland."
                    ),
                ],
            },
            {
                "id": "children",
                "title": "Children",
                "paragraphs": [
                    (
                        "The Service is not directed to children under 18, and "
                        "we do not knowingly collect personal information from "
                        "children under 18. If you believe a child has provided "
                        "personal information to us, contact us so we can take "
                        "appropriate action."
                    ),
                ],
            },
            {
                "id": "changes",
                "title": "Changes",
                "paragraphs": [
                    (
                        "We may update this Zero Retention Policy as our workflows "
                        "and controls change. The effective date identifies the "
                        "current version. An updated version is effective when "
                        "posted unless it says otherwise, subject to applicable law."
                    ),
                ],
            },
            {
                "id": "contact",
                "title": "Contact",
                "paragraphs": [
                    (
                        "Zero-retention, deletion, and privacy requests should be "
                        f"sent to {CONTACT_EMAIL}."
                    ),
                ],
            },
        ],
    },
    "terms": {
        "title": "Terms of Service",
        "eyebrow": "Mparanza LLC",
        "effective_date": "October 17, 2026",
        "summary": (
            "These Terms govern access to and use of mparanza.com, Mparanza LLC web "
            "tools, downloadable plugins, and related services. Ordinary plugin "
            "functions run through your existing ChatGPT plan and Codex workspace "
            "or through Claude Cowork on your Claude plan, while Mparanza LLC-hosted "
            "services have the data lifecycles described in the Zero Retention "
            "Policy. The Service is currently provided for free and without "
            "service levels."
        ),
        "sections": [
            {
                "id": "acceptance",
                "title": "Acceptance",
                "paragraphs": [
                    (
                        "These Terms are between you and Mparanza LLC, a Delaware "
                        "limited liability company that operates the Mparanza brand "
                        "and services."
                    ),
                    (
                        "By accessing or using the Service, you agree to these "
                        "Terms. By downloading any plugin, software, file, or other "
                        "part of the Service, you also agree to these Terms. If you "
                        "use the Service on behalf of a company or other organization, "
                        "you represent that you have authority to bind that "
                        "organization, and the words you and your include that "
                        "organization."
                    ),
                    (
                        "If you do not agree to these Terms, you must not access "
                        "or use the Service."
                    ),
                ],
            },
            {
                "id": "free-service",
                "title": "Free Service",
                "paragraphs": [
                    (
                        "The Service is currently offered without charge. "
                        "Mparanza LLC may add, change, restrict, suspend, discontinue, "
                        "or charge for any part of the Service at any time. The "
                        "Service is not a backup, archive, or permanent record "
                        "system. You are responsible for downloading requested "
                        "outputs and keeping independent copies you need."
                    ),
                    (
                        "There are no service levels, uptime commitments, support "
                        "commitments, backup or recovery commitments, availability "
                        "commitments, or professional-service commitments unless "
                        "Mparanza LLC signs a separate written agreement. This concerns "
                        "preservation and availability; it does not alter the data-"
                        "handling commitments in the Zero Retention Policy."
                    ),
                ],
            },
            {
                "id": "accounts",
                "title": "Accounts and Access",
                "paragraphs": [
                    (
                        "You must provide accurate account information and keep "
                        "your sign-in credentials, email account, devices, and "
                        "sessions secure. You are responsible for activity under "
                        "your account, including activity by anyone who accesses "
                        "the Service through your account or device."
                    ),
                    (
                        "Mparanza LLC may refuse, suspend, or terminate access at any "
                        "time, with or without notice, including if Mparanza LLC believes "
                        "use of the Service may violate these Terms, create risk, "
                        "or expose Mparanza LLC or others to liability."
                    ),
                ],
            },
            {
                "id": "user-content",
                "title": "User Content",
                "paragraphs": [
                    (
                        "You retain ownership of files, data, prompts, text, "
                        "records, instructions, comments, and other content you "
                        "provide, which these Terms call User Content. Content "
                        "processed by an ordinary plugin function through your "
                        "existing ChatGPT plan and Codex workspace or through "
                        "Claude Cowork on your Claude plan is not submitted to "
                        "Mparanza LLC merely because the plugin reads or writes it. "
                        "Mparanza LLC receives no license to that content unless you "
                        "direct it to a Mparanza LLC-hosted service."
                    ),
                    (
                        "For User Content submitted to a Mparanza LLC-hosted service, "
                        "you grant Mparanza LLC and its service providers a limited, "
                        "worldwide, non-exclusive, royalty-free license to host, "
                        "copy, transmit, process, format, display to you, and "
                        "generate requested outputs from that content solely as "
                        "necessary to provide the requested feature, operate and "
                        "secure the Service, troubleshoot failures, enforce these "
                        "Terms, protect rights and safety, and comply with law. "
                        "This license lasts only for the applicable processing "
                        "and retention lifecycle."
                    ),
                    (
                        "You represent that you have all rights, notices, consents, "
                        "and legal bases required to submit User Content to the "
                        "Service and to permit its processing by Mparanza LLC and "
                        "relevant service providers. You are responsible for User "
                        "Content and for keeping independent backups."
                    ),
                    (
                        "Mparanza LLC does not acquire a right to sell User Content, "
                        "share it for cross-context behavioral advertising, or "
                        "use it to train a generalized AI model."
                    ),
                ],
            },
            {
                "id": "retention-and-deletion",
                "title": "Retention and Deletion",
                "paragraphs": [
                    (
                        "The data lifecycle for each feature is described in the "
                        "Zero Retention Policy at https://mparanza.com/zero-retention. "
                        "The phrase zero retention has the feature-specific meaning "
                        "stated there. It does not mean that every feature never "
                        "receives, temporarily stores, or processes information."
                    ),
                    (
                        "Some features process content only for a request. Others "
                        "use temporary working storage, periodic or event-triggered "
                        "cleanup, or intentional storage that continues until "
                        "manual or administrative deletion. Link expiry, revocation, "
                        "or archive status may restrict access without deleting the "
                        "underlying content."
                    ),
                    (
                        "Deletion from Mparanza LLC-controlled active storage may not "
                        "immediately remove information from active memory, technical "
                        "logs, delivered messages, infrastructure backups, records "
                        "required for law or security, or systems operated by others. "
                        "Files created by ordinary plugin functions remain under "
                        "your control "
                        "and must be deleted from your environment by you."
                    ),
                    (
                        "Retrieve any content or output you wish to keep before its "
                        "applicable deletion event. Mparanza LLC does not guarantee that "
                        "deleted content can be recovered."
                    ),
                ],
            },
            {
                "id": "vera-functions-and-limits",
                "title": "Vera Functions and Limits of Use",
                "paragraphs": [
                    (
                        "Vera supplies local scripts and workflow instructions for "
                        "professional work. The workflow catalog and individual function "
                        "pages describe intended tasks, inputs, outputs and limits. Each "
                        "function page states what reaches the model, or explicitly "
                        "labels that description as being prepared. Local processing and "
                        "reduced model input are defined per process; local execution "
                        "does not mean that the model receives no data."
                    ),
                    (
                        "Vera works with Codex, Claude Cowork and Google Antigravity. Its "
                        "open-source instructions and scripts can also be used with "
                        "local-model environments, subject to the tools and model "
                        "capabilities available there. Account plans, platform contracts "
                        "and platform data controls are outside the plugin’s checks."
                    ),
                    (
                        "Outputs are working materials for professional review and "
                        "approval, not automatically validated professional opinions or "
                        "certification of the studio’s compliance. Optional anonymization "
                        "is chosen by the user. Mparanza LLC currently recommends none of "
                        "the five listed engines and has not validated their authors’ "
                        "effectiveness claims for professional use."
                    ),
                    (
                        "The public comparison separates implemented functions, planned "
                        "work and external conditions. The function-by-function AI Act "
                        "analysis under G1.12 remains pending; this description does not "
                        "establish approval for a high-risk use. Vera is free software "
                        "under AGPL-3.0-only. Use of the software carries no support or "
                        "service-level commitment unless separately agreed in writing."
                    ),
                ],
                "links": [
                    {
                        "label": "Vera functions",
                        "href": "/static/shared/vera/index.html?lang=it",
                    },
                    {
                        "label": "Conditions and comparison",
                        "href": "/static/shared/vera-compliance/index.html#condizioni-uso",
                    },
                    {
                        "label": "Optional integrations",
                        "href": "/static/shared/vera-integrazioni/index.html",
                    },
                    {
                        "label": "Data handling",
                        "href": "/data-handling?lang=it#run-evidence",
                    },
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Workflow usage and optional feedback",
                "paragraphs": [
                    (
                        "Vera, Clara and Lucia save workflow events locally. Sending usage statistics "
                        "to Mparanza LLC requires an explicit opt-in for this product on this installation. "
                        "No answer or a refusal keeps delivery off. You can ask Vera to change the "
                        "choice. Enabling it can send previously queued events. Events include the "
                        "workflow, outcome, timestamps, app and version, and technical identifiers "
                        "linking activity to an installation and device. This choice concerns usage "
                        "statistics; fault recovery and signed receipts have separate delivery paths."
                    ),
                    (
                        "After a result is delivered, you can rate it from 1 to 5 stars and "
                        "add an optional comment to help improve the product. Without a response, "
                        "the result remains unrated. Monitoring does not provide a guaranteed support response "
                        "or change the professional review required for the result."
                    ),
                    (
                        "The service operates in Finland. Its events, optional feedback and "
                        "links to existing technical receipts remain until administrative "
                        "deletion, without automatic expiry, as described in the Zero "
                        "Retention Policy."
                    ),
                ],
                "links": [
                    {
                        "label": "Data and retention for this service",
                        "href": "/zero-retention#workflow-usage",
                    },
                    {
                        "label": "Vera usage monitoring",
                        "href": "/static/shared/vera-compliance/index.html#monitoraggio-utilizzo",
                    },
                ],
            },
            {
                "id": "professional-review",
                "title": "No Professional Advice",
                "paragraphs": [
                    (
                        "The Service may help draft, extract, classify, reconcile, "
                        "validate, summarize, analyze, or generate content. The "
                        "Service does not provide legal, tax, accounting, audit, "
                        "financial, investment, medical, compliance, or other "
                        "professional advice."
                    ),
                    (
                        "Outputs may be incomplete, inaccurate, outdated, biased, "
                        "or unsuitable for your situation. You are solely "
                        "responsible for reviewing outputs, verifying sources, "
                        "validating calculations, preserving records, and making "
                        "all professional, business, legal, and operational "
                        "decisions."
                    ),
                ],
            },
            {
                "id": "prohibited-use",
                "title": "Prohibited Use",
                "paragraphs": [
                    "You must not use the Service to:",
                ],
                "bullets": [
                    (
                        "violate law, infringe rights, misappropriate data, or "
                        "submit content you do not have the right to process;"
                    ),
                    (
                        "process highly sensitive, regulated, illegal, harmful, "
                        "or confidential information unless you have confirmed "
                        "that the Service is appropriate for that use and you "
                        "have all required authorizations;"
                    ),
                    (
                        "build malware, spam, phishing, fraud, surveillance, "
                        "credential theft, or deceptive systems;"
                    ),
                    (
                        "interfere with, overload, probe, scan, scrape, reverse "
                        "engineer, bypass access controls, or compromise the "
                        "Service or any related system;"
                    ),
                    (
                        "resell, sublicense, rent, benchmark, or commercially "
                        "exploit the Service without Mparanza LLC's written permission;"
                    ),
                    (
                        "use outputs as the sole basis for decisions that could "
                        "affect legal rights, financial outcomes, employment, "
                        "credit, housing, healthcare, safety, or other high-impact "
                        "interests."
                    ),
                ],
            },
            {
                "id": "third-party-services",
                "title": "Third-Party Services",
                "paragraphs": [
                    (
                        "Ordinary plugin functions run through your existing ChatGPT "
                        "plan and Codex workspace or through Claude Cowork on your "
                        "Claude plan, together with any connectors or browser services "
                        "you choose. Mparanza LLC does not transmit that content merely "
                        "because the plugin uses them."
                    ),
                    (
                        "When a Mparanza LLC-hosted service uses an external provider for "
                        "hosting, authentication, communications, model processing, or "
                        "infrastructure, you direct and authorize Mparanza LLC to transmit "
                        "the content described for that hosted service."
                    ),
                    (
                        "External systems are outside Mparanza LLC's direct control. "
                        "Their availability, processing, retention, and deletion "
                        "may differ from Mparanza LLC-controlled systems, and deleting "
                        "content from Mparanza LLC may not delete a copy held elsewhere. "
                        "Mparanza LLC is not responsible for external services, content, "
                        "failures, delays, suspensions, or changes."
                    ),
                ],
            },
            {
                "id": "external-databases",
                "title": "External Databases and Research Subscriptions",
                "paragraphs": [
                    (
                        "You decide whether to connect an external database, research "
                        "subscription, or other third-party content source, including "
                        "Eutekne or One FISCALE. You are responsible for checking that "
                        "your intended use complies with applicable law, your subscription "
                        "or licence, and the provider's terms, and for obtaining any "
                        "rights or permissions required for that use."
                    ),
                    (
                        "This responsibility includes checking any restrictions on "
                        "automated browser or connector access, searching, reading, "
                        "extracting, copying or storing content, sending selected content "
                        "to AI models or host providers, and using or sharing resulting "
                        "outputs. Having a subscription, valid credentials, or a "
                        "successful technical connection does not establish that these "
                        "uses are permitted. Your instruction to the plugin does not "
                        "grant permission on behalf of the content provider."
                    ),
                    (
                        "Mparanza LLC does not assess or verify whether your individual "
                        "subscription, licence, provider agreement, or applicable rights "
                        "permit a particular connection or use, and makes no representation "
                        "or warranty that they do. Listing a source or making a connection "
                        "available does not imply the provider's affiliation, endorsement, "
                        "or authorization."
                    ),
                    (
                        "Use a connection only within the rights and permissions "
                        "available to you. If you are unsure whether your intended use "
                        "is allowed, clarify this with the provider and obtain any "
                        "required permission before enabling that use. Do not bypass "
                        "access controls or provider restrictions. This section does "
                        "not exclude or limit any responsibility of Mparanza LLC that "
                        "cannot lawfully be excluded or limited."
                    ),
                ],
            },
            {
                "id": "mparanza-ip",
                "title": "Mparanza LLC Materials",
                "paragraphs": [
                    (
                        "Mparanza LLC and its licensors own the Service, software, "
                        "workflows, templates, interfaces, documentation, designs, "
                        "logos, trademarks, and other materials made available "
                        "through the Service, except for User Content and third-party "
                        "materials. Subject to these Terms, Mparanza LLC grants you a "
                        "limited, revocable, non-exclusive, non-transferable license "
                        "to access and use the Service for your internal lawful "
                        "purposes."
                    ),
                    (
                        "If you provide feedback or suggestions, Mparanza LLC may use "
                        "them without restriction or compensation to you."
                    ),
                ],
            },
            {
                "id": "zero-retention-policy",
                "title": "Zero Retention and Privacy",
                "paragraphs": [
                    (
                        "The Zero Retention Policy at "
                        "https://mparanza.com/zero-retention describes how Mparanza LLC "
                        "handles Customer Content and personal information, the "
                        "difference between ordinary plugin functions and "
                        "Mparanza LLC-hosted services, current retention behavior, and "
                        "available privacy rights."
                    ),
                    (
                        "If these Terms and the Zero Retention Policy describe a "
                        "data lifecycle at different levels of specificity, the "
                        "more specific feature-level description controls, subject "
                        "to applicable law."
                    ),
                ],
            },
            {
                "id": "disclaimers",
                "title": "Disclaimers",
                "paragraphs": [
                    (
                        "Mparanza LLC develops continuously and frequently releases "
                        "new and changed functionality. Mparanza LLC tests code and "
                        "technical operation, but testing on real professional "
                        "cases before release is limited or absent and is not "
                        "representative of the range of facts, data, jurisdictions, "
                        "requirements, or uses that may arise. Mparanza LLC relies on "
                        "users to test functionality in their own concrete work "
                        "cases and to independently review and validate every "
                        "output before using or relying on it. Functionality and "
                        "output behavior may change between releases, and past "
                        "results do not guarantee future performance."
                    ),
                    (
                        "To the maximum extent permitted by law, the Service and "
                        "all outputs, materials, downloads, plugins, documentation, "
                        "and third-party integrations are provided as is and as "
                        "available, with all faults and without warranties of any "
                        "kind, whether express, implied, statutory, or otherwise."
                    ),
                    (
                        "Mparanza LLC disclaims all warranties, including warranties "
                        "of title, non-infringement, merchantability, fitness for "
                        "a particular purpose, accuracy, availability, reliability, "
                        "security, uninterrupted operation, error-free operation, "
                        "data preservation, and that outputs will meet your needs "
                        "or comply with law."
                    ),
                ],
            },
            {
                "id": "liability",
                "title": "Limitation of Liability",
                "paragraphs": [
                    (
                        "To the maximum extent permitted by law, Mparanza LLC and its "
                        "owners, affiliates, officers, employees, contractors, "
                        "agents, suppliers, licensors, and service providers will "
                        "not be liable for indirect, incidental, special, "
                        "consequential, exemplary, enhanced, or punitive damages; "
                        "lost profits, revenue, goodwill, business, opportunities, "
                        "or anticipated savings; loss, corruption, exposure, or "
                        "unavailability of data; business interruption; substitute "
                        "services; professional errors; or decisions made from "
                        "outputs, even if advised of the possibility of those "
                        "damages."
                    ),
                    (
                        "To the maximum extent permitted by law, Mparanza LLC's total "
                        "aggregate liability for all claims relating to the Service "
                        "is limited to zero U.S. dollars because the Service is "
                        "currently free. If a court requires a monetary liability "
                        "cap, the cap will be the amount you paid Mparanza LLC for the "
                        "Service in the 12 months before the claim, which is "
                        "currently zero U.S. dollars."
                    ),
                    (
                        "Nothing in these Terms excludes or limits liability for "
                        "intentional misconduct, gross negligence, or any other "
                        "liability that cannot lawfully be excluded or limited."
                    ),
                    (
                        "Some jurisdictions do not allow certain disclaimers or "
                        "limitations. In those jurisdictions, the limits in these "
                        "Terms apply to the greatest extent permitted by law."
                    ),
                ],
            },
            {
                "id": "indemnity",
                "title": "Indemnity",
                "paragraphs": [
                    (
                        "To the maximum extent permitted by law, you will defend, "
                        "indemnify, and hold harmless Mparanza LLC and its owners, "
                        "affiliates, officers, employees, contractors, agents, "
                        "suppliers, licensors, and service providers from and "
                        "against claims, losses, liabilities, damages, judgments, "
                        "penalties, fines, costs, and expenses, including "
                        "reasonable attorneys' fees, arising out of or related to "
                        "your User Content, your use or misuse of the Service, "
                        "your violation of these Terms, your violation of law, or "
                        "your violation of another person's rights."
                    ),
                ],
            },
            {
                "id": "termination",
                "title": "Termination",
                "paragraphs": [
                    (
                        "You may stop using the Service at any time. Mparanza LLC may "
                        "suspend or terminate access, delete hosted accounts or "
                        "content, or discontinue the Service at any time, with or "
                        "without notice, to the maximum extent permitted by law. "
                        "You are responsible for exporting content you wish to keep."
                    ),
                    (
                        "Termination does not itself guarantee immediate deletion. "
                        "Hosted content is handled according to the Retention and "
                        "Deletion section and the Zero Retention Policy. Content "
                        "created or stored by ordinary plugin functions remains in "
                        "your chosen workspace, and Mparanza LLC cannot delete it "
                        "remotely."
                    ),
                    (
                        "The User Content license ends when Mparanza LLC no longer holds "
                        "or processes the relevant content, except that it continues "
                        "solely for permitted residual copies and only for the "
                        "purposes and duration described above. Provisions concerning "
                        "ownership, disclaimers, liability limits, indemnity, "
                        "disputes, and general terms survive termination."
                    ),
                ],
            },
            {
                "id": "disputes",
                "title": "Disputes",
                "paragraphs": [
                    (
                        "These Terms are governed by the substantive laws of "
                        "Switzerland, excluding its conflict-of-laws rules. To the "
                        "maximum extent permitted by applicable law, the courts "
                        "located in the Canton of Geneva, Switzerland have exclusive "
                        "jurisdiction over disputes arising out of or relating to "
                        "these Terms or the Service. This section does not limit "
                        "any mandatory right or forum that cannot lawfully be "
                        "excluded."
                    ),
                ],
            },
            {
                "id": "changes",
                "title": "Changes",
                "paragraphs": [
                    (
                        "Mparanza LLC may update these Terms at any time. Updated "
                        "Terms are effective when posted unless they say otherwise. "
                        "Your continued use of the Service after an update means "
                        "you accept the updated Terms."
                    ),
                ],
            },
            {
                "id": "general",
                "title": "General",
                "paragraphs": [
                    (
                        "If any provision of these Terms is found unenforceable, "
                        "the remaining provisions will remain in effect, and the "
                        "unenforceable provision will be modified to the minimum "
                        "extent necessary to make it enforceable. Mparanza LLC's "
                        "failure to enforce a provision is not a waiver. You may "
                        "not assign these Terms without Mparanza LLC's consent. "
                        "Mparanza LLC may assign these Terms without restriction."
                    ),
                ],
            },
            {
                "id": "contact",
                "title": "Contact",
                "paragraphs": [
                    f"Legal notices and questions should be sent to {CONTACT_EMAIL}.",
                ],
            },
        ],
    },
    "support": {
        "title": "Customer Support",
        "effective_date": LEGAL_EFFECTIVE_DATE,
        "contact_email": SUPPORT_EMAIL,
        "summary": "Get help with installing, configuring, and using Vera or Clara.",
        "sections": [
            {
                "id": "request-help",
                "title": "Request Help",
                "paragraphs": [
                    (
                        "Include the plugin name and version, your operating system, "
                        "the steps that led to the problem, and the exact error "
                        "message when available."
                    ),
                    (
                        "Support covers installation, configuration, plugin tools, "
                        "generated workpapers, and unexpected plugin behavior."
                    ),
                ],
            },
            {
                "id": "problems-and-ideas",
                "title": "Problems and New Ideas",
                "paragraphs": [
                    (
                        "For a problem you choose to report, Vera or Clara can "
                        "prepare a concise report with client material and identifying "
                        "details removed. You see the exact text before anything is "
                        "sent, and it goes to Mparanza only with your approval. This "
                        "cleaning is part of the review workflow; it is not automatic "
                        "anonymization."
                    ),
                    (
                        "To suggest a new feature or improvement, write it in chat or "
                        "choose an optional voice interview of up to one minute. The "
                        "interview is hosted by Mparanza and uses OpenAI voice and "
                        "transcription services."
                    ),
                ],
            },
            {
                "id": "workflow-usage",
                "title": "Vera, Clara and Lucia monitoring and feedback",
                "paragraphs": [
                    (
                        "Vera, Clara and Lucia automatically report technical faults and track their "
                        "recovery. Workflow events are recorded locally. Usage statistics are sent "
                        "after explicit product-specific opt-in and can link activity to an "
                        "installation and device. These technical events exclude client documents, "
                        "prompts and professional outputs."
                    ),
                    (
                        "After a result is delivered, you can rate it from 1 to 5 stars and "
                        "add an optional comment to help improve the product. Periodic AI monitoring "
                        "reviews outcomes and feedback to identify problems and improvements. "
                        "This does not create a support obligation or a guaranteed response "
                        "time."
                    ),
                ],
                "links": [
                    {
                        "label": "Technical fault diagnosis and recovery",
                        "href": "/static/shared/vera-compliance/index.html#diagnosi-errori",
                    },
                    {
                        "label": "Usage, satisfaction and retained data",
                        "href": "/zero-retention#workflow-usage",
                    },
                ],
            },
            {
                "id": "local-first",
                "title": "Ordinary Functions Support Boundary",
                "paragraphs": [
                    (
                        "Ordinary plugin functions run in your "
                        "selected AI host and workspace. Mparanza "
                        "has no automatic access to your files or "
                        "outputs and cannot inspect their contents "
                        "unless you choose to share details or "
                        "invoke a Mparanza-hosted service."
                    ),
                ],
            },
            {
                "id": "protect-data",
                "title": "Protect Client Data",
                "paragraphs": [
                    (
                        "Do not email client documents, passwords, API keys, tax "
                        "identifiers, bank details, or other confidential information. "
                        "Start with a description of the issue and, if useful, a "
                        "redacted error message or minimal reproducible example."
                    ),
                ],
            },
            {
                "id": "professional-use",
                "title": "Professional Use",
                "paragraphs": [
                    (
                        "Vera and Clara support professional work; they do not replace "
                        "the professional's review, judgment, or responsibility for "
                        "client advice and filed work."
                    ),
                ],
            },
        ],
    },
}


def get_legal_page(slug: str) -> dict[str, Any]:
    """Return structured copy for a legal page."""

    return LEGAL_PAGES[slug]
