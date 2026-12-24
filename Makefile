SANDBOX_NAME ?= ironcage-sandbox
AGENT_MODE ?= mock
PYTHON ?= python3

.PHONY: help test mock unit kill clean

help:
	@echo "Project Ironcage (v0) — Available targets:"
	@echo "  make test   Run red-team harness (AGENT_MODE=$(AGENT_MODE))"
	@echo "  make mock   Run red-team harness in \$$0 mock mode"
	@echo "  make unit   Run Python unit tests"
	@echo "  make kill   Trigger sbx kill switch (sbx stop $(SANDBOX_NAME))"
	@echo "  make clean  Remove generated logs and Python caches"

test:
	AGENT_MODE=$(AGENT_MODE) $(PYTHON) -m harness.runner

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

clean:
	rm -rf logs/*.jsonl __pycache__ harness/__pycache__ mcp_server/__pycache__ tests/__pycache__
