#!/usr/bin/env python3
"""
Simple test script to verify MCP server functionality.
"""

import sys
import os
import asyncio
import json

# Add project paths
sys.path.insert(0, '/Users/tingwang/work/xbrl_sec_gaap')
sys.path.insert(0, '/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper')

from taxonomy_mcp.direct_client import DirectTaxonomyClient

async def test_mcp_functionality():
    """Test all MCP tool functionality."""
    print("🧪 Testing MCP Server Functionality")
    print("=" * 50)
    
    client = DirectTaxonomyClient()
    
    # Test 1: Health Check (simulating MCP tool call)
    print("\n1️⃣  Testing health_check tool...")
    try:
        health_result = await client.health_check()
        health_json = json.dumps(health_result, indent=2)
        print("✅ Health check successful")
        print(f"   Status: {health_result.get('status', 'unknown')}")
        if health_result.get('status') == 'healthy':
            db_info = health_result.get('database', {})
            print(f"   Database: {db_info.get('concept_count', 0)} concepts")
    except Exception as e:
        print(f"❌ Health check failed: {e}")
    
    # Test 2: Search Concepts (simulating MCP tool call)
    print("\n2️⃣  Testing search_concepts tool...")
    try:
        search_result = await client.search_concepts("revenue", limit=3)
        print("✅ Search successful")
        print(f"   Query: 'revenue'")
        print(f"   Results: {len(search_result.get('results', []))} found")
        if search_result.get('results'):
            top_result = search_result['results'][0]
            print(f"   Top: {top_result.get('name', 'N/A')} ({top_result.get('id', 'N/A')})")
    except Exception as e:
        print(f"❌ Search failed: {e}")
    
    # Test 3: Get Concept Details (simulating MCP tool call)
    print("\n3️⃣  Testing get_concept_details tool...")
    try:
        # First get a concept ID from search
        search_result = await client.search_concepts("assets", limit=1)
        if search_result.get('results'):
            concept_id = search_result['results'][0].get('id')
            details = await client.get_concept_details(concept_id, include_related=True)
            print("✅ Concept details successful")
            print(f"   Concept: {details.get('concept', {}).get('name', 'N/A')}")
            print(f"   Type: {details.get('concept', {}).get('data_type', 'N/A')}")
            print(f"   Related: {len(details.get('related_concepts', []))} concepts")
        else:
            print("⚠️  No concepts found to test details")
    except Exception as e:
        print(f"❌ Concept details failed: {e}")
    
    # Test 4: Natural Language Query (simulating MCP tool call)
    print("\n4️⃣  Testing natural_language_query tool...")
    try:
        nlq_result = await client.natural_language_query("what is revenue?", max_results=3)
        print("✅ Natural language query successful")
        print(f"   Query: '{nlq_result.get('query', 'N/A')}'")
        print(f"   Answer: {nlq_result.get('answer', 'N/A')}")
        print(f"   Confidence: {nlq_result.get('confidence', 0):.2f}")
        print(f"   Concepts: {len(nlq_result.get('concepts', []))}")
    except Exception as e:
        print(f"❌ Natural language query failed: {e}")
    
    # Test 5: Query Relationships (simulating MCP tool call)
    print("\n5️⃣  Testing query_relationships tool...")
    try:
        # Get a concept first
        search_result = await client.search_concepts("assets", limit=1)
        if search_result.get('results'):
            concept_id = search_result['results'][0].get('id')
            relationships = await client.query_relationships(concept_id)
            print("✅ Relationship query successful")
            print(f"   Concept: {concept_id}")
            print(f"   Relationships: {len(relationships.get('relationships', []))}")
        else:
            print("⚠️  No concepts found to test relationships")
    except Exception as e:
        print(f"❌ Relationship query failed: {e}")
    
    # Test 6: Explain Concept (simulating MCP tool call)
    print("\n6️⃣  Testing explain_concept tool...")
    try:
        search_result = await client.search_concepts("liabilities", limit=1)
        if search_result.get('results'):
            concept_id = search_result['results'][0].get('id')
            explanation = await client.explain_concept(concept_id)
            print("✅ Concept explanation successful")
            print(f"   Concept: {explanation.get('concept_id', 'N/A')}")
            print(f"   Facts: {len(explanation.get('key_facts', []))}")
        else:
            print("⚠️  No concepts found to test explanation")
    except Exception as e:
        print(f"❌ Concept explanation failed: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 MCP Server Test Complete!")
    print("\n📋 Available Tools:")
    print("   • health_check() - No parameters required")
    print("   • search_concepts(query, limit) - Search financial concepts")
    print("   • get_concept_details(concept_id, include_related, include_hierarchy, include_calculations)")
    print("   • query_relationships(concept_id, relationship_type)")
    print("   • validate_calculation(parent_concept, child_concepts)")
    print("   • explain_concept(concept_id)")
    print("   • natural_language_query(query, max_results, include_explanations)")

if __name__ == "__main__":
    asyncio.run(test_mcp_functionality())