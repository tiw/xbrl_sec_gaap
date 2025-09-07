# Deployment Guide

This guide explains how to deploy and configure the FastMCP Taxonomy wrapper.

## Prerequisites

1. **Python 3.8+** installed
2. **FastMCP** library: `pip install fastmcp`
3. **Dependencies**: `pip install httpx pydantic`
4. **Running Taxonomy API** service (default: http://localhost:8000)

## Installation

### Option 1: Direct Installation

```bash
# Clone or download the project
git clone <repository-url>
cd fastmcp-taxonomy-wrapper

# Install dependencies
pip install fastmcp httpx pydantic

# Set environment variables
export TAXONOMY_API_URL="http://localhost:8000"
export MCP_LOG_LEVEL="INFO"

# Run the server
fastmcp run server.py
```

### Option 2: Using the Run Script

```bash
# Make the script executable
chmod +x run.sh

# Run with default settings
./run.sh

# Or with custom API URL
TAXONOMY_API_URL="http://your-api-server:8000" ./run.sh
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `TAXONOMY_API_URL` | `http://localhost:8000` | Base URL for the Taxonomy API |
| `MCP_LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `MCP_TIMEOUT` | `30` | Request timeout in seconds |
| `MCP_MAX_RETRIES` | `3` | Maximum retry attempts |
| `MCP_SERVER_NAME` | `TaxonomyKB` | MCP server name |
| `MCP_MAX_CONCURRENT` | `10` | Maximum concurrent requests |

### Example .env File

```bash
# Copy .env.example to .env and customize
cp .env.example .env

# Edit .env with your settings
TAXONOMY_API_URL=http://your-taxonomy-api:8000
MCP_LOG_LEVEL=DEBUG
MCP_TIMEOUT=60
```

## MCP Client Configuration

### For Kiro IDE

Add to your `.kiro/settings/mcp.json`:

```json
{
  "mcpServers": {
    "taxonomy-kb": {
      "command": "fastmcp",
      "args": ["run", "/path/to/fastmcp-taxonomy-wrapper/server.py"],
      "env": {
        "TAXONOMY_API_URL": "http://localhost:8000",
        "MCP_LOG_LEVEL": "INFO"
      }
    }
  }
}
```

### For Claude Desktop

Add to your Claude Desktop MCP configuration:

```json
{
  "mcpServers": {
    "taxonomy-kb": {
      "command": "fastmcp",
      "args": ["run", "server.py"],
      "cwd": "/path/to/fastmcp-taxonomy-wrapper",
      "env": {
        "TAXONOMY_API_URL": "http://localhost:8000"
      }
    }
  }
}
```

## Testing the Deployment

### 1. Test Basic Functionality

```bash
# Run the test script
python test_basic.py
```

### 2. Test MCP Tools

```bash
# Run usage examples
python examples/usage_examples.py
```

### 3. Manual Testing

```bash
# Start the server
fastmcp run server.py

# In another terminal, test with fastmcp client
fastmcp dev server.py
```

## Production Deployment

### Using systemd (Linux)

Create `/etc/systemd/system/taxonomy-mcp.service`:

```ini
[Unit]
Description=FastMCP Taxonomy Wrapper
After=network.target

[Service]
Type=simple
User=mcp-user
WorkingDirectory=/opt/fastmcp-taxonomy-wrapper
Environment=TAXONOMY_API_URL=http://localhost:8000
Environment=MCP_LOG_LEVEL=INFO
ExecStart=/usr/local/bin/fastmcp run server.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl enable taxonomy-mcp
sudo systemctl start taxonomy-mcp
sudo systemctl status taxonomy-mcp
```

### Using Docker

Create `Dockerfile`:

```dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

ENV TAXONOMY_API_URL=http://host.docker.internal:8000
ENV MCP_LOG_LEVEL=INFO

CMD ["fastmcp", "run", "server.py"]
```

Build and run:

```bash
docker build -t taxonomy-mcp .
docker run -p 8001:8001 -e TAXONOMY_API_URL=http://your-api:8000 taxonomy-mcp
```

## Monitoring and Logging

### Log Files

Logs are written to stdout by default. To save to file:

```bash
fastmcp run server.py > taxonomy-mcp.log 2>&1
```

### Health Monitoring

The server includes built-in health checking. Monitor the logs for:

- Connection status to Taxonomy API
- Request/response times
- Error rates
- Tool usage statistics

### Common Log Messages

- `Starting TaxonomyKB MCP server` - Server startup
- `Search completed: 'query' returned N results` - Successful searches
- `API not available` - Taxonomy API connection issues
- `Failed to process natural language query` - Query processing errors

## Troubleshooting

### Common Issues

1. **Connection Refused**
   ```
   Error: Connection failed to http://localhost:8000
   ```
   - Check if Taxonomy API is running
   - Verify TAXONOMY_API_URL is correct
   - Check network connectivity

2. **Import Errors**
   ```
   ModuleNotFoundError: No module named 'fastmcp'
   ```
   - Install FastMCP: `pip install fastmcp`
   - Check Python environment

3. **Permission Denied**
   ```
   Permission denied: './run.sh'
   ```
   - Make script executable: `chmod +x run.sh`

4. **Timeout Errors**
   ```
   Request timeout after 30s
   ```
   - Increase MCP_TIMEOUT value
   - Check API server performance

### Debug Mode

Enable debug logging:

```bash
export MCP_LOG_LEVEL=DEBUG
fastmcp run server.py
```

### Testing API Connectivity

```bash
# Test API health
curl http://localhost:8000/health

# Test API search endpoint
curl "http://localhost:8000/api/v1/agent/search/simple?q=assets&limit=5"
```

## Performance Tuning

### Concurrent Requests

Adjust concurrent request limits:

```bash
export MCP_MAX_CONCURRENT=20
```

### Timeout Settings

For slow networks:

```bash
export MCP_TIMEOUT=60
export MCP_MAX_RETRIES=5
```

### Memory Usage

Monitor memory usage and adjust Python settings if needed:

```bash
# Limit memory usage
export PYTHONMALLOC=malloc
```

## Security Considerations

1. **Network Security**
   - Use HTTPS for production API endpoints
   - Implement proper firewall rules
   - Consider VPN for internal API access

2. **Access Control**
   - The MCP server has no built-in authentication
   - Rely on MCP client authentication
   - Restrict network access to authorized clients

3. **Data Privacy**
   - Logs may contain query data
   - Implement log rotation and retention policies
   - Consider data anonymization for logs

## Support

For issues and questions:

1. Check the logs for error messages
2. Verify API connectivity
3. Test with minimal configuration
4. Review environment variables
5. Check FastMCP documentation: https://github.com/jlowin/fastmcp