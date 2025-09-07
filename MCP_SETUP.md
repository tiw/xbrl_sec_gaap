# MCP Configuration for Taxonomy Knowledge Base

## Quick Setup (Copy this to your MCP client config)

```json
{
  "mcpServers": {
    "taxonomy-kb": {
      "command": "python3",
      "args": ["/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper/server.py"],
      "env": {
        "PYTHONPATH": "/Users/tingwang/work/xbrl_sec_gaap:/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper"
      },
      "description": "XBRL Taxonomy Knowledge Base - Direct access to GAAP and SEC financial concepts with natural language search and relationship mapping"
    }
  }
}
```

## Alternative Configuration with Logging

```json
{
  "mcpServers": {
    "taxonomy-gaap-sec": {
      "command": "python3",
      "args": ["/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper/server.py"],
      "env": {
        "PYTHONPATH": "/Users/tingwang/work/xbrl_sec_gaap:/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper",
        "LOG_LEVEL": "DEBUG"
      },
      "description": "GAAP & SEC Taxonomy Server - Complete financial concept database with 17,967 concepts, calculation validation, and semantic search capabilities"
    }
  }
}
```

## Configuration for Different MCP Clients

### Claude Desktop
Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "taxonomy-kb": {
      "command": "python3",
      "args": ["/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper/server.py"],
      "env": {
        "PYTHONPATH": "/Users/tingwang/work/xbrl_sec_gaap:/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper"
      },
      "description": "XBRL Taxonomy Knowledge Base - Direct access to GAAP and SEC financial concepts with natural language search and relationship mapping"
    }
  }
}
```

### Continue.dev
Add to your `~/.continue/config.json`:

```json
{
  "experimental": {
    "modelProviders": {
      "openai": {
        "apiBase": "https://api.openai.com/v1",
        "apiKey": "your-api-key"
      }
    }
  },
  "mcpServers": {
    "taxonomy-kb": {
      "command": "python3",
      "args": ["/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper/server.py"],
      "env": {
        "PYTHONPATH": "/Users/tingwang/work/xbrl_sec_gaap:/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper"
      },
      "description": "XBRL Taxonomy Knowledge Base - Direct access to GAAP and SEC financial concepts with natural language search and relationship mapping"
    }
  }
}
```

## Available Tools

Once configured, you'll have access to these MCP tools:

1. **search_concepts** - Search for financial concepts using natural language
2. **get_concept_details** - Get detailed information about a specific concept
3. **query_relationships** - Query relationships between concepts
4. **validate_calculation** - Validate calculation relationships
5. **explain_concept** - Get natural language explanations of concepts
6. **natural_language_query** - Execute complex natural language queries
7. **health_check** - Check system health status

## Environment Variables

You can customize the server behavior with these environment variables:

- `LOG_LEVEL`: DEBUG, INFO, WARNING, ERROR (default: INFO)
- `TAXONOMY_DB_PATH`: Custom database path (default: ./taxonomy.db)
- `SERVER_NAME`: Custom server name (default: Taxonomy Knowledge Base)

## Testing the Configuration

After adding the configuration, restart your MCP client and test with:

```
@taxonomy-kb search_concepts query="revenue" limit=5
@taxonomy-kb health_check
@taxonomy-kb explain_concept concept_id="us-gaap:Assets"
```