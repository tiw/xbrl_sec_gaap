#!/usr/bin/env python3
"""
Test script for improved search functionality
"""

import sys
import os
import asyncio
import json

# Add project paths
sys.path.insert(0, '/Users/tingwang/work/xbrl_sec_gaap')
sys.path.insert(0, '/Users/tingwang/work/xbrl_sec_gaap/fastmcp-taxonomy-wrapper')

from taxonomy_mcp.direct_client import DirectTaxonomyClient

async def test_simple_search():
    """Test basic search functionality."""
    print('🔧 Testing Basic Search Functionality')
    print('=' * 40)
    
    client = DirectTaxonomyClient()
    
    # Test simple queries first
    simple_queries = ['revenue', 'assets', 'liabilities', 'equity']
    
    for query in simple_queries:
        print(f'\n📝 Query: "{query}"')
        try:
            result = await client.search_concepts(query, limit=3)
            print(f'✅ Results: {len(result["results"])}')
            if result['results']:
                for i, r in enumerate(result['results'][:2]):
                    print(f'   {i+1}. {r["name"]} (Score: {r["score"]:.2f})')
        except Exception as e:
            print(f'❌ Error: {e}')
    
    print('\n' + '=' * 40)
    print('✅ Basic search test completed!')

async def test_complex_queries():
    """Test more complex queries."""
    print('\n🚀 Testing Complex Query Processing')
    print('=' * 40)
    
    client = DirectTaxonomyClient()
    
    # Test keyword extraction
    test_cases = [
        'revenue definition',
        'what is revenue',
        'explain assets',
        'define liabilities'
    ]
    
    for query in test_cases:
        print(f'\n📝 Processing: "{query}"')
        try:
            # Test keyword extraction
            keywords = client._extract_keywords(query.lower())
            print(f'🔑 Keywords: {keywords}')
            
            # Test intent classification
            intent = client._classify_query_intent(query.lower())
            print(f'🎯 Intent: {intent}')
            
            # Test search with first keyword
            if keywords:
                search_result = await client.search_concepts(keywords[0], limit=2)
                print(f'🔍 Search for "{keywords[0]}": {len(search_result["results"])} results')
                
        except Exception as e:
            print(f'❌ Error: {e}')
    
    print('\n' + '=' * 40)
    print('✅ Complex query test completed!')

if __name__ == "__main__":
    print('🧪 Testing Improved Search Algorithm')
    print('=' * 50)
    
    # Run basic tests first
    try:
        asyncio.run(test_simple_search())
        asyncio.run(test_complex_queries())
        print('\n🎉 All tests completed successfully!')
    except Exception as e:
        print(f'\n❌ Test failed: {e}')
        import traceback
        traceback.print_exc()