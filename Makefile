.PHONY: install test bench figures docs clean

PYTHON := python

install:
	$(PYTHON) -m pip install -e ".[dev,hpc]"

test:
	$(PYTHON) -m pytest

bench:
	$(PYTHON) -m benchmarks.bench_saturation_freq | tee benchmarks/results.txt

figures:
	mkdir -p figures
	$(PYTHON) -m hydroterrain compare \
		--scenario-unif AR_unif --scenario-var AR_var \
		--output figures/AR_comparison.png
	$(PYTHON) -m hydroterrain compare \
		--scenario-unif CA_unif --scenario-var CA_var \
		--output figures/CA_comparison.png
	$(PYTHON) -m hydroterrain spatial-map \
		--scenario-unif AR_unif --scenario-var AR_var \
		--output figures/AR_spatial_freq.png
	$(PYTHON) -m hydroterrain spatial-map \
		--scenario-unif CA_unif --scenario-var CA_var \
		--output figures/CA_spatial_freq.png

docs:
	cd docs/source && sphinx-build -b html . ../build && \
	echo "Docs built in docs/build/index.html"

clean:
	find . -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache *.egg-info build dist
	rm -rf docs/build
	rm -rf benchmarks/results.json benchmarks/results.txt
