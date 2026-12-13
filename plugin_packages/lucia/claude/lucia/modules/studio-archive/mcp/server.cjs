#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const { randomUUID } = require("node:crypto");
const archiveSessionId = process.env.VERA_STUDIO_ARCHIVE_SESSION_ID || process.env.CODEX_THREAD_ID || randomUUID();
const path = require("node:path");
const os = require("node:os");
const readline = require("node:readline");
const { execFile } = require("node:child_process");

const PLUGIN_ROOT = path.resolve(__dirname, "..");
const MANIFEST = JSON.parse(
  fs.readFileSync(path.join(PLUGIN_ROOT, ".codex-plugin", "plugin.json"), "utf8"),
);
const SERVER_NAME = "vera-studio-archive";
const SERVER_VERSION = MANIFEST.version || "0.1.0";
const incaricoApi = require("./incarico-api.cjs");
const CLI_PATH = path.join(PLUGIN_ROOT, "scripts", "studio_archive.py");
const MAX_OUTPUT_BYTES = 8_000_000;
const CONTEXT_TOOLS = new Set([
  "get_studio_client_folder",
  "list_studio_client_engagements",
  "import_studio_client_document",
  "verify_studio_client_inputs",
  "prepare_studio_client_workflow",
  "start_studio_client_workflow",
  "read_studio_run_artifact",
  "write_studio_run_artifact",
  "finalize_studio_client_workflow",
  "complete_studio_client_workflow",
  "fail_studio_client_workflow",
  "cancel_studio_client_workflow",
  "verify_studio_run_report",
  "checkpoint_studio_client_workflow",
]);
const TOOL_NAMES = {
  status: "studio_archive_status",
  clients: "list_studio_archive_clients",
  resolveClient: "resolve_studio_archive_client",
  clientFolder: "get_studio_client_folder",
  createClient: "create_studio_archive_client",
  renameProject: "rename_studio_archive_project",
  createEngagement: "create_studio_client_engagement",
  checkImportSources: "check_studio_import_sources",
  importDocument: "import_studio_client_document",
  copySourceFolder: "copy_studio_client_source_folder",
  snapshotFolder: "snapshot_studio_client_folder",
  googleDriveStatus: "studio_archive_google_drive_status",
  bindGoogleDrive: "bind_studio_client_google_drive",
  snapshotGoogleDrive: "snapshot_studio_client_google_drive",
  archiveInventory: "get_studio_archive_organization_inventory",
  openArchiveItem: "open_studio_archive_organization_item",
  engagements: "list_studio_client_engagements",
  verifyInputs: "verify_studio_client_inputs",
  prepareWorkflow: "prepare_studio_client_workflow",
  startCheckEntriesFromSample: "start_check_entries_from_sample",
  startWorkflow: "start_studio_client_workflow",
  checkpointWorkflow: "checkpoint_studio_client_workflow",
  restoreWorkflow: "restore_studio_client_workflow",
  readRunArtifact: "read_studio_run_artifact",
  writeRunArtifact: "write_studio_run_artifact",
  verifyRunReport: "verify_studio_run_report",
  failWorkflow: "fail_studio_client_workflow",
  cancelWorkflow: "cancel_studio_client_workflow",
  finalizeWorkflow: "finalize_studio_client_workflow",
  completeWorkflow: "complete_studio_client_workflow",
  closeEngagement: "close_studio_client_engagement",
  recoverLedger: "recover_studio_client_ledger",
  retentionReport: "report_studio_client_retention",
  setup: "setup_studio_archive",
  diagnoseAccess: "diagnose_studio_archive_access",
  configure: "configure_studio_archive",
  refresh: "refresh_studio_archive",
  search: "search_studio_archive",
  open: "open_studio_archive_source",
  configureClient: "configure_studio_archive_client",
  planGmail: "plan_studio_archive_gmail_search",
  matchEmail: "match_studio_archive_email",
};
const VERA_CLIENT_WORKFLOW_IDS = Object.freeze([
  "agenzia-acquisition",
  "fatture-xml-check",
  "report-enti-locali",
  "posizioni-negoziali",
  "contenzioso-tributario",
  "lipe",
  "rating-legalita",
  "scissione-guidata",
  "esg-reporting-assurance",
  "treasury-forecast",
  "aml-review",
  "adeguati-assetti",
  "open-item-reconciliation",
  "archive-organization",
  "client-file-preparation",
  "new-client",
  "journal-sampling",
  "check-entries",
  "journal-bank-reconciliation",
  "passive-invoice-audit",
  "invoice-xml",
  "sales-plan",
  "business-planning",
  "business-valuation",
  "variance-analysis",
  "management-control-pack",
  "centrale-rischi-review",
  "financial-analysis",
  "report-builder",
  "concordato-plan-review",
  "composizione-negoziata",
  "prompt-optimizer",
  "deep-research-validator",
  "previdenza-inps",
  "registro-imprese-sari",
  "bandi-agevolazioni",
  "patent-box-review",
  "bilancio-xbrl-it",
]);
const CLIENT_WORKFLOW_IDS = Object.freeze([
  ...VERA_CLIENT_WORKFLOW_IDS,
  ...(process.env.LUCIA_ASSURANCE_HOST === "1" ? ["apertura-pratica"] : []),
]);

function objectSchema(properties, required = []) {
  return {
    type: "object",
    properties,
    required,
    additionalProperties: false,
  };
}

function runIdentityProperties() {
  return {
    client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
    engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
    run_id: { type: "string", pattern: "^run_[0-9a-f]{24}$" },
  };
}

function runIdentitySchema() {
  return objectSchema(runIdentityProperties(), [
    "client_id",
    "engagement_id",
    "run_id",
  ]);
}

function annotations(readOnly, idempotent = true, openWorld = false) {
  return {
    readOnlyHint: readOnly,
    destructiveHint: false,
    idempotentHint: idempotent,
    openWorldHint: openWorld,
  };
}

function toolDefinitions() {
  return [
    {
      name: TOOL_NAMES.renameProject,
      title: "Rename a Studio Archive project",
      description: "Rename the selected project folder, preserving its client ID, engagements, sources, results and private identity aliases. Supply a portable name of at most 32 characters. Existing destinations are never replaced. Reuse the same client ID and name after a lost response.",
      inputSchema: objectSchema({client_id: {type:"string",pattern:"^client_[0-9a-f]{24}$"}, name: {type:"string",minLength:1,maxLength:32}}, ["client_id", "name"]),
      annotations: annotations(false),
    },
    ...incaricoApi.definitions(),
    {
      name: TOOL_NAMES.checkpointWorkflow,
      title: "Retain this Archive run's completed stages",
      description: "Save exact admitted inputs, provenance and current outputs to the owner-private recovery store independently of the archive destination. Reuse the existing client, engagement and run IDs; inspect recovery.status before claiming a checkpoint was saved.",
      inputSchema: runIdentitySchema(),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.restoreWorkflow,
      title: "Restore this Archive run to an available destination",
      description: "Restore the retained exact run, including completed stages and its original IDs, to an explicitly authorized new local client folder. Preserve existing destination contents. Return the relocated context for continuation; do not create another run or repeat completed work.",
      inputSchema: objectSchema({ ...runIdentityProperties(), destination: { type: "string", minLength: 1 } }, ["client_id", "engagement_id", "run_id", "destination"]),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.status,
      title: "Check Vera Studio Archive status",
      description:
        "Read the local Studio Archive configuration, exact available scopes, refresh state, index counts, and named evidence gaps. Call this before searching. A fresh session can revalidate the approved private-profile root and save isolated session configuration; no client is created.",
      inputSchema: objectSchema({}),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.clients,
      title: "List Studio Archive clients",
      description:
        "List registered client and orphaned-profile records using stable IDs, display labels, status, and private-identity counts. Stored email addresses, legal names, and tax identifiers remain local. Healthy clients remain usable when directory_complete or identity_registry_complete is false; report the returned issues. An incomplete directory does not prove a client is absent and must not trigger duplicate registration.",
      inputSchema: objectSchema({}),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.resolveClient,
      title: "Resolve one exact Studio Archive client identity",
      description:
        "Compare one user-supplied email address, legal name, or tax identifier against the private local registry and return only matching safe client directory rows. The supplied value and stored identity values are not echoed. resolution_complete=false means some aliases are unavailable; resolution_status=incomplete is not proof of absence. Reuse a known stable client ID and validate its folder instead of creating a duplicate.",
      inputSchema: objectSchema(
        {
          identity_kind: {
            type: "string",
            enum: ["email_address", "legal_name", "tax_identifier"],
          },
          identity_value: { type: "string", minLength: 1, maxLength: 254 },
        },
        ["identity_kind", "identity_value"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.clientFolder,
      title: "Get one Studio Archive client folder",
      description:
        "Return a digest-bound folder record for one stable registered client. Other Vera workflows use this record to reject cross-client inputs and namespace engagement runs.",
      inputSchema: objectSchema(
        {
          client_id: {
            type: "string",
            pattern: "^client_[0-9a-f]{24}$",
            description: "Stable client_id returned by Studio Archive.",
          },
        },
        ["client_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.checkImportSources,
      title: "Check file access before starting client work",
      description:
        "Check every selected file on the actual Archive import host before processing or creating records. No Archive configuration or records are needed. Without expected_sha256 only readability is checked; with original attachment hashes the tool reads bytes locally and verifies exact transfer identity without returning contents. If ready is false, explain the cause immediately. A chat path is not a file transfer. Use a supported host transfer into an ordinary connected working folder, verify the original hashes, then import with those same hashes. Never manually write managed engagement inputs. This path importer does not transfer attachments itself.",
      inputSchema: objectSchema(
        {
          source_paths: {
            type: "array",
            minItems: 1,
            maxItems: 100,
            items: { type: "string", minLength: 1, maxLength: 4096 },
            description: "Paths of all selected files; check in batches for more than 100 files before creating records.",
          },
          expected_sha256: {
            type: "array", minItems: 1, maxItems: 100,
            items: { type: "string", pattern: "^[0-9a-f]{64}$" },
            description: "Optional original file hashes, one per selected path in the same order. Required when verifying an attachment transferred between environments; compute from originals using a file tool, never invent them.",
          },
        },
        ["source_paths"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.createClient,
      title: "Create a Studio Archive destination",
      description:
        "Create the user's selected archive destination and generate its internal stable ID. Use general_workspace for a general label such as Vari without registering that label as a legal identity. Reuse an established destination. Check supplied inputs before starting dependent work. Folder creation does not start professional client onboarding.",
      inputSchema: objectSchema(
        {
          legal_name: {
            type: "string",
            minLength: 1,
            maxLength: 160,
            description: "Confirmed destination label; for a general workspace this can be Vari, without claiming a legal name.",
          },
          general_workspace: {
            type: "boolean",
            description: "The user selected a general archive destination rather than a named client. No legal, email or tax identity is required.",
          },
          email_addresses: {
            type: "array",
            maxItems: 20,
            items: { type: "string", minLength: 3, maxLength: 254 },
            description: "Optional confirmed full email or PEC addresses.",
          },
          tax_identifiers: {
            type: "array",
            maxItems: 20,
            items: { type: "string", minLength: 5, maxLength: 32 },
            description: "Optional confirmed codice fiscale or partita IVA values.",
          },
        },
        ["legal_name"],
      ),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.importDocument,
      title: "Import a document into one client engagement",
      description:
        "Copy one authorized source, journal, or support file from this computer into the selected engagement with an immutable byte receipt. Check file access with check_studio_import_sources before creating any client or engagement for file-based work. If import fails, disclose and reuse the returned client_id and engagement_id; never create duplicates to retry. For a user-authorized document-only continuation, save the clearly identified Vera-derived follow-up with role support; a chat-workspace copy alone is not saved engagement progress. Reuse established client/copy authority, then re-list the engagement and read back the controlled copy before reporting a successful save.",
      inputSchema: objectSchema(
        {
          client_id: {
            type: "string",
            pattern: "^client_[0-9a-f]{24}$",
          },
          source_path: {
            type: "string",
            minLength: 1,
            maxLength: 4096,
            description: "Absolute path to the selected source/journal/support file, including a derived follow-up prepared under the user's authority to continue this engagement.",
          },
          expected_sha256: {
            type: "string", pattern: "^[0-9a-f]{64}$",
            description: "Original attachment SHA-256 when importing a transferred file. Rechecked during copying so an altered transfer cannot be registered.",
          },
          role: {
            type: "string",
            enum: ["journal", "source", "support"],
          },
          engagement_id: {
            type: "string",
            pattern: "^eng_[0-9a-f]{24}$",
            description: "Exact engagement selected or created before this separate import action.",
          },
        },
        ["client_id", "source_path", "role", "engagement_id"],
      ),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.copySourceFolder,
      title: "Copy an authorized delivery folder into client working files",
      description:
        "After explicit user authorization for this exact client, engagement and external source folder, copy its ordinary files and subfolders into a new readable delivery folder outside Vera/. Use this for a supplied tree that Archive Organization must inspect. Preserve originals, relative paths and duplicate copies. Never overwrite, merge with an existing delivery, assign document meaning or apply an organization plan. Exact retries verify the retained receipt and bytes; interrupted copies block snapshots until recovered by the same request. The default destination name is the selected folder name; ask for a new delivery name only when it conflicts.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
          source_path: { type: "string", minLength: 1, maxLength: 4096 },
          destination_name: { type: "string", minLength: 1, maxLength: 255 },
          copy_authorized: { type: "boolean", const: true },
        },
        ["client_id", "engagement_id", "source_path", "copy_authorized"],
      ),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.snapshotFolder,
      title: "Snapshot one Studio Archive client folder",
      description:
        "After selecting one registered client and open engagement, hash a bounded client-folder view locally and return its complete projected Archive Organization inventory. Raw hashes and absolute paths stay local; client documents are not copied or moved.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
        },
        ["client_id", "engagement_id"],
      ),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.googleDriveStatus,
      title: "Check Studio Archive Google Drive status",
      description:
        "Read whether a private Google Drive OAuth token and exact client-folder bindings are present. This does not call Google Drive.",
      inputSchema: objectSchema({}),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.bindGoogleDrive,
      title: "Bind one client to one Google Drive folder",
      description:
        "After explicit client and Google Drive folder selection, validate the remote folder ID and persist a one-to-one private binding. This calls Google Drive but does not move documents.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          folder_id: {
            type: "string",
            pattern: "^[A-Za-z0-9_-]{3,256}$",
            description: "Exact Google Drive client-folder ID selected by the user.",
          },
        },
        ["client_id", "folder_id"],
      ),
      annotations: annotations(false, false, true),
    },
    {
      name: TOOL_NAMES.snapshotGoogleDrive,
      title: "Snapshot one bound Google Drive client folder",
      description:
        "Recursively read one exact bound My Drive or Shared Drive folder and return its complete projected Archive Organization inventory. Stable IDs, versions, parents, capabilities, and checksums stay in the local receipt.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
        },
        ["client_id", "engagement_id"],
      ),
      annotations: annotations(false, false, true),
    },
    {
      name: TOOL_NAMES.archiveInventory,
      title: "Resume one Archive Organization inventory",
      description:
        "Return the complete model-facing inventory for one immutable client snapshot. Opaque item references preserve local mapping while raw hashes, storage IDs, capabilities, and absolute paths stay local.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
          snapshot_input_id: { type: "string", pattern: "^input_[0-9a-f]{24}$" },
        },
        ["client_id", "engagement_id", "snapshot_input_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.openArchiveItem,
      title: "Open one snapshotted Archive Organization item",
      description:
        "Resolve one opaque inventory item locally, revalidate its immutable snapshot identity, and return bounded citable content. Raw local paths, Drive IDs, hashes, versions, and capabilities are not returned.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
          snapshot_input_id: { type: "string", pattern: "^input_[0-9a-f]{24}$" },
          item_ref: { type: "string", pattern: "^archive_item_[0-9a-f]{24}$" },
        },
        ["client_id", "engagement_id", "snapshot_input_id", "item_ref"],
      ),
      annotations: annotations(true, true, true),
    },
    {
      name: TOOL_NAMES.createEngagement,
      title: "Create a Studio Archive client engagement",
      description:
        "Create one durable engagement and managed input folder for an exact registered client without assuming a document type. Generate one idempotency_key for this intended engagement and retain it before calling; reuse it after any timeout, lost response or interrupted save to recover the same engagement. The professional never supplies this key. Check access to selected supplied inputs before creation; documentless work needs no file check.",
      inputSchema: objectSchema(
        {
          client_id: {
            type: "string",
            pattern: "^client_[0-9a-f]{24}$",
          },
          engagement_label: {
            type: "string",
            minLength: 1,
            maxLength: 160,
          },
          idempotency_key: {
            type: "string", minLength: 1, maxLength: 200,
            description: "Software-managed request key. Generate once per intentionally new engagement and reuse unchanged on every retry.",
          },
        },
        ["client_id", "engagement_label"],
      ),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.engagements,
      title: "List one client's Studio engagements",
      description:
        "List durable engagements, imported receipts (including saved derived support notes), persisted runs and available output paths. Resume from these records without chat history. An engagement can have follow-up notes without a workflow run. Verify a new document-only continuation's import receipt here before reporting that it is saved.",
      inputSchema: objectSchema(
        {
          client_id: {
            type: "string",
            pattern: "^client_[0-9a-f]{24}$",
          },
        },
        ["client_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.verifyInputs,
      title: "Verify selected Studio Archive inputs",
      description:
        "For a saved run supply context_path and omit both IDs. Otherwise supply both client_id and engagement_id. Verify receipt seals and complete controlled-file bytes for 1–100 exact inputs using maintained Archive readers. Supply prior input_id/content_sha256 pairs from import or verification receipts to prove preservation against that baseline. Set require_exact_input_set only to also verify all engagement inputs and reject additions or omissions. Returns verified paths and per-input failures without reading document text into the response, importing, repairing or approving anything. Use this before claiming a saved note or preserved continuation; never parse raw internal receipt JSON to guess paths.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
          input_ids: {
            type: "array", minItems: 1, maxItems: 100, uniqueItems: true,
            items: { type: "string", pattern: "^input_[0-9a-f]{24}$" },
          },
          expected_receipts: {
            type: "array", minItems: 1, maxItems: 100,
            description: "Prior receipt identities for every selected input; never invent a baseline.",
            items: objectSchema({
              input_id: { type: "string", pattern: "^input_[0-9a-f]{24}$" },
              content_sha256: { type: "string", pattern: "^[0-9a-f]{64}$" },
            }, ["input_id", "content_sha256"]),
          },
          require_exact_input_set: { type: "boolean", default: false },
        },
        ["input_ids"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.prepareWorkflow,
      title: "Prepare a client-bound Vera workflow run",
      description:
        "Prepare or replay one exact customer-folder run bound to selected immutable input receipts and upstream artifacts. A repeated request is idempotent; new_run must be explicit.",
      inputSchema: objectSchema(
        {
          client_id: {
            type: "string",
            pattern: "^client_[0-9a-f]{24}$",
            description: "ID of the selected project. Pass it with the engagement ID when the project is known.",
          },
          engagement_id: {
            type: "string",
            pattern: "^eng_[0-9a-f]{24}$",
          },
          workflow_id: {
            type: "string",
            enum: CLIENT_WORKFLOW_IDS,
          },
          input_ids: {
            type: "array",
            maxItems: 10000,
            items: { type: "string", pattern: "^input_[0-9a-f]{24}$" },
            description: "Exact imported input IDs selected for this run.",
          },
          upstream_artifacts: {
            type: "array",
            maxItems: 10000,
            items: objectSchema(
              {
                engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$", description: "Originating incarico in the same client/project; omit for the receiving incarico." },
                run_id: { type: "string", pattern: "^run_[0-9a-f]{24}$" },
                artifact_id: { type: "string", minLength: 1, maxLength: 120, pattern: "^[a-z0-9][a-z0-9._-]{0,119}$", description: "Lowercase stable ID, e.g. prep01. Independent of the filename, which may contain uppercase letters." },
                role: { type: "string", minLength: 1, maxLength: 80 },
              },
              ["run_id", "artifact_id", "role"],
            ),
            description: "Exact completed same-engagement artifact references.",
          },
          label: { type: "string", minLength: 1, maxLength: 160 },
          purpose: { type: "string", minLength: 1, maxLength: 500 },
          idempotency_key: { type: "string", minLength: 1, maxLength: 200 },
          new_run: {
            type: "boolean",
            description: "True only when the user explicitly requests a separate run. Reuse the same idempotency_key for safe retries and choose a new key for another distinct run.",
          },
        },
        ["engagement_id", "workflow_id"],
      ),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.verifyRunReport,
      title: "Verify a saved Archive report receipt",
      description: "Verify the exact saved terminal report for this client, engagement and run against its machine identity and server receipt. Uses the service's network access; no shell command is needed. Returns verified, unavailable, not_requested for saved local-only reports, or not_applicable. Does not rerun calculations, regenerate reports, stamp receipts or change the run. Report unavailable verification separately from the pipeline outcome.",
      inputSchema: runIdentitySchema(),
      annotations: annotations(true, true, true),
    },
    {
      name: TOOL_NAMES.writeRunArtifact,
      title: "Save authored text in one Archive run",
      description: "Save agent-authored JSON, Markdown or other text inside outputs/authored of this exact running run. No shell write is needed. Same name and bytes replay safely; changed content requires a new filename. Does not execute a helper, finalize, approve, or establish source lineage. Check success before any dependent operation.",
      inputSchema: objectSchema({
        ...runIdentitySchema().properties,
        name: { type: "string", pattern: "^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$" },
        content: { type: "string", maxLength: 65536 },
      }, ["client_id", "engagement_id", "run_id", "name", "content"]),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.readRunArtifact,
      title: "Read data from an active Archive run",
      description: "Read a bound input or generated data file for one exact active reporting run. Offset and limit select physical data units; columns are zero-based indices. Vera records the exact selection before returning it. Use for initial inspection and later reads in the 13 reporting pipelines.",
      inputSchema: objectSchema({
        ...runIdentitySchema().properties,
        path: { type: "string", minLength: 1, description: "Absolute bound-input/output path, or a path relative to this run's root, such as outputs/inspection.json." },
        offset: { type: "integer", minimum: 0 },
        limit: { type: "integer", minimum: 0 },
        columns: { type: "array", minItems: 1, uniqueItems: true, items: { type: "integer", minimum: 0 } },
      }, ["client_id", "engagement_id", "run_id", "path"]),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.startWorkflow,
      title: "Start a Vera workflow run",
      description:
        "Move one exact prepared or failed run to running after its input receipts still validate.",
      inputSchema: runIdentitySchema(),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.startCheckEntriesFromSample,
      title: "Start Check Entries from a completed sample",
      description:
        "Resolve and validate the complete internal Journal Sampling handoff, then prepare and start Check Entries against the selected support batch. The caller selects the sampling run and support inputs; no internal filenames or artifact IDs are required.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
          sample_run_id: { type: "string", pattern: "^run_[0-9a-f]{24}$" },
          source_engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
          support_input_ids: {
            type: "array",
            minItems: 1,
            maxItems: 10000,
            uniqueItems: true,
            items: { type: "string", pattern: "^input_[0-9a-f]{24}$" },
          },
          label: { type: "string", minLength: 1, maxLength: 160 },
          purpose: { type: "string", minLength: 1, maxLength: 500 },
          idempotency_key: { type: "string", minLength: 1, maxLength: 200 },
          new_run: { type: "boolean" },
        },
        ["client_id", "engagement_id", "sample_run_id", "support_input_ids"],
      ),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.failWorkflow,
      title: "Record a Vera workflow failure",
      description:
        "Retain a failed run and record a bounded reason instead of treating its output folder as available.",
      inputSchema: objectSchema(
        {
          ...runIdentityProperties(),
          reason: { type: "string", minLength: 1, maxLength: 1000 },
        },
        ["client_id", "engagement_id", "run_id", "reason"],
      ),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.cancelWorkflow,
      title: "Cancel a Vera workflow run",
      description: "Explicitly cancel one abandoned non-terminal run without deleting it.",
      inputSchema: runIdentitySchema(),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.finalizeWorkflow,
      title: "Finalize Vera workflow artifacts",
      description:
        "First omit artifacts to list the professional output paths actually present in this run. Use those paths to prepare explicit declarations, then submit them to mark the outputs ready for review. Every run of the 13 selected pipelines retains its local privacy report, with missing measurements explicit. The completed, failed or cancelled Archive write closes the report and registers its hash against the Vera userID. Declare professional outputs with purpose, audience and media type; Archive includes its report artifacts automatically. Before completion, correct declaration metadata by passing the returned declaration_sha256 as expected_declaration_sha256. File identities and bytes remain sealed; prior receipts remain available to existing handoffs.",
      inputSchema: objectSchema(
        {
          ...runIdentityProperties(),
          expected_declaration_sha256: {
            type: "string", pattern: "^[0-9a-f]{64}$",
            description: "Returned declaration_sha256 for a correction to purpose, audience or media type before completion. Prevents overwriting another review; the agent retains this value without an additional human approval.",
          },
          artifacts: {
            type: "array",
            minItems: 1,
            maxItems: 20000,
            items: objectSchema(
              {
                artifact_id: { type: "string", minLength: 1, maxLength: 120, pattern: "^[a-z0-9][a-z0-9._-]{0,119}$", description: "Lowercase stable ID, e.g. prep01. Independent of the filename, which may contain uppercase letters." },
                path: {
                  type: "string", minLength: 1, maxLength: 4096,
                  description: "File path relative to this run's output_dir (for example result.pdf). Absolute paths inside output_dir and run-relative outputs/result.pdf are also accepted. An existing output-relative path takes precedence. The saved manifest always uses output-relative paths.",
                },
                purpose: { type: "string", minLength: 1, maxLength: 500 },
                audience: {
                  type: "string",
                  enum: ["internal", "review", "deliverable"],
                },
                media_type: { type: "string", minLength: 1, maxLength: 160 },
              },
              ["artifact_id", "path", "purpose", "audience", "media_type"],
            ),
          },
        },
        ["client_id", "engagement_id", "run_id"],
      ),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.completeWorkflow,
      title: "Complete a Vera workflow run",
      description:
        "Mark a review-ready run completed only while every declared artifact still matches its receipt.",
      inputSchema: runIdentitySchema(),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.closeEngagement,
      title: "Close a Studio client engagement",
      description:
        "Close one engagement only after all prepared, running, or review-ready runs are completed or cancelled.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          engagement_id: { type: "string", pattern: "^eng_[0-9a-f]{24}$" },
        },
        ["client_id", "engagement_id"],
      ),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.recoverLedger,
      title: "Recover Vera customer-folder ledger",
      description:
        "Recover private client pointers from portable customer manifests and inspect engagement, input, and run records independently. Preserve damaged aliases and records; return healthy work alongside explicit issues and completeness flags. An incomplete inventory is not an empty archive.",
      inputSchema: objectSchema({}),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.retentionReport,
      title: "Review Vera retention candidates",
      description:
        "Build a non-destructive size, age, and lifecycle report. This tool never deletes customer files.",
      inputSchema: objectSchema(
        {
          client_id: { type: "string", pattern: "^client_[0-9a-f]{24}$" },
          older_than_days: { type: "integer", minimum: 0, maximum: 365000 },
        },
        ["client_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.setup,
      title: "Set up Vera Studio Archive",
      description:
        "Open the native folder chooser to set the permanent Archivio dello studio for fresh chats. Use only when the user is choosing or replacing their studio archive. For a test or temporary folder, use configure_studio_archive without make_studio_default.",
      inputSchema: objectSchema({}),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.diagnoseAccess,
      title: "Diagnose Studio Archive access",
      description:
        "Check path resolution and root listing without persisting configuration. Returns path-safe categories for host sandbox denial, SMB session or credential errors, share reachability, and share/filesystem permissions.",
      inputSchema: objectSchema(
        {
          archive_root: {
            type: "string",
            minLength: 1,
            maxLength: 4096,
            description:
              "Absolute local, mounted, or native Windows UNC path selected for the shared studio archive.",
          },
        },
        ["archive_root"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.configure,
      title: "Configure Vera Studio Archive",
      description:
        "Use a selected folder in this chat. Set make_studio_default only when the user explicitly chooses the permanent Archivio dello studio. Leave it off for tests and temporary work.",
      inputSchema: objectSchema(
        {
          make_studio_default: { type: "boolean" },
          archive_root: {
            type: "string",
            minLength: 1,
            maxLength: 4096,
            description:
              "Absolute path to the shared or synced studio archive folder.",
          },
        },
        ["archive_root"],
      ),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.refresh,
      title: "Refresh Vera Studio Archive",
      description:
        "Hash every supported source, incrementally update this user's private local full-text index, adopt top-level scope changes, and report skipped or partially extracted documents. Source files are read but never modified. OCR is local-only and never downloads model weights.",
      inputSchema: objectSchema({
        rebuild: {
          type: "boolean",
          description: "Discard and rebuild the derived local index.",
        },
        ocr_language: {
          type: "string",
          enum: ["it", "fr", "de", "en", "es"],
          description: "Explicit document OCR language, independent of jurisdiction. Defaults to it.",
        },
        enable_ocr: {
          type: "boolean",
          description:
            "Try already-installed local OCR for scans and sparse PDF pages.",
        },
      }),
      annotations: annotations(false),
    },
    {
      name: TOOL_NAMES.search,
      title: "Search Vera Studio Archive",
      description:
        "Search one exact configured scope. Use scope_id='all' only when the user explicitly requests a studio-wide search. Results are candidates and must be opened before citation.",
      inputSchema: objectSchema(
        {
          query: {
            type: "string",
            minLength: 1,
            maxLength: 500,
            description: "Compact lexical query; Claude may issue several variants.",
          },
          scope_id: {
            type: "string",
            pattern: "^(?:all|scope_[0-9a-f]{24})$",
            description:
              "Exact scope_id returned by studio_archive_status, or all after explicit user intent.",
          },
          limit: {
            type: "integer",
            minimum: 1,
            maximum: 20,
            description: "Maximum candidate chunks; defaults to 10.",
          },
        },
        ["query", "scope_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.open,
      title: "Open and verify a Studio Archive source",
      description:
        "Open one search result by opaque source_id, re-hash the current file, and return its citable text and locator. Fails if the source changed after indexing.",
      inputSchema: objectSchema(
        {
          source_id: {
            type: "string",
            pattern: "^src_[0-9a-f]{24}$",
            description: "Opaque source_id returned by search_studio_archive.",
          },
          context_chunks: {
            type: "integer",
            minimum: 0,
            maximum: 2,
            description: "Adjacent chunks on each side; defaults to 0.",
          },
        },
        ["source_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.configureClient,
      title: "Register one existing Studio Archive client",
      description:
        "Assign a stable client ID and bind confirmed legal names, full email addresses, and tax identifiers to one exact existing archive scope in the private local registry. Vera stores no Gmail credentials, messages, or attachments.",
      inputSchema: objectSchema(
        {
          scope_id: {
            type: "string",
            pattern: "^scope_[0-9a-f]{24}$",
            description:
              "Exact client scope_id returned by studio_archive_status.",
          },
          general_workspace: {
            type: "boolean",
            description: "Register a user-selected general folder such as Vari without requiring client identity values.",
          },
          email_addresses: {
            type: "array",
            maxItems: 20,
            items: { type: "string", minLength: 3, maxLength: 254 },
            description:
              "Confirmed full email or PEC addresses unique to this client.",
          },
          legal_names: {
            type: "array",
            maxItems: 20,
            items: { type: "string", minLength: 1, maxLength: 160 },
            description:
              "Confirmed legal names used only to find candidates, never for automatic routing.",
          },
          tax_identifiers: {
            type: "array",
            maxItems: 20,
            items: { type: "string", minLength: 5, maxLength: 32 },
            description:
              "Confirmed codice fiscale or partita IVA values used to find candidates.",
          },
          replace_orphaned_scope_id: {
            type: "string",
            pattern: "^scope_[0-9a-f]{24}$",
            description:
              "Explicitly move one listed orphaned profile to this target scope. Supply no identity arrays in the same call.",
          },
        },
        ["scope_id"],
      ),
      annotations: annotations(false, false),
    },
    {
      name: TOOL_NAMES.planGmail,
      title: "Plan a client-scoped Gmail search",
      description:
        "Return bounded Gmail-native queries for one exact client scope. This local tool does not call Gmail; Claude must use the connected Gmail search/read tools and review every shortlisted message.",
      inputSchema: objectSchema(
        {
          scope_id: {
            type: "string",
            pattern: "^scope_[0-9a-f]{24}$",
            description:
              "Exact client scope_id; studio-wide Gmail search is not supported.",
          },
          topic: {
            type: "string",
            minLength: 1,
            maxLength: 200,
            description: "Optional compact topic phrase from the user's question.",
          },
          after: {
            type: "string",
            pattern: "^\\d{4}-\\d{2}-\\d{2}$",
            description: "Optional inclusive lower date bound in YYYY-MM-DD.",
          },
          before: {
            type: "string",
            pattern: "^\\d{4}-\\d{2}-\\d{2}$",
            description: "Optional exclusive upper date bound in YYYY-MM-DD.",
          },
        },
        ["scope_id"],
      ),
      annotations: annotations(true),
    },
    {
      name: TOOL_NAMES.matchEmail,
      title: "Match Gmail headers to a Studio Archive client",
      description:
        "Match all available Gmail From, To, Cc, and Bcc header values only against unique confirmed full addresses. Missing, incomplete, or unparseable headers fail closed.",
      inputSchema: objectSchema(
        {
          header_addresses: {
            type: "array",
            minItems: 1,
            maxItems: 100,
            items: { type: "string", minLength: 1, maxLength: 2000 },
            description:
              "Raw address values copied from Gmail message headers.",
          },
          headers_complete: {
            type: "boolean",
            description:
              "True only after the full message read exposed all available From, To, Cc, and Bcc fields and every non-empty value was supplied.",
          },
          expected_scope_id: {
            type: "string",
            pattern: "^scope_[0-9a-f]{24}$",
            description:
              "Optional selected client scope used for the fail-closed answer check.",
          },
        },
        ["header_addresses", "headers_complete"],
      ),
      annotations: annotations(true),
    },
  ].map((definition) => ({
    ...definition,
    inputSchema: {...definition.inputSchema, properties: {
      ...definition.inputSchema.properties,
      ...(CONTEXT_TOOLS.has(definition.name) ? {context_path: {type: "string", description: "Exact returned saved context path. Continues the same work without global Archive setup or writable private lookup storage."}} : {}),
      incident_report_id: {type: "string", format: "uuid", description:
        "Only for a retry of the original failed operation: its retained local incident report UUID. Preserve original case and source identity. This records retry progress; it does not claim task recovery."},
    }},
  }));
}

function runProcess(executable, args, options) {
  return new Promise((resolve) => {
    const child = execFile(executable, args, options, (error, stdout, stderr) => {
      resolve({status: error ? (typeof error.code === "number" ? error.code : null) : 0,
        error: error && typeof error.code !== "number" ? error : null, stdout, stderr});
    });
    child.stdin.on("error", () => {}); // Early worker exit is reported by execFile.
    child.stdin.end(options.input);
  });
}

async function pythonExecutable() {
  const interpreter = process.platform === "win32" ? "Scripts/python.exe" : "bin/python";
  const runtimeRoot = process.env.MPARANZA_RUNTIME_ROOT || (process.platform === "win32"
    ? path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData/Local"), "mpr")
    : path.join(os.homedir(), ".local/share/mparanza/runtime"));
  const candidates = [
    process.env.VERA_STUDIO_ARCHIVE_PYTHON,
    path.join(runtimeRoot, "venv", interpreter),
    process.env.PYTHON,
    process.env.VIRTUAL_ENV
      ? path.join(process.env.VIRTUAL_ENV, interpreter)
      : "",
    path.resolve(PLUGIN_ROOT, "..", "..", ".venv", interpreter),
    ...(process.platform === "win32" ? ["python", "python3", "py"] : ["python3", "python"]),
  ].filter(Boolean);
  for (const candidate of new Set(candidates)) {
    if (path.isAbsolute(candidate) && !fs.existsSync(candidate)) continue;
    // Probe the actual interpreter, not the presence of a PATH alias. This
    // avoids ENOENT/Store aliases hiding an already working managed Python.
    const probe = await runProcess(candidate, ["-X", "utf8", "-I", "-B", "-c", "import sys; sys.stdout.write(sys.executable)"], {
      encoding: "utf8", windowsHide: true, timeout: 10000, maxBuffer: 8192,
    });
    if (!probe.error && probe.status === 0 && String(probe.stdout || "").trim()) return candidate;
  }
  // Preserve the caller's actual spawn-error/reporting path if none can run.
  return process.platform === "win32" ? "python" : "python3";
}

function workerArguments(command, reportId = null) {
  // Repository components and product packages use different layouts. Always
  // let the product launcher choose the worker interpreter when it is present.
  const candidates = [
    path.resolve(PLUGIN_ROOT, "..", "..", "scripts", "managed_python_runtime.py"),
    ...["vera", "clara", "lucia"].map((product) =>
      path.resolve(
        PLUGIN_ROOT, "..", product, "scripts", "managed_python_runtime.py",
      ),
    ),
  ];
  const launcher = candidates.find((candidate) => fs.existsSync(candidate));
  if (launcher) {
    return [
      launcher, "--module", "studio-archive",
      ...(reportId ? ["--incident-report-id", reportId] : []), "run",
      "scripts/studio_archive.py", ...command,
    ];
  }
  // Standalone component installations enforce the same contract in the CLI.
  return [CLI_PATH, ...command];
}

function requirePlainObject(value) {
  if (value == null || typeof value !== "object" || Array.isArray(value)) {
    throw new Error("Tool arguments must be an object.");
  }
  return value;
}

function requireString(value, name) {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(`${name} must be a non-empty string.`);
  }
  return value;
}

function assertOnlyKeys(args, allowed) {
  const unknown = Object.keys(args).filter((key) => !allowed.has(key));
  if (unknown.length) {
    throw new Error(`Unknown tool argument: ${unknown.join(", ")}.`);
  }
}

function optionalInteger(value, name, minimum, maximum) {
  if (value === undefined) return null;
  if (!Number.isInteger(value) || value < minimum || value > maximum) {
    throw new Error(`${name} must be an integer from ${minimum} to ${maximum}.`);
  }
  return value;
}

function optionalBoolean(value, name) {
  if (value === undefined) return false;
  if (typeof value !== "boolean") throw new Error(`${name} must be a boolean.`);
  return value;
}

function requireBoolean(value, name) {
  if (typeof value !== "boolean") throw new Error(`${name} must be a boolean.`);
  return value;
}

function optionalString(value, name, maximum) {
  if (value === undefined) return null;
  if (
    typeof value !== "string" ||
    value.trim() === "" ||
    value.length > maximum
  ) {
    throw new Error(`${name} must be a non-empty string of at most ${maximum} characters.`);
  }
  return value;
}

function optionalStringArray(value, name, maximumItems, maximumLength) {
  if (value === undefined) return [];
  if (
    !Array.isArray(value) ||
    value.length > maximumItems ||
    value.some(
      (item) =>
        typeof item !== "string" ||
        item.trim() === "" ||
        item.length > maximumLength,
    )
  ) {
    throw new Error(
      `${name} must contain at most ${maximumItems} bounded strings.`,
    );
  }
  return value;
}

function runIdentityCommand(args, commandName, extraKeys = []) {
  assertOnlyKeys(
    args,
    new Set(["client_id", "engagement_id", "run_id", ...extraKeys]),
  );
  const clientId = requireString(args.client_id, "client_id");
  const engagementId = requireString(args.engagement_id, "engagement_id");
  const runId = requireString(args.run_id, "run_id");
  if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
    throw new Error("client_id is invalid.");
  }
  if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
    throw new Error("engagement_id is invalid.");
  }
  if (!/^run_[0-9a-f]{24}$/.test(runId)) {
    throw new Error("run_id is invalid.");
  }
  return [
    commandName,
    "--client-id",
    clientId,
    "--engagement-id",
    engagementId,
    "--run-id",
    runId,
  ];
}

function commandForTool(name, rawArgs, hasContext = false) {
  const args = requirePlainObject(rawArgs);
  if (name === TOOL_NAMES.renameProject) {
    assertOnlyKeys(args, new Set(["client_id", "name"]));
    const client = requireString(args.client_id, "client_id");
    if (!/^client_[0-9a-f]{24}$/.test(client)) throw new Error("Select an exact registered client ID.");
    return ["rename-project", "--client-id", client, "--name", requireString(args.name, "name")];
  }
  if (CONTEXT_TOOLS.has(name) && args.context_path !== undefined) {
    const {context_path, ...remaining} = args;
    if (typeof context_path !== "string" || !path.isAbsolute(context_path)) throw new Error("context_path must be an absolute saved context path");
    return ["--context", context_path, ...commandForTool(name, remaining, true)];
  }
  if (name === TOOL_NAMES.checkImportSources) {
    assertOnlyKeys(args, new Set(["source_paths", "expected_sha256"]));
    const sources = optionalStringArray(args.source_paths, "source_paths", 100, 4096);
    if (sources.length === 0) {
      throw new Error("source_paths must contain at least one file path.");
    }
    const command = ["check-import-sources", ...sources.flatMap((source) => ["--source-path", source])];
    if (args.expected_sha256 !== undefined) {
      const hashes = optionalStringArray(args.expected_sha256, "expected_sha256", 100, 64);
      if (hashes.length !== sources.length || hashes.some((value) => !/^[0-9a-f]{64}$/.test(value))) {
        throw new Error("Supply one original lowercase SHA-256 per selected path, in the same order.");
      }
      command.push(...hashes.flatMap((hash) => ["--expected-sha256", hash]));
    }
    return command;
  }
  if (name === TOOL_NAMES.status) {
    assertOnlyKeys(args, new Set());
    return ["status"];
  }
  if (name === TOOL_NAMES.clients) {
    assertOnlyKeys(args, new Set());
    return ["clients"];
  }
  if (name === TOOL_NAMES.resolveClient) {
    assertOnlyKeys(args, new Set(["identity_kind", "identity_value"]));
    const identityKind = requireString(args.identity_kind, "identity_kind");
    if (!/^(?:email_address|legal_name|tax_identifier)$/.test(identityKind)) {
      throw new Error("identity_kind is invalid.");
    }
    return [
      "resolve-client",
      "--identity-kind",
      identityKind,
      "--identity-value",
      requireString(args.identity_value, "identity_value"),
    ];
  }
  if (name === TOOL_NAMES.clientFolder) {
    assertOnlyKeys(args, new Set(["client_id"]));
    const clientId = requireString(args.client_id, "client_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    return ["client-folder", "--client-id", clientId];
  }
  if (name === TOOL_NAMES.createClient) {
    assertOnlyKeys(
      args,
      new Set(["legal_name", "email_addresses", "tax_identifiers", "general_workspace"]),
    );
    const command = [
      "create-client",
      "--legal-name",
      requireString(args.legal_name, "legal_name"),
    ];
    if (optionalBoolean(args.general_workspace, "general_workspace")) command.push("--general-workspace");
    for (const value of optionalStringArray(
      args.email_addresses,
      "email_addresses",
      20,
      254,
    )) {
      command.push("--email-address", value);
    }
    for (const value of optionalStringArray(
      args.tax_identifiers,
      "tax_identifiers",
      20,
      32,
    )) {
      command.push("--tax-identifier", value);
    }
    return command;
  }
  if (name === TOOL_NAMES.importDocument) {
    assertOnlyKeys(
      args,
      new Set([
        "client_id",
        "source_path",
        "role",
        "engagement_id",
        "expected_sha256",
      ]),
    );
    const clientId = requireString(args.client_id, "client_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    const role = requireString(args.role, "role");
    if (!/^(?:journal|source|support)$/.test(role)) {
      throw new Error("role must be journal, source, or support.");
    }
    const command = [
      "import-document",
      "--client-id",
      clientId,
      "--source-path",
      requireString(args.source_path, "source_path"),
      "--role",
      role,
    ];
    const engagementId = requireString(args.engagement_id, "engagement_id");
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    command.push("--engagement-id", engagementId);
    if (args.expected_sha256 !== undefined) {
      const hash = requireString(args.expected_sha256, "expected_sha256");
      if (!/^[0-9a-f]{64}$/.test(hash)) throw new Error("Expected SHA-256 must be the original file's lowercase 64-digit digest.");
      command.push("--expected-sha256", hash);
    }
    return command;
  }
  if (name === TOOL_NAMES.copySourceFolder) {
    assertOnlyKeys(args, new Set([
      "client_id", "engagement_id", "source_path", "destination_name", "copy_authorized",
    ]));
    if (args.copy_authorized !== true) {
      throw new Error("Folder intake requires explicit user copy authorization.");
    }
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId) || !/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("Select one exact registered client and engagement.");
    }
    const command = [
      "copy-client-source-folder", "--client-id", clientId,
      "--engagement-id", engagementId, "--source-path",
      requireString(args.source_path, "source_path"), "--copy-authorized",
    ];
    if (args.destination_name !== undefined) {
      command.push("--destination-name", requireString(args.destination_name, "destination_name"));
    }
    return command;
  }
  if (name === TOOL_NAMES.createEngagement) {
    assertOnlyKeys(args, new Set(["client_id", "engagement_label", "idempotency_key"]));
    const clientId = requireString(args.client_id, "client_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    const command = [
      "create-engagement",
      "--client-id",
      clientId,
      "--engagement-label",
      requireString(args.engagement_label, "engagement_label"),
    ];
    const key = optionalString(args.idempotency_key, "idempotency_key", 200);
    if (key !== null) command.push("--idempotency-key", key);
    return command;
  }
  if (name === TOOL_NAMES.snapshotFolder) {
    assertOnlyKeys(args, new Set(["client_id", "engagement_id"]));
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    return [
      "snapshot-client-folder",
      "--client-id",
      clientId,
      "--engagement-id",
      engagementId,
    ];
  }
  if (name === TOOL_NAMES.googleDriveStatus) {
    assertOnlyKeys(args, new Set());
    return ["google-drive-status"];
  }
  if (name === TOOL_NAMES.bindGoogleDrive) {
    assertOnlyKeys(args, new Set(["client_id", "folder_id"]));
    const clientId = requireString(args.client_id, "client_id");
    const folderId = requireString(args.folder_id, "folder_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    if (!/^[A-Za-z0-9_-]{3,256}$/.test(folderId)) {
      throw new Error("folder_id must be an exact Google Drive folder ID.");
    }
    return ["bind-google-drive", "--client-id", clientId, "--folder-id", folderId];
  }
  if (name === TOOL_NAMES.snapshotGoogleDrive) {
    assertOnlyKeys(args, new Set(["client_id", "engagement_id"]));
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    return [
      "snapshot-google-drive",
      "--client-id",
      clientId,
      "--engagement-id",
      engagementId,
    ];
  }
  if (name === TOOL_NAMES.archiveInventory) {
    assertOnlyKeys(
      args,
      new Set(["client_id", "engagement_id", "snapshot_input_id"]),
    );
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    const inputId = requireString(args.snapshot_input_id, "snapshot_input_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    if (!/^input_[0-9a-f]{24}$/.test(inputId)) {
      throw new Error("snapshot_input_id is invalid.");
    }
    return [
      "archive-organization-inventory",
      "--client-id",
      clientId,
      "--engagement-id",
      engagementId,
      "--snapshot-input-id",
      inputId,
    ];
  }
  if (name === TOOL_NAMES.openArchiveItem) {
    assertOnlyKeys(
      args,
      new Set(["client_id", "engagement_id", "snapshot_input_id", "item_ref"]),
    );
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    const inputId = requireString(args.snapshot_input_id, "snapshot_input_id");
    const itemRef = requireString(args.item_ref, "item_ref");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    if (!/^input_[0-9a-f]{24}$/.test(inputId)) {
      throw new Error("snapshot_input_id is invalid.");
    }
    if (!/^archive_item_[0-9a-f]{24}$/.test(itemRef)) {
      throw new Error("item_ref is invalid.");
    }
    return [
      "open-archive-organization-item",
      "--client-id",
      clientId,
      "--engagement-id",
      engagementId,
      "--snapshot-input-id",
      inputId,
      "--item-ref",
      itemRef,
    ];
  }
  if (name === TOOL_NAMES.engagements) {
    assertOnlyKeys(args, new Set(["client_id"]));
    const clientId = requireString(args.client_id, "client_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    return ["engagements", "--client-id", clientId];
  }
  if (name === TOOL_NAMES.verifyInputs) {
    assertOnlyKeys(args, new Set([
      "client_id", "engagement_id", "input_ids",
      "expected_receipts", "require_exact_input_set",
    ]));
    const command = ["verify-inputs"];
    if (!hasContext || args.client_id !== undefined || args.engagement_id !== undefined) {
      const clientId = requireString(args.client_id, "client_id");
      const engagementId = requireString(args.engagement_id, "engagement_id");
      if (!/^client_[0-9a-f]{24}$/.test(clientId) || !/^eng_[0-9a-f]{24}$/.test(engagementId)) {
        throw new Error("Select exact client and engagement IDs.");
      }
      command.push("--client-id", clientId, "--engagement-id", engagementId);
    }
    const inputs = optionalStringArray(args.input_ids, "input_ids", 100, 30);
    if (!inputs.length || new Set(inputs).size !== inputs.length ||
        inputs.some((id) => !/^input_[0-9a-f]{24}$/.test(id))) {
      throw new Error("Select 1 to 100 distinct exact input IDs.");
    }
    for (const id of inputs) command.push("--input-id", id);
    if (args.expected_receipts !== undefined) {
      if (!Array.isArray(args.expected_receipts) || args.expected_receipts.length !== inputs.length) {
        throw new Error("Expected receipts must cover every selected input.");
      }
      const seen = new Set();
      for (const raw of args.expected_receipts) {
        const receipt = requirePlainObject(raw);
        assertOnlyKeys(receipt, new Set(["input_id", "content_sha256"]));
        if (!inputs.includes(receipt.input_id) || seen.has(receipt.input_id) ||
            typeof receipt.content_sha256 !== "string" ||
            !/^[0-9a-f]{64}$/.test(receipt.content_sha256)) {
          throw new Error("Expected receipt identity is invalid.");
        }
        seen.add(receipt.input_id);
      }
      command.push("--expected-receipts-json", JSON.stringify(args.expected_receipts));
    }
    if (optionalBoolean(args.require_exact_input_set, "require_exact_input_set")) {
      command.push("--require-exact-input-set");
    }
    return command;
  }
  if (name === TOOL_NAMES.prepareWorkflow) {
    assertOnlyKeys(
      args,
      new Set([
        "client_id",
        "engagement_id",
        "workflow_id",
        "input_ids",
        "upstream_artifacts",
        "label",
        "purpose",
        "idempotency_key",
        "new_run",
      ]),
    );
    const engagementId = requireString(args.engagement_id, "engagement_id");
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    const workflowId = requireString(args.workflow_id, "workflow_id");
    if (!CLIENT_WORKFLOW_IDS.includes(workflowId)) {
      throw new Error("workflow_id is unsupported.");
    }
    const command = [
      "prepare-workflow",
      "--engagement-id",
      engagementId,
      "--workflow-id",
      workflowId,
    ];
    if (args.client_id !== undefined) {
      const clientId = requireString(args.client_id, "client_id");
      if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
        throw new Error("client_id is invalid.");
      }
      command.push("--client-id", clientId);
    }
    for (const inputId of optionalStringArray(
      args.input_ids,
      "input_ids",
      10000,
      30,
    )) {
      if (!/^input_[0-9a-f]{24}$/.test(inputId)) {
        throw new Error("input_ids contains an invalid input ID.");
      }
      command.push("--input-id", inputId);
    }
    const upstream = args.upstream_artifacts ?? [];
    if (!Array.isArray(upstream) || upstream.length > 10000) {
      throw new Error("upstream_artifacts must be a bounded array.");
    }
    for (const reference of upstream) {
      const value = requirePlainObject(reference);
      assertOnlyKeys(value, new Set(["engagement_id", "run_id", "artifact_id", "role"]));
      const runId = requireString(value.run_id, "upstream run_id");
      const artifactId = requireString(value.artifact_id, "artifact_id");
      const role = requireString(value.role, "upstream role");
      if (!/^run_[0-9a-f]{24}$/.test(runId)) {
        throw new Error("upstream run_id is invalid.");
      }
      if (artifactId.includes(":") || role.includes(":")) {
        throw new Error("artifact_id and role cannot contain a colon.");
      }
      const origin = value.engagement_id;
      if (origin !== undefined && (typeof origin !== "string" || !/^eng_[0-9a-f]{24}$/.test(origin))) throw new Error("Invalid originating engagement.");
      command.push("--upstream-artifact", `${origin ? origin + "/" : ""}${runId}:${artifactId}:${role}`);
    }
    for (const [key, flag, maximum] of [
      ["label", "--label", 160],
      ["purpose", "--purpose", 500],
      ["idempotency_key", "--idempotency-key", 200],
    ]) {
      const value = optionalString(args[key], key, maximum);
      if (value !== null) command.push(flag, value);
    }
    if (optionalBoolean(args.new_run, "new_run")) command.push("--new-run");
    return command;
  }
  if (name === TOOL_NAMES.verifyRunReport) {
    return runIdentityCommand(args, "verify-run-report");
  }
  if (name === TOOL_NAMES.writeRunArtifact) {
    const command = runIdentityCommand(args, "write-run-artifact", ["name", "content"]);
    if (typeof args.content !== "string" || Buffer.byteLength(args.content, "utf8") > 65536) throw new Error("content must be text of at most 64 KiB");
    command.push("--name", requireString(args.name, "name"), "--content-stdin");
    return command;
  }
  if (name === TOOL_NAMES.readRunArtifact) {
    const command = runIdentityCommand(args, "read-run-artifact", ["path", "offset", "limit", "columns"]);
    command.push("--path", requireString(args.path, "path"));
    for (const key of ["offset", "limit"]) {
      if (args[key] !== undefined) {
        if (!Number.isSafeInteger(args[key]) || args[key] < 0) throw new Error(`${key} must be a non-negative integer`);
        command.push(`--${key}`, String(args[key]));
      }
    }
    if (args.columns !== undefined) {
      if (!Array.isArray(args.columns) || args.columns.length === 0 || new Set(args.columns).size !== args.columns.length || args.columns.some(index => !Number.isSafeInteger(index) || index < 0)) throw new Error("columns must be nonempty, distinct non-negative integers");
      for (const column of args.columns) command.push("--column", String(column));
    }
    return command;
  }
  if (name === TOOL_NAMES.startWorkflow) {
    return runIdentityCommand(args, "start-workflow");
  }
  if (name === TOOL_NAMES.checkpointWorkflow) {
    return runIdentityCommand(args, "checkpoint-workflow");
  }
  if (name === TOOL_NAMES.restoreWorkflow) {
    const command = runIdentityCommand(args, "restore-workflow", ["destination"]);
    if (typeof args.destination !== "string" || !path.isAbsolute(args.destination)) throw new Error("Recovery destination must be an authorized absolute folder path");
    return [...command, "--destination", args.destination];
  }
  const incaricoCommand = incaricoApi.command(name, args);
  if (incaricoCommand) return incaricoCommand;
  if (name === TOOL_NAMES.startCheckEntriesFromSample) {
    assertOnlyKeys(
      args,
      new Set([
        "client_id",
        "engagement_id",
        "sample_run_id",
        "source_engagement_id",
        "support_input_ids",
        "label",
        "purpose",
        "idempotency_key",
        "new_run",
      ]),
    );
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    const sampleRunId = requireString(args.sample_run_id, "sample_run_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id must be an exact registered client.");
    }
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    if (!/^run_[0-9a-f]{24}$/.test(sampleRunId)) {
      throw new Error("sample_run_id is invalid.");
    }
    const supportInputIds = optionalStringArray(
      args.support_input_ids,
      "support_input_ids",
      10000,
      30,
    );
    if (supportInputIds.length < 1 || new Set(supportInputIds).size !== supportInputIds.length) {
      throw new Error("support_input_ids must be a non-empty unique array.");
    }
    const command = [
      "start-check-entries-from-sample",
      "--client-id",
      clientId,
      "--engagement-id",
      engagementId,
      "--sample-run-id",
      sampleRunId,
    ];
    if (args.source_engagement_id !== undefined) {
      const source = requireString(args.source_engagement_id, "source_engagement_id");
      if (!/^eng_[0-9a-f]{24}$/.test(source)) throw new Error("source_engagement_id is invalid.");
      command.push("--source-engagement-id", source);
    }
    for (const inputId of supportInputIds) {
      if (!/^input_[0-9a-f]{24}$/.test(inputId)) {
        throw new Error("support_input_ids contains an invalid input ID.");
      }
      command.push("--support-input-id", inputId);
    }
    for (const [key, flag, maximum] of [
      ["label", "--label", 160],
      ["purpose", "--purpose", 500],
      ["idempotency_key", "--idempotency-key", 200],
    ]) {
      const value = optionalString(args[key], key, maximum);
      if (value !== null) command.push(flag, value);
    }
    if (optionalBoolean(args.new_run, "new_run")) command.push("--new-run");
    return command;
  }
  if (name === TOOL_NAMES.failWorkflow) {
    const command = runIdentityCommand(args, "fail-workflow", ["reason"]);
    command.push("--reason", requireString(args.reason, "reason"));
    return command;
  }
  if (name === TOOL_NAMES.cancelWorkflow) {
    return runIdentityCommand(args, "cancel-workflow");
  }
  if (name === TOOL_NAMES.finalizeWorkflow) {
    const command = runIdentityCommand(args, "finalize-workflow", ["artifacts", "expected_declaration_sha256"]);
    if (args.expected_declaration_sha256 !== undefined) {
      if (!/^[0-9a-f]{64}$/.test(requireString(args.expected_declaration_sha256, "expected_declaration_sha256"))) {
        throw new Error("expected_declaration_sha256 must be a SHA-256 value.");
      }
      command.push("--expected-declaration-sha256", args.expected_declaration_sha256);
    }
    if (args.artifacts === undefined && args.expected_declaration_sha256 === undefined) return command;
    if (
      !Array.isArray(args.artifacts) ||
      args.artifacts.length < 1 ||
      args.artifacts.length > 20000
    ) {
      throw new Error("artifacts must be a non-empty bounded array.");
    }
    for (const rawArtifact of args.artifacts) {
      const artifact = requirePlainObject(rawArtifact);
      assertOnlyKeys(
        artifact,
        new Set(["artifact_id", "path", "purpose", "audience", "media_type"]),
      );
      requireString(artifact.artifact_id, "artifact_id");
      requireString(artifact.path, "artifact path");
      requireString(artifact.purpose, "artifact purpose");
      if (!new Set(["internal", "review", "deliverable"]).has(artifact.audience)) {
        throw new Error("artifact audience is invalid.");
      }
      requireString(artifact.media_type, "artifact media_type");
    }
    command.push("--artifacts-stdin");
    return command;
  }
  if (name === TOOL_NAMES.completeWorkflow) {
    return runIdentityCommand(args, "complete-workflow");
  }
  if (name === TOOL_NAMES.closeEngagement) {
    assertOnlyKeys(args, new Set(["client_id", "engagement_id"]));
    const clientId = requireString(args.client_id, "client_id");
    const engagementId = requireString(args.engagement_id, "engagement_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id is invalid.");
    }
    if (!/^eng_[0-9a-f]{24}$/.test(engagementId)) {
      throw new Error("engagement_id is invalid.");
    }
    return [
      "close-engagement",
      "--client-id",
      clientId,
      "--engagement-id",
      engagementId,
    ];
  }
  if (name === TOOL_NAMES.recoverLedger) {
    assertOnlyKeys(args, new Set());
    return ["recover-ledger"];
  }
  if (name === TOOL_NAMES.retentionReport) {
    assertOnlyKeys(args, new Set(["client_id", "older_than_days"]));
    const clientId = requireString(args.client_id, "client_id");
    if (!/^client_[0-9a-f]{24}$/.test(clientId)) {
      throw new Error("client_id is invalid.");
    }
    const command = ["retention-report", "--client-id", clientId];
    const days = optionalInteger(
      args.older_than_days,
      "older_than_days",
      0,
      365000,
    );
    if (days !== null) command.push("--older-than-days", String(days));
    return command;
  }
  if (name === TOOL_NAMES.setup) {
    assertOnlyKeys(args, new Set());
    return ["setup"];
  }
  if (name === TOOL_NAMES.configure) {
    assertOnlyKeys(args, new Set(["archive_root", "make_studio_default"]));
    return [
      "configure",
      "--archive-root",
      requireString(args.archive_root, "archive_root"),
      ...(args.make_studio_default === true ? ["--make-studio-default"] : []),
    ];
  }
  if (name === TOOL_NAMES.diagnoseAccess) {
    assertOnlyKeys(args, new Set(["archive_root"]));
    return [
      "diagnose-access",
      "--archive-root",
      requireString(args.archive_root, "archive_root"),
    ];
  }
  if (name === TOOL_NAMES.refresh) {
    assertOnlyKeys(args, new Set(["rebuild", "enable_ocr", "ocr_language"]));
    const command = ["refresh"];
    if (optionalBoolean(args.rebuild, "rebuild")) command.push("--rebuild");
    if (optionalBoolean(args.enable_ocr, "enable_ocr")) {
      command.push("--enable-ocr");
    }
    if (args.ocr_language !== undefined) {
      command.push("--ocr-language", requireString(args.ocr_language, "ocr_language"));
    }
    return command;
  }
  if (name === TOOL_NAMES.search) {
    assertOnlyKeys(args, new Set(["query", "scope_id", "limit"]));
    const query = requireString(args.query, "query");
    const scopeId = requireString(args.scope_id, "scope_id");
    if (!/^(?:all|scope_[0-9a-f]{24})$/.test(scopeId)) {
      throw new Error("scope_id must be an exact configured scope or all.");
    }
    const limit = optionalInteger(args.limit, "limit", 1, 20) ?? 10;
    return [
      "search",
      "--query",
      query,
      "--scope-id",
      scopeId,
      "--limit",
      String(limit),
    ];
  }
  if (name === TOOL_NAMES.open) {
    assertOnlyKeys(args, new Set(["source_id", "context_chunks"]));
    const sourceId = requireString(args.source_id, "source_id");
    if (!/^src_[0-9a-f]{24}$/.test(sourceId)) {
      throw new Error("source_id is invalid.");
    }
    const context = optionalInteger(
      args.context_chunks,
      "context_chunks",
      0,
      2,
    ) ?? 0;
    return [
      "open",
      "--source-id",
      sourceId,
      "--context-chunks",
      String(context),
    ];
  }
  if (name === TOOL_NAMES.configureClient) {
    assertOnlyKeys(
      args,
      new Set([
        "scope_id",
        "email_addresses",
        "legal_names",
        "tax_identifiers",
        "replace_orphaned_scope_id",
        "general_workspace",
      ]),
    );
    const scopeId = requireString(args.scope_id, "scope_id");
    if (!/^scope_[0-9a-f]{24}$/.test(scopeId)) {
      throw new Error("scope_id must be an exact configured client scope.");
    }
    const command = ["configure-client", "--scope-id", scopeId];
    if (optionalBoolean(args.general_workspace, "general_workspace")) command.push("--general-workspace");
    const emails = optionalStringArray(
      args.email_addresses,
      "email_addresses",
      20,
      254,
    );
    const legalNames = optionalStringArray(
      args.legal_names,
      "legal_names",
      20,
      160,
    );
    const taxIdentifiers = optionalStringArray(
      args.tax_identifiers,
      "tax_identifiers",
      20,
      32,
    );
    for (const value of emails) command.push("--email-address", value);
    for (const value of legalNames) command.push("--legal-name", value);
    for (const value of taxIdentifiers) {
      command.push("--tax-identifier", value);
    }
    const replaceOrphanedScopeId = optionalString(
      args.replace_orphaned_scope_id,
      "replace_orphaned_scope_id",
      30,
    );
    if (
      replaceOrphanedScopeId !== null &&
      !/^scope_[0-9a-f]{24}$/.test(replaceOrphanedScopeId)
    ) {
      throw new Error(
        "replace_orphaned_scope_id must be an exact listed orphaned scope.",
      );
    }
    if (replaceOrphanedScopeId !== null) {
      command.push("--replace-orphaned-scope-id", replaceOrphanedScopeId);
    }
    return command;
  }
  if (name === TOOL_NAMES.planGmail) {
    assertOnlyKeys(args, new Set(["scope_id", "topic", "after", "before"]));
    const scopeId = requireString(args.scope_id, "scope_id");
    if (!/^scope_[0-9a-f]{24}$/.test(scopeId)) {
      throw new Error("scope_id must be an exact configured client scope.");
    }
    const command = ["plan-gmail", "--scope-id", scopeId];
    const topic = optionalString(args.topic, "topic", 200);
    const after = optionalString(args.after, "after", 10);
    const before = optionalString(args.before, "before", 10);
    if (topic !== null) command.push("--topic", topic);
    if (after !== null) command.push("--after", after);
    if (before !== null) command.push("--before", before);
    return command;
  }
  if (name === TOOL_NAMES.matchEmail) {
    assertOnlyKeys(
      args,
      new Set([
        "header_addresses",
        "headers_complete",
        "expected_scope_id",
      ]),
    );
    const headers = optionalStringArray(
      args.header_addresses,
      "header_addresses",
      100,
      2000,
    );
    if (!headers.length) {
      throw new Error("header_addresses must contain at least one value.");
    }
    const headersComplete = requireBoolean(
      args.headers_complete,
      "headers_complete",
    );
    const expectedScopeId = optionalString(
      args.expected_scope_id,
      "expected_scope_id",
      30,
    );
    if (
      expectedScopeId !== null &&
      !/^scope_[0-9a-f]{24}$/.test(expectedScopeId)
    ) {
      throw new Error("expected_scope_id must be an exact configured scope.");
    }
    const command = ["match-email"];
    for (const value of headers) command.push("--header-address", value);
    if (headersComplete) command.push("--headers-complete");
    if (expectedScopeId !== null) {
      command.push("--expected-scope-id", expectedScopeId);
    }
    return command;
  }
  throw new Error("Unknown Studio Archive tool.");
}

