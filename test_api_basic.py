#!/usr/bin/env python3
"""Basic API functionality test."""

import sys
import json
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

try:
    from taxonomy_kb.api.app import app
    from taxonomy_kb.api.routes import initialize_api_components
    from taxonomy_kb.api.docs_generator import APIDocsGenerator
    from taxonomy_kb.models.base import Concept, PeriodType, BalanceType
    from unittest.mock import Mock
    
    print("✅ All imports successful")
    
    # Test 1: App creation
    print("\n🧪 Test 1: FastAPI app creation")
    print(f"App title: {app.title}")
    print(f"App version: {app.version}")
    print("✅ App created successfully")
    
    # Test 2: Mock components initialization
    print("\n🧪 Test 2: API components initialization")
    mock_search_engine = Mock()
    mock_query_engine = Mock()
    mock_database = Mock()
    mock_cache_coordinator = Mock()
    
    # Initialize with mocks
    initialize_api_components(
        mock_search_engine,
        mock_query_engine,
        mock_database,
        mock_cache_coordinator
    )
    print("✅ API components initialized with mocks")
    
    # Test 3: Documentation generator
    print("\n🧪 Test 3: Documentation generator")
    docs_generator = APIDocsGenerator()
    
    # Test agent guide generation
    agent_guide = docs_generator.generate_agent_guide()
    print(f"Agent guide length: {len(agent_guide)} characters")
    
    # Test curl examples generation
    curl_examples = docs_generator.generate_curl_examples()
    print(f"cURL examples length: {len(curl_examples)} characters")
    
    # Test Postman collection generation
    postman_collection = docs_generator.generate_postman_collection()
    print(f"Postman collection has {len(postman_collection['item'])} sections")
    
    print("✅ Documentation generator working")
    
    # Test 4: Interactive test page generation
    print("\n🧪 Test 4: Interactive test page generation")
    interactive_page = docs_generator.generate_interactive_test_page()
    print(f"Interactive page length: {len(interactive_page)} characters")
    
    # Save the interactive test page
    test_page_path = docs_generator.save_interactive_test_page("api_test_demo.html")
    print(f"✅ Interactive test page saved to: {test_page_path}")
    
    # Save curl examples
    curl_path = docs_generator.save_curl_examples("api_examples_demo.sh")
    print(f"✅ cURL examples saved to: {curl_path}")
    
    # Test 5: Model creation
    print("\n🧪 Test 5: Data model creation")
    concept = Concept(
        id='test:Asset',
        name='Test Asset',
        namespace='http://test.com/taxonomy',
        data_type='monetary',
        period_type=PeriodType.INSTANT,
        balance_type=BalanceType.DEBIT,
        taxonomy_source='TEST',
        labels={'standard': 'Test Asset'}
    )
    print(f"Created concept: {concept.id} - {concept.name}")
    print("✅ Data models working")
    
    # Test 6: OpenAPI schema generation
    print("\n🧪 Test 6: OpenAPI schema")
    openapi_schema = app.openapi()
    print(f"OpenAPI schema has {len(openapi_schema['paths'])} paths")
    print(f"Available tags: {[tag['name'] for tag in openapi_schema.get('tags', [])]}")
    print("✅ OpenAPI schema generated")
    
    print("\n🎉 All basic tests passed!")
    print("\n📋 Summary:")
    print("- ✅ FastAPI application created")
    print("- ✅ API routes and components initialized")
    print("- ✅ Documentation generator working")
    print("- ✅ Interactive test page generated")
    print("- ✅ Data models functional")
    print("- ✅ OpenAPI schema available")
    
    print(f"\n📄 Generated files:")
    print(f"- Interactive test page: api_test_demo.html")
    print(f"- cURL examples: api_examples_demo.sh")
    
    print(f"\n🌐 To test the API:")
    print(f"1. Start the server: python -m taxonomy_kb.api.app")
    print(f"2. Open browser to: http://localhost:8000/docs")
    print(f"3. Or use interactive test page: api_test_demo.html")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"❌ Test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)