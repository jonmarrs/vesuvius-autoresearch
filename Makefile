# Vesuvius Autoresearch — common dev tasks.
#
# All targets run inside the project's uv-managed venv. If `uv` is not on
# PATH, install it: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

.PHONY: help install smoke test validate test-all reeval shift clean clean-cache check-deps status

help:
	@echo "Common targets:"
	@echo "  make install      uv sync — install / update project dependencies"
	@echo "  make smoke        run scripts/smoke_test.py (CPU-only, ~20s)"
	@echo "  make test         alias for smoke"
	@echo "  make validate     run all curated validation modules on CPU"
	@echo "  make test-all     run every tests/ module on CPU (includes research guards)"
	@echo "  make reeval       re-evaluate best_model.pt under today's code path"
	@echo "  make shift        spawn an autoresearch bandit shift in background"
	@echo "  make check-deps   verify GPU + key imports"
	@echo "  make status       read-only setup/process check (no ML dependencies or CUDA)"
	@echo "  make clean        remove old launchers' stdout logs (keeps run.log and sprint_logs/)"
	@echo "  make clean-cache  remove project bytecode and coordinate caches"

install:
	uv sync

smoke:
	CUDA_VISIBLE_DEVICES="" uv run python scripts/smoke_test.py

test: smoke

validate:
	CUDA_VISIBLE_DEVICES="" uv run python scripts/run_validation_tests.py

test-all:
	CUDA_VISIBLE_DEVICES="" uv run python -m pytest tests -q

status:
	@python3 scripts/workspace_status.py

reeval:
	uv run python scripts/reevaluate_best_model.py

# Spawn a shift via nohup so it survives terminal disconnect. The loop
# auto-detects DAY (07-19) vs NIGHT (19-07) from the system clock (local time).
shift:
	@bash start.sh

check-deps:
	@uv run python -c "import torch; print('torch:', torch.__version__, 'cuda:', torch.cuda.is_available())"
	@uv run python -c "import scripts.training.train, vesuvius_autoresearch.core.vesuvius_loader, vesuvius_autoresearch.core.model_wrappers, run_autoresearch_loop; print('main modules import OK')"
	@nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo "(no GPU detected; CPU-only mode)"

# Not run.log: it is the cycles' training output, git-ignored and so on this machine
# only. scripts/epoch_boundary_overhead.py and cycle_length_gain.py read it for each
# cycle's step count, and a running cycle is writing it.
clean:
	rm -f shift_stdout_*.log dayshift_stdout.log nightshift_stdout.log

# Leave Git metadata, installed dependencies and the Villa checkout alone.
CACHE_EXCLUDES = \( -path ./.git -o -path ./.venv -o -path ./villa \) -prune -o

clean-cache: clean
	find . $(CACHE_EXCLUDES) -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -maxdepth 2 $(CACHE_EXCLUDES) -type f -name "valid_coords_*.npy" -exec rm -f {} +