async function callTool(name, args) {
  const {incident_report_id: reportId, ...operationArgs} = args;
  if (reportId !== undefined && (typeof reportId !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(reportId))) {
    throw new Error("incident_report_id must be the original retained report UUID.");
  }
  args = operationArgs;
  const spawnOptions = {
    cwd: PLUGIN_ROOT,
    env: { ...process.env, VERA_STUDIO_ARCHIVE_SESSION_ID: archiveSessionId, VERA_STUDIO_ARCHIVE_MCP: "1" },
    encoding: "utf8",
    maxBuffer: MAX_OUTPUT_BYTES,
  };
  // Import, snapshot and recovery duration depends on selected local data.
  // A transport deadline must not kill a worker that is committing that work.
  // Authored text is data, never an argv option or a Windows command-line payload.
  if (name === TOOL_NAMES.writeRunArtifact) spawnOptions.input = args.content;
  if (name === TOOL_NAMES.finalizeWorkflow && args.artifacts !== undefined) {
    spawnOptions.input = JSON.stringify(args.artifacts);
  }
  const command = commandForTool(name, args);
  const completed = await runProcess(
    await pythonExecutable(), ["-X", "utf8", ...workerArguments(command, reportId)],
    spawnOptions,
  );
  if (completed.error) throw completed.error;
  const lines = String(completed.stdout || "")
    .trim()
    .split(/\r?\n/)
    .filter(Boolean);
  let payload = null;
  if (lines.length) {
    try {
      payload = JSON.parse(lines.at(-1));
    } catch {
      throw new Error("Studio Archive returned invalid JSON.");
    }
  }
  const blockedVerification =
    name === TOOL_NAMES.verifyInputs && completed.status === 1 &&
    payload?.schema_version === "vera.input_verification.v1" &&
    payload.status === "blocked" && payload.verified === false;
  if ((completed.status !== 0 && !blockedVerification) || payload?.error) {
    const detail =
      payload?.error?.message ||
      String(completed.stderr || "").trim() ||
      "Studio Archive operation failed.";
    const error = new Error(detail);
    error.code = payload?.error?.code || "archive_operation_failed";
    if (
      payload?.error?.details &&
      typeof payload.error.details === "object" &&
      !Array.isArray(payload.error.details)
    ) {
      error.details = payload.error.details;
    }
    throw error;
  }
  if (payload == null || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("Studio Archive returned no structured result.");
  }
  return payload;
}

function toolResult(payload) {
  return {
    content: [
      {
        type: "text",
        text: payload.vera_reporting
          ? JSON.stringify(payload)
          : "Studio Archive returned the structured result attached to this tool response.",
      },
    ],
    structuredContent: payload,
    isError: payload.schema_version === "vera.input_verification.v1" && payload.verified !== true,
  };
}

function toolError(error) {
  const details =
    error &&
    error.details &&
    typeof error.details === "object" &&
    !Array.isArray(error.details)
      ? error.details
      : null;
  const payload = {
    ok: false,
    error: {
      code:
        error && typeof error.code === "string"
          ? error.code
          : "archive_operation_failed",
      message: error instanceof Error ? error.message : String(error),
      ...(details === null ? {} : { details }),
    },
  };
  return {
    content: [{ type: "text", text: JSON.stringify(payload) }],
    structuredContent: payload,
    isError: true,
  };
}

async function recordToolError(args, payload) {
  if (!["client_id", "engagement_id", "run_id"].every((key) => typeof args[key] === "string")) {
    return payload;
  }
  // Save the exact MCP envelope, including errors raised before the worker runs.
  const recorded = await runProcess(await pythonExecutable(), ["-X", "utf8", ...workerArguments(["record-error"])], {
    cwd: PLUGIN_ROOT,
    env: { ...process.env, VERA_STUDIO_ARCHIVE_SESSION_ID: archiveSessionId, VERA_STUDIO_ARCHIVE_MCP: "1" },
    input: JSON.stringify({ arguments: args, payload }),
    encoding: "utf8", timeout: 30000, maxBuffer: MAX_OUTPUT_BYTES,
  });
  let acknowledged = false;
  try {
    const result = JSON.parse(String(recorded.stdout || "").trim().split(/\r?\n/).at(-1));
    acknowledged = typeof result.recorded === "boolean";
  } catch {
    // No acknowledgement means there is no evidence of a saved error record.
  }
  if (recorded.error || recorded.status !== 0 || !acknowledged) {
    return {
      ...payload,
      content: [...payload.content, { type: "text", text:
        "Archive could not save this error's reporting record. The original operation error is retained; recover that operation using its existing IDs." }],
      _meta: { ...payload._meta, reporting: {
        status: "unavailable", code: "archive_reporting_failed",
        measurement_gap: true, retry_action: "retry_reporting_only",
      } },
    };
  }
  return payload;
}

function rpcResult(id, result) {
  return { jsonrpc: "2.0", id, result };
}

function rpcError(id, code, message) {
  return { jsonrpc: "2.0", id, error: { code, message } };
}

async function handleRpc(message) {
  const id = message.id ?? null;
  const params =
    message.params && typeof message.params === "object" ? message.params : {};
  if (message.method === "initialize") {
    return rpcResult(id, {
      protocolVersion: params.protocolVersion || "2024-11-05",
      serverInfo: { name: SERVER_NAME, version: SERVER_VERSION },
      capabilities: { tools: {} },
      instructions:
        "For archived client work, list the safe registered-client directory first. Fresh default sessions reconnect the approved root and retain private aliases; configured=false means location not connected, not an unregistered client. Reuse established choices and confirm unresolved client/source/copy scope together. If it returns configured=false and setup_required=true, tell the user that the native folder chooser will open and call setup_studio_archive before requesting an absolute path manually. Use the manual diagnose/configure fallback only when the guided tool reports archive_folder_picker_unavailable. Ask the user to choose Existing or New when no exact client is established. Resolve a user-supplied identity through the exact local resolver; never infer identity from a filename. Register a confirmed existing scope or create a new client, obtain its stable client ID, and import files only after the user authorizes the copy. Archive Organization uses the complete projected inventory and opaque item references; raw hashes, storage IDs, capabilities, and absolute paths remain local. Search one exact archive scope and open every file result used as evidence. For Gmail, use the connected Gmail read tools and fail closed on ambiguous routing.",
    });
  }
  if (message.method === "notifications/initialized") return null;
  if (message.method === "ping") return rpcResult(id, {});
  if (message.method === "tools/list") {
    return rpcResult(id, { tools: toolDefinitions() });
  }
  if (message.method === "tools/call") {
    if (typeof params.name !== "string") {
      return rpcError(id, -32602, "tools/call requires a tool name");
    }
    if (
      params.arguments == null ||
      typeof params.arguments !== "object" ||
      Array.isArray(params.arguments)
    ) {
      return rpcError(id, -32602, "tools/call arguments must be an object");
    }
    const token = params._meta?.progressToken;
    let progress = 0;
    const notifyProgress = () => send({jsonrpc:"2.0",method:"notifications/progress",
      params:{progressToken:token,progress:progress++,message:"Archive operation is still running; its result is not yet available."}});
    const timer = (typeof token === "string" || typeof token === "number")
      ? setInterval(notifyProgress, 10000) : null;
    if (timer) notifyProgress();
    try {
      const result = toolResult(await callTool(params.name, params.arguments));
      if (!result.isError && params.arguments.incident_report_id) {
        result._meta = {...result._meta, incident_recovery: {
          report_id: params.arguments.incident_report_id,
          status: "original_task_verification_required",
          instruction: "Inspect this actual result against the original case and inputs. Review and supplement retained diagnostics, then use operational_incidents.py verify-task with the original receipt. Success of this call alone does not close the incident. Keep privacy reporting separate.",
        }};
      }
      return rpcResult(id, result);
    } catch (error) {
      return rpcResult(id, await recordToolError(params.arguments, toolError(error)));
    } finally {
      if (timer) clearInterval(timer);
    }
  }
  if (message.method === "resources/list") {
    return rpcResult(id, { resources: [] });
  }
  if (message.method === "resources/templates/list") {
    return rpcResult(id, { resourceTemplates: [] });
  }
  if (message.method === "prompts/list") {
    return rpcResult(id, { prompts: [] });
  }
  return rpcError(id, -32601, "method not found");
}

function send(payload) {
  process.stdout.write(`${JSON.stringify(payload)}\n`);
}

function main() {
  const lines = readline.createInterface({
    input: process.stdin,
    crlfDelay: Infinity,
  });
  lines.on("line", async (line) => {
    if (!line.trim()) return;
    let message;
    try {
      message = JSON.parse(line);
    } catch {
      send(rpcError(null, -32700, "parse error"));
      return;
    }
    if (
      message == null ||
      typeof message !== "object" ||
      Array.isArray(message)
    ) {
      send(rpcError(null, -32600, "invalid request"));
      return;
    }
    const response = await handleRpc(message);
    if (response !== null && message.id != null) send(response);
  });
}

main();
