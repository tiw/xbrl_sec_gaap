"""Usage examples for the FastMCP Taxonomy wrapper."""

import asyncio
import json
from fastmcp import Client


async def example_usage():
    """Demonstrate how to use the MCP tools."""
    
    # Connect to the MCP server
    async with Client("server.py") as client:
        
        print("=== Available Tools ===")
        tools = await client.list_tools()
        for tool in tools:
            print(f"- {tool.name}: {tool.description}")
        
        print("\n=== Example 1: Search for concepts ===")
        try:
            result = await client.call_tool("search_concepts", {
                "query": "total revenue",
                "limit": 5
            })
            print(f"Search result: {result.text}")
        except Exception as e:
            print(f"Search failed: {e}")
        
        print("\n=== Example 2: Get concept details ===")
        try:
            result = await client.call_tool("get_concept_details", {
                "concept_id": "gaap:Assets",
                "include_related": True
            })
            print(f"Concept details: {result.text}")
        except Exception as e:
            print(f"Concept details failed: {e}")
        
        print("\n=== Example 3: Query relationships ===")
        try:
            result = await client.call_tool("query_relationships", {
                "concept_id": "gaap:Assets"
            })
            print(f"Relationships: {result.text}")
        except Exception as e:
            print(f"Relationships query failed: {e}")
        
        print("\n=== Example 4: Validate calculation ===")
        try:
            result = await client.call_tool("validate_calculation", {
                "parent_concept": "gaap:Assets",
                "child_concepts": "gaap:CurrentAssets,gaap:NoncurrentAssets"
            })
            print(f"Validation result: {result.text}")
        except Exception as e:
            print(f"Validation failed: {e}")
        
        print("\n=== Example 5: Explain concept ===")
        try:
            result = await client.call_tool("explain_concept", {
                "concept_id": "gaap:Assets"
            })
            print(f"Explanation: {result.text}")
        except Exception as e:
            print(f"Explanation failed: {e}")
        
        print("\n=== Example 6: Natural language query ===")
        try:
            result = await client.call_tool("natural_language_query", {
                "query": "What are the main components of a balance sheet?",
                "max_results": 5
            })
            print(f"Query result: {result.text}")
        except Exception as e:
            print(f"Natural language query failed: {e}")


if __name__ == "__main__":
    asyncio.run(example_usage())