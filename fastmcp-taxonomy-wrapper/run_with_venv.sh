#!/bin/bash

# FastMCP Taxonomy Wrapper Run Script with Virtual Environment

# Get the directory of this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Set default environment variables if not already set
export TAXONOMY_API_URL=${TAXONOMY_API_URL:-"http://localhost:8003"}
export MCP_LOG_LEVEL=${MCP_LOG_LEVEL:-"INFO"}
export MCP_TIMEOUT=${MCP_TIMEOUT:-"30"}

echo "Starting FastMCP Taxonomy Wrapper with virtual environment..."
echo "Script directory: $SCRIPT_DIR"
echo "API URL: $TAXONOMY_API_URL"
echo "Log Level: $MCP_LOG_LEVEL"

# Check if virtual environment exists
if [ ! -d "$SCRIPT_DIR/venv" ]; then
    echo "Error: Virtual environment not found at $SCRIPT_DIR/venv"
    echo "Please run: python -m venv venv && source venv/bin/activate && pip install fastmcp httpx pydantic"
    exit 1
fi

# Activate virtual environment and run
cd "$SCRIPT_DIR"
source venv/bin/activate

# Check if fastmcp is installed
if ! command -v fastmcp &> /dev/null; then
    echo "Error: fastmcp is not installed in the virtual environment"
    echo "Please run: pip install fastmcp httpx pydantic"
    exit 1
fi

# Check if server.py exists
if [ ! -f "server.py" ]; then
    echo "Error: server.py not found in $SCRIPT_DIR"
    exit 1
fi

# Run the MCP server
echo "Running: fastmcp run server.py"
fastmcp run server.py