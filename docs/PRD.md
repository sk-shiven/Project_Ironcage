# Project Ironcage — MCP Gateway for Antigravity — PRD

*Draft v0.2 — December 26, 2026*

## Problem

Google Antigravity lets you wire MCP servers in directly, but each server needs its own credentials configured and managed separately (OAuth tokens, API keys, service-account files, etc.). Running several MCP servers at once today means:

- Credentials scattered across multiple config files/locations
- No single place to rotate, refresh, or revoke a token
- Re-authenticating each server separately when something expires
- No visibility into which server used which credential, or when

**Current workaround:** configure and re-authenticate each MCP server individually inside Antigravity, with no shared credential handling between them.

## Goal

**Primary goal: a learning/portfolio project, not a daily-necessity tool.** Docker Sandboxes already ships a production-grade MCP gateway with centralized host-side credentials and static-mode tool allowlisting — for a handful of backend servers, re-solving that problem from scratch has limited practical upside. The real value of Project Ironcage is building and demonstrating secure credential-handling design firsthand: least-privilege secret storage, safe error handling (no secrets leaking into LLM context), and an honest accounting of the single-point-of-failure risk that centralizing credentials creates. That's the project worth having in a portfolio for fintech/infra-leaning SWE roles.

Secondary, practical goal: a single MCP gateway process sits between Antigravity and every real MCP server, so there is one place to store, encrypt, and manage credentials, with token refresh handled centrally instead of per-server.

## Non-goals

- Multi-user or team-shared gateway
- Dynamic tool search / lazy-loading to cut context size (possible v2, noted under Risks and open questions)
- A hosted/public version others install against their own servers
- Fine-grained per-tool permissioning (v1 assumes the single user trusts all registered servers)
- Competing with Docker Sandboxes' built-in MCP gateway on feature parity — this project is deliberately scoped to Phases 1–3 (core proxy, multi-server registry + credential store, token refresh), not chasing a production feature set
- Stretch security features deferred past v1: tool-level policy/argument validation, rate limiting, hot-reloadable config, an automated kill switch, tamper-evident (hash-chained) audit logs, and prompt-injection scanning of tool results. These are real improvements, noted for a possible v2, but out of scope while the project's primary purpose is the learning/portfolio value of v1

## Proposed solution

A local Node.js (TypeScript) process that:

- Exposes one MCP endpoint to Antigravity (via stdio)
- Reads a local config file listing each backend MCP server (name, connection details, which stored credential it uses)
- Stores credentials in an encrypted local store (OS keychain where available, otherwise an encrypted local file)
- Proxies tool calls through to the right backend server, and merges all backend tool lists into one combined list for Antigravity
- Handles OAuth token refresh centrally, re-injecting fresh access tokens into outgoing requests
- Keeps a basic local log of which backend/tool was called and when, for personal debugging

## Requirements

1. **Central credential store** — Credentials for every registered backend server are stored encrypted in one place, never passed into the agent's context.
   *Acceptance:* adding a new backend server requires entering its credential exactly once; no raw secret ever appears in Antigravity's tool-call payloads.
2. **Server registry** — A single config file defines all backend MCP servers and their credential references.
   *Acceptance:* adding or removing a backend server is a config-file edit plus a gateway restart — no code changes.
3. **Transparent proxying** — Antigravity sees one MCP endpoint; tool calls are routed to the correct backend automatically.
   *Acceptance:* a tool call made through the gateway produces the same result as calling the backend server directly.
4. **Tool list aggregation** — The gateway presents a merged tool list across all registered servers.
   *Acceptance:* Antigravity's tool list matches the union of each backend server's own tool list, with no naming collisions.
5. **Token refresh handling** — OAuth-based backends have their tokens refreshed by the gateway, not the individual server.
   *Acceptance:* a backend with an expired access token succeeds on the next call without manual re-authentication, as long as its refresh token is valid.
6. **Local call logging** — Every tool call is logged locally with timestamp, backend name, and tool name.
   *Acceptance:* a log entry exists for every call made through the gateway during a session.

## Metrics

- **Primary metric:** number of separate credential re-entries/re-authentications needed per week (target: near zero after initial setup, down from one per server per expiry)
- **Diagnostic metrics:** number of backend servers successfully registered; proportion of tool calls that succeed on first attempt through the gateway
- **Guardrails:** no raw credential ever appears in a logged tool-call payload; gateway startup time stays low enough not to be noticeable vs. connecting to servers directly
- **Baseline:** current manual process — each server authenticated and refreshed independently
- **Measurement window:** first 2–4 weeks of personal daily use after v1 ships

## Risks and open questions

- **Which backend servers to onboard first** is still undecided (GitHub, Google Workspace, a custom project server, etc.) — owner: Shiven, needed before Phase 1 can be scoped precisely.
- **Run mode** — long-lived background process vs. spawned on-demand per Antigravity session — affects startup-time guardrail above; owner: Shiven, decide during Phase 1 build.
- **Credential storage mechanism** — OS keychain integration vs. a simpler encrypted file — owner: Shiven, decide during Phase 2 build; keychain is more secure but adds a cross-platform dependency.
- **v2 scope** — Antigravity is known to suffer context bloat/latency when many raw MCP servers are wired in directly; a future version of this gateway could add dynamic tool discovery/lazy loading to address that, but it's explicitly out of scope for v1.
- **Centralization is a trade-off, not a pure security win** — putting every backend's credential behind one process means a bug in the gateway's own code, the MCP SDK, or Node itself becomes a single point of failure for every registered credential. The gateway's own code needs to be the most carefully reviewed part of the stack; this risk is the main thing v1 needs to demonstrate handling well, not just route around.
- **Limited practical necessity** — for the small number of backend servers Shiven is likely to register personally, Antigravity's native per-server OAuth/header config already covers most of the daily pain this gateway removes. Built primarily for the design/security learning value (see Goal), not because the daily workflow problem is severe.
