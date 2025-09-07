#!/usr/bin/env python3
"""Safely start the API server on an available port."""

import sys
import socket
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def find_free_port(start_port=8000, max_attempts=10):
    """Find a free port starting from start_port."""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return port
        except OSError:
            continue
    return None

def main():
    try:
        import uvicorn
        from taxonomy_kb.api.app import app
        from taxonomy_kb.core.logging_config import setup_logging
        
        print("🔍 Finding available port...")
        port = find_free_port(8000, 10)
        
        if port is None:
            print("❌ No available ports found in range 8000-8009")
            sys.exit(1)
        
        print(f"✅ Found available port: {port}")
        print("🚀 Starting Taxonomy Knowledge Base API Server")
        print("=" * 60)
        
        # Setup logging
        setup_logging("INFO", "api.log")
        
        print("📋 Server Configuration:")
        print(f"  - Host: 0.0.0.0")
        print(f"  - Port: {port}")
        print(f"  - Reload: True (development mode)")
        print(f"  - Log Level: info")
        
        print(f"\n🌐 Available Endpoints:")
        print(f"  - API Documentation: http://localhost:{port}/docs")
        print(f"  - Interactive API Docs: http://localhost:{port}/api/v1/system/docs/interactive")
        print(f"  - Agent Guide: http://localhost:{port}/api/v1/system/docs/agent-guide")
        print(f"  - Health Check: http://localhost:{port}/api/v1/system/health")
        print(f"  - OpenAPI Schema: http://localhost:{port}/openapi.json")
        
        print(f"\n🔧 Agent Interface Endpoints:")
        print(f"  - Simple Search: http://localhost:{port}/api/v1/agent/search/simple")
        print(f"  - Natural Language Query: http://localhost:{port}/api/v1/agent/query")
        print(f"  - Concept Lookup: http://localhost:{port}/api/v1/agent/concept/{{concept_id}}")
        print(f"  - Calculation Validation: http://localhost:{port}/api/v1/agent/validate/calculation")
        
        print(f"\n📦 Batch Operations:")
        print(f"  - Batch Concepts: http://localhost:{port}/api/v1/concepts/batch")
        print(f"  - Batch Search: http://localhost:{port}/api/v1/search/batch")
        print(f"  - Batch Query: http://localhost:{port}/api/v1/query/batch")
        
        print(f"\n⚠️  Note: This is a development server with mock data.")
        print(f"   For production use, configure with real database and components.")
        
        print(f"\n🎯 Press Ctrl+C to stop the server")
        print("=" * 60)
        
        # Start the server
        uvicorn.run(
            "taxonomy_kb.api.app:app",
            host="0.0.0.0",
            port=port,
            reload=True,
            log_level="info",
            access_log=True
        )
        
    except KeyboardInterrupt:
        print(f"\n\n🛑 Server stopped by user")
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print(f"💡 Make sure all dependencies are installed:")
        print(f"   pip install fastapi uvicorn")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Server startup failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()