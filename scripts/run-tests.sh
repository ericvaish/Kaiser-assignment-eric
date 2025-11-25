#!/bin/bash
# Run tests for the healthcare scheduler

set -e

echo "=== Running Healthcare Scheduler Tests ==="
echo ""

# Navigate to backend directory
cd "$(dirname "$0")/../backend"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt -q

# Run tests
echo ""
echo "Running pytest..."
pytest tests/ -v --tb=short

echo ""
echo "=== Tests Complete ==="


