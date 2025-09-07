"""Basic test to verify server setup."""

import asyncio
import json
from taxonomy_mcp.client import TaxonomyAPIClient
from taxonomy_mcp.config import config

async def test_basic_setup():
    """Test basic setup and configuration."""
    print(f"Server name: {config.server_name}")
    print(f"API URL: {config.api_base_url}")
    print(f"Timeout: {config.api_timeout}")
    
    # Test client creation
    client = TaxonomyAPIClient()
    print(f"Client created with base URL: {client.base_url}")
    
    # Test health check (if API is available)
    try:
        async with client:
            health = await client.health_check()
            print(f"API Health: {json.dumps(health, indent=2)}")
    except Exception as e:
        print(f"API not available (expected in development): {e}")

if __name__ == "__main__":
    asyncio.run(test_basic_setup())