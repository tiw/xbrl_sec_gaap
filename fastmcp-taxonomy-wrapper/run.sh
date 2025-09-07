#!/bin/bash

# FastMCP Taxonomy Wrapper Run Script

# Set default environment variables if not already set
export TAXONOMY_API_URL=${TAXONOMY_API_URL:-"http://localhost:8000"}
export MCP_LOG_LEVEL=${MCP_LOG_LEVEL:-"INFO"}
export MCP_TIMEOUT=${MCP_TIMEOUT:-"30"}

echo "Starting FastMCP Taxonomy Wrapper..."
echo "API URL: $TAXONOMY_API_URL"
echo "Log Level: $MCP_LOG_LEVEL"

# Check if fastmcp is installed
if ! command -v fastmcp &> /dev/null; then
    echo "Error: fastmcp is not installed. Please run: pip install fastmcp"
    exit 1
fi

# Check if server.py exists
if [ ! -f "server.py" ]; then
    echo "Error: server.py not found in current directory"
    exit 1
fi

# Run the MCP server
echo "Running: fastmcp run server.py"
fastmcp run server.py