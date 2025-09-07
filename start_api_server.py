#!/usr/bin/env python3
"""Start the Taxonomy Knowledge Base API server."""

import sys
import asyncio
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

try:
    import uvicorn
    from taxonomy_kb.api.app import app
    from taxonomy_kb.core.logging_config import setup_logging
    
    print("🚀 Starting Taxonomy Knowledge Base API Server")
    print("=" * 50)
    
    # Setup logging
    setup_logging("INFO", "api.log")
    
    print("📋 Server Configuration:")
    print(f"  - Host: 0.0.0.0")
    print(f"  - Port: 8003")
    print(f"  - Reload: True (development mode)")
    print(f"  - Log Level: info")
    
    print("\n🌐 Available Endpoints:")
    print(f"  - API Documentation: http://localhost:8003/docs")
    print(f"  - Interactive API Docs: http://localhost:8003/api/v1/system/docs/interactive")
    print(f"  - Agent Guide: http://localhost:8003/api/v1/system/docs/agent-guide")
    print(f"  - Health Check: http://localhost:8003/api/v1/system/health")
    print(f"  - OpenAPI Schema: http://localhost:8003/openapi.json")
    
    print("\n🔧 Agent Interface Endpoints:")
    print(f"  - Simple Search: http://localhost:8003/api/v1/agent/search/simple")
    print(f"  - Natural Language Query: http://localhost:8003/api/v1/agent/query")
    print(f"  - Concept Lookup: http://localhost:8003/api/v1/agent/concept/{{concept_id}}")
    print(f"  - Calculation Validation: http://localhost:8003/api/v1/agent/validate/calculation")
    
    print("\n📦 Batch Operations:")
    print(f"  - Batch Concepts: http://localhost:8003/api/v1/concepts/batch")
    print(f"  - Batch Search: http://localhost:8003/api/v1/search/batch")
    print(f"  - Batch Query: http://localhost:8003/api/v1/query/batch")
    
    print("\n⚠️  Note: This is a development server with mock data.")
    print("   For production use, configure with real database and components.")
    
    print("\n🎯 Press Ctrl+C to stop the server")
    print("=" * 50)
    
    # Start the server on port 8002 to avoid conflicts
    uvicorn.run(
        "taxonomy_kb.api.app:app",
        host="0.0.0.0",
        port=8003,
        reload=True,
        log_level="info",
        access_log=True
    )
    
except KeyboardInterrupt:
    print("\n\n🛑 Server stopped by user")
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("💡 Make sure all dependencies are installed:")
    print("   pip install fastapi uvicorn")
    sys.exit(1)
except Exception as e:
    print(f"❌ Server startup failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
