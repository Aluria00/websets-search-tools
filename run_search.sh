#!/bin/bash
# Easy search wrapper that automatically uses the virtual environment

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Activate the virtual environment and run the search
source "$SCRIPT_DIR/venv/bin/activate" && python3 "$SCRIPT_DIR/search.py" "$@"