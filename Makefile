.PHONY: all deploy traffic capture analyze report clean help install test

# Default target
all: deploy traffic capture analyze report

# Help target
help:
	@echo "ECMP Hash Validation - Makefile"
	@echo ""
	@echo "Available targets:"
	@echo "  all         - Run complete test suite (default)"
	@echo "  deploy      - Deploy network topology"
	@echo "  traffic     - Generate traffic"
	@echo "  capture     - Capture traffic"
	@echo "  analyze     - Analyze captured traffic"
	@echo "  report      - Generate test reports"
	@echo "  test        - Run all tests"
	@echo "  clean       - Clean up test artifacts"
	@echo "  install     - Install dependencies"
	@echo "  help        - Show this help message"

# Install dependencies
install:
	@echo "Installing Python dependencies..."
	pip3 install -r requirements.txt
	@echo "Installing Containerlab..."
	bash -c "$$(curl -sL https://get.containerlab.dev)" -- -v latest
	@echo "Installation completed"

# Deploy topology
deploy:
	@echo "Deploying network topology..."
	python3 scripts/deploy.py --verify
	@echo "Topology deployed successfully"

# Generate traffic
traffic:
	@echo "Generating traffic..."
	python3 scripts/traffic_gen.py --type mixed
	@echo "Traffic generation completed"

# Capture traffic
capture:
	@echo "Capturing traffic..."
	python3 scripts/capture.py --verify --stats
	@echo "Traffic capture completed"

# Analyze results
analyze:
	@echo "Analyzing captured traffic..."
	python3 scripts/analyzer.py
	@echo "Analysis completed"

# Generate reports
report:
	@echo "Generating test reports..."
	python3 scripts/report_gen.py
	@echo "Reports generated successfully"

# Run all tests
test: all
	@echo "All tests completed"

# Clean up
clean:
	@echo "Cleaning up test artifacts..."
	@echo "Stopping and removing containers..."
	-docker ps -a --filter "name=clab-ecmp" --format "{{.Names}}" | xargs -r docker rm -f
	@echo "Removing generated files..."
	-rm -rf results/
	-rm -f topology/topology-*-paths.yaml
	-rm -f topology/frr/ecmp-router.conf
	-rm -rf clab-*/
	-rm -f *.pcap
	-rm -f *.log
	@echo "Cleanup completed"

# Clean results only
clean-results:
	@echo "Cleaning results directory..."
	-rm -rf results/
	@echo "Results cleaned"

# Clean containers only
clean-containers:
	@echo "Cleaning containers..."
	-docker ps -a --filter "name=clab-ecmp" --format "{{.Names}}" | xargs -r docker rm -f
	@echo "Containers cleaned"

# Show status
status:
	@echo "Container status:"
	@docker ps -a --filter "name=clab-ecmp" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
	@echo ""
	@echo "Results directory:"
	@ls -lh results/ 2>/dev/null || echo "No results directory"

# View logs
logs:
	@echo "Viewing test logs..."
	@if [ -f results/logs/test.log ]; then \
		cat results/logs/test.log; \
	else \
		echo "No log file found"; \
	fi

# Open Allure report
allure-open:
	@echo "Opening Allure report..."
	@if [ -d results/allure-report ]; then \
		allure open results/allure-report; \
	else \
		echo "No Allure report found. Run 'make report' first."; \
	fi

# Generate Allure report
allure-generate:
	@echo "Generating Allure report..."
	@if [ -d results/allure-results ]; then \
		allure generate results/allure-results -o results/allure-report --clean; \
	else \
		echo "No Allure results found. Run tests first."; \
	fi

# Validate configuration
validate:
	@echo "Validating configuration..."
	python3 -c "import yaml; config = yaml.safe_load(open('config/test_config.yaml')); print('Configuration is valid')"

# Show system info
info:
	@echo "System Information:"
	@echo "  OS: $$(uname -s)"
	@echo "  Kernel: $$(uname -r)"
	@echo "  Python: $$(python3 --version)"
	@echo "  Docker: $$(docker --version)"
	@echo "  Containerlab: $$(containerlab version 2>/dev/null || echo 'Not installed')"

# Quick test (short duration)
test-quick:
	@echo "Running quick test..."
	python3 scripts/deploy.py
	python3 scripts/traffic_gen.py --type tcp
	python3 scripts/capture.py --duration 30
	python3 scripts/analyzer.py
	python3 scripts/report_gen.py
	@echo "Quick test completed"

# Full test (long duration)
test-full:
	@echo "Running full test suite..."
	python3 scripts/deploy.py
	python3 scripts/traffic_gen.py --type mixed
	python3 scripts/capture.py --duration 300
	python3 scripts/analyzer.py
	python3 scripts/report_gen.py
	@echo "Full test completed"

# Test with N paths
test-n-paths:
	@echo "Testing with N paths..."
	@if [ -z "$(NUM_PATHS)" ]; then \
		echo "Usage: make test-n-paths NUM_PATHS=4"; \
		exit 1; \
	fi
	python3 scripts/deploy.py --num-paths $(NUM_PATHS)
	python3 scripts/traffic_gen.py --type mixed
	python3 scripts/capture.py
	python3 scripts/analyzer.py
	python3 scripts/report_gen.py
	@echo "Test with $(NUM_PATHS) paths completed"
