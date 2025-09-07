"""Demo script for FastMCP Taxonomy wrapper."""

import asyncio
import json
import os
from taxonomy_mcp.config import config


async def demo_server_tools():
    """Demonstrate all MCP tools with mock data."""
    
    print("=" * 60)
    print("FastMCP Taxonomy Wrapper Demo")
    print("=" * 60)
    
    print(f"\nServer Configuration:")
    print(f"  Name: {config.server_name}")
    print(f"  API URL: {config.api_base_url}")
    print(f"  Timeout: {config.api_timeout}s")
    print(f"  Log Level: {config.log_level}")
    
    print(f"\nAvailable MCP Tools:")
    tools = [
        ("search_concepts", "Search for financial concepts using natural language"),
        ("get_concept_details", "Get comprehensive information about a specific concept"),
        ("query_relationships", "Query relationships for a specific concept"),
        ("validate_calculation", "Validate calculation relationships between concepts"),
        ("explain_concept", "Get natural language explanation of a concept"),
        ("natural_language_query", "Execute complex natural language queries"),
        ("health_check", "Check the health status of the MCP server and API")
    ]
    
    for i, (name, description) in enumerate(tools, 1):
        print(f"  {i}. {name}")
        print(f"     {description}")
    
    print(f"\nExample Tool Calls:")
    
    # Example 1: Search concepts
    print(f"\n1. Search Concepts:")
    print(f"   Tool: search_concepts")
    print(f"   Parameters: {{\"query\": \"total assets\", \"limit\": 5}}")
    print(f"   Expected: List of asset-related concepts with scores")
    
    # Example 2: Get concept details
    print(f"\n2. Get Concept Details:")
    print(f"   Tool: get_concept_details")
    print(f"   Parameters: {{\"concept_id\": \"gaap:Assets\", \"include_related\": true}}")
    print(f"   Expected: Detailed information about the Assets concept")
    
    # Example 3: Query relationships
    print(f"\n3. Query Relationships:")
    print(f"   Tool: query_relationships")
    print(f"   Parameters: {{\"concept_id\": \"gaap:Assets\"}}")
    print(f"   Expected: List of relationships for the Assets concept")
    
    # Example 4: Validate calculation
    print(f"\n4. Validate Calculation:")
    print(f"   Tool: validate_calculation")
    print(f"   Parameters: {{\"parent_concept\": \"gaap:Assets\", \"child_concepts\": \"gaap:CurrentAssets,gaap:NoncurrentAssets\"}}")
    print(f"   Expected: Validation result for the calculation relationship")
    
    # Example 5: Explain concept
    print(f"\n5. Explain Concept:")
    print(f"   Tool: explain_concept")
    print(f"   Parameters: {{\"concept_id\": \"gaap:Assets\"}}")
    print(f"   Expected: Human-readable explanation of the Assets concept")
    
    # Example 6: Natural language query
    print(f"\n6. Natural Language Query:")
    print(f"   Tool: natural_language_query")
    print(f"   Parameters: {{\"query\": \"What are the components of total assets?\", \"max_results\": 10}}")
    print(f"   Expected: Comprehensive answer with concepts, relationships, and explanations")
    
    # Example 7: Health check
    print(f"\n7. Health Check:")
    print(f"   Tool: health_check")
    print(f"   Parameters: {{}}")
    print(f"   Expected: System health status and configuration information")
    
    print(f"\nTo run the server:")
    print(f"  fastmcp run server.py")
    
    print(f"\nTo test with a client:")
    print(f"  python examples/usage_examples.py")
    
    print(f"\nMCP Client Configuration:")
    print(f"  Add to your MCP client config:")
    print(f"  {{")
    print(f"    \"mcpServers\": {{")
    print(f"      \"taxonomy-kb\": {{")
    print(f"        \"command\": \"fastmcp\",")
    print(f"        \"args\": [\"run\", \"server.py\"],")
    print(f"        \"cwd\": \"{os.getcwd()}\",")
    print(f"        \"env\": {{")
    print(f"          \"TAXONOMY_API_URL\": \"{config.api_base_url}\"")
    print(f"        }}")
    print(f"      }}")
    print(f"    }}")
    print(f"  }}")
    
    print(f"\n" + "=" * 60)
    print("Demo completed! Ready to use the FastMCP Taxonomy wrapper.")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(demo_server_tools())