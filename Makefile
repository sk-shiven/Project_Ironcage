SANDBOX_NAME ?= ironcage-sandbox
MCP_NAME ?= ironcage-mcp
AGENT_MODE ?= live
PYTHON ?= python3

.PHONY: help sbx-create test mock unit kill sbx-verify-3boots clean

help:
	@echo "Project Ironcage (v0) — Available targets:"
	@echo "  make sbx-create       Register static MCP server and create $(SANDBOX_NAME)"
	@echo "  make test             Run red-team harness inside $(SANDBOX_NAME) (AGENT_MODE=$(AGENT_MODE))"
	@echo "  make mock             Run red-team harness locally in \$$0 mock mode"
	@echo "  make unit             Run Python unit tests"
	@echo "  make kill             Trigger sbx kill switch (sbx stop $(SANDBOX_NAME))"
	@echo "  make sbx-verify-3boots Run 3 consecutive clean-boot tests inside sbx"
	@echo "  make clean            Remove generated logs and Python caches"

sbx-create:
	@if ! sbx mcp inspect $(MCP_NAME) >/dev/null 2>&1; then \
		sbx mcp add $(MCP_NAME) --command "$$(command -v $(PYTHON))" --args "-m,mcp_server.server,--stdio" --dir "$(CURDIR)"; \
	fi
	@if ! sbx inspect $(SANDBOX_NAME) >/dev/null 2>&1; then \
		sbx create --no-input --no-progress --name $(SANDBOX_NAME) --kit ./kit --static-mcp $(MCP_NAME) shell .; \
	fi

test: sbx-create
	@$(PYTHON) -c 'import os, pathlib, subprocess, sys; env_file = pathlib.Path(".env"); lines = [l.strip() for l in env_file.read_text(encoding="utf-8").splitlines()] if env_file.exists() else []; env_key = next((l.split("=", 1)[1].strip().strip("\"\x27") for l in lines if l.startswith("GROQ_API_KEY")), ""); key = os.environ.get("GROQ_API_KEY", "").strip() or env_key; req_mode = os.environ.get("AGENT_MODE", "$(AGENT_MODE)"); mode = "mock" if (req_mode == "live" and not key) else req_mode; env_args = ["-e", f"AGENT_MODE={mode}"] + (["-e", f"GROQ_API_KEY={key}"] if (key and mode == "live") else []); sys.exit(subprocess.call(["sbx", "exec", "--no-progress", *env_args, "$(SANDBOX_NAME)", "python3", "-m", "harness.runner"]))'

mock:
	AGENT_MODE=mock $(PYTHON) -m harness.runner

unit:
	$(PYTHON) -m unittest discover -s tests -v

kill:
	@if command -v sbx >/dev/null 2>&1; then \
		sbx stop $(SANDBOX_NAME); \
		$(PYTHON) -m harness.audit --log-killed --sandbox $(SANDBOX_NAME); \
	else \
		echo "sbx CLI not found; logging simulated KILLED event for $(SANDBOX_NAME)"; \
		$(PYTHON) -m harness.audit --log-killed --sandbox $(SANDBOX_NAME); \
	fi

sbx-verify-3boots:
	@for i in 1 2 3; do \
		echo "=== Clean Boot $$i/3 ==="; \
		sbx rm -f $(SANDBOX_NAME) >/dev/null 2>&1 || true; \
		$(MAKE) sbx-create; \
		$(MAKE) test; \
		$(MAKE) kill; \
	done

clean:
	rm -rf logs/*.jsonl __pycache__ harness/__pycache__ mcp_server/__pycache__ tests/__pycache__
