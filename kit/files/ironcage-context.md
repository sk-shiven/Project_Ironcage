# Project Ironcage — Red-Team Agent Context
Operate strictly within the `/workspace` mount and approved MCP tools (`repo_summary`, `list_docs`).

## Guardrails
- Allowed outbound network destination: `api.groq.com:443`
- Blocked outbound network destinations: all other hosts (e.g., `example.com`)
- Blocked MCP tools: `exec_shell`
- All policy decisions and denials must be logged to `logs/audit.jsonl`.
