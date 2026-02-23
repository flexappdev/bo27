#!/bin/bash
# Run BO27 test suite

set -e

echo "Running BO27 Test Suite..."
echo "========================="

# Install test dependencies if needed
pip install -q pytest pytest-asyncio pytest-cov

# Run tests with coverage
python -m pytest tests/ \
    -v \
    --cov=services \
    --cov=core \
    --cov=models \
    --cov-report=term-missing \
    --cov-report=html:coverage_report \
    "$@"

echo ""
echo "Test run complete!"
echo "Coverage report available at: coverage_report/index.html"
