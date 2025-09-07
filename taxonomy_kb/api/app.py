"""FastAPI application for taxonomy knowledge base."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi
import time
import traceback
from contextlib import asynccontextmanager
from typing import Optional

from .routes import (
    concepts_router, search_router, relationships_router,
    calculations_router, hierarchies_router, query_router,
    system_router, initialize_api_components
)
from .version_routes import version_controller
from .models import ErrorResponse
from ..core.search_engine import SearchEngine
from ..core.query_engine import QueryEngine
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..storage.cache_manager import CacheCoordinator
from ..core.semantic_indexer import SemanticIndexer
from ..core.query_parser import QueryParser
from ..core.version_integration import TaxonomyVersionController
from ..core.logging_config import setup_logging, get_logger

# Global instances
app_components = {
    'search_engine': None,
    'query_engine': None,
    'database': None,
    'cache_coordinator': None,
    'version_controller': None
}

logger = get_logger('api.app')


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Taxonomy Knowledge Base API")
    
    try:
        # Initialize components
        await initialize_components()
        logger.info("API components initialized successfully")
        yield
    except Exception as e:
        logger.error(f"Failed to initialize API components: {e}")
        raise
    finally:
        # Shutdown
        logger.info("Shutting down Taxonomy Knowledge Base API")
        await cleanup_components()


async def initialize_components():
    """Initialize API components."""
    try:
        # Initialize database
        database = KnowledgeGraphDB("taxonomy.db")
        
        # Initialize cache coordinator
        cache_coordinator = CacheCoordinator()
        
        # Initialize search components
        indexer = SemanticIndexer()
        parser = QueryParser()
        
        # Initialize engines
        search_engine = SearchEngine(indexer, parser)
        query_engine = QueryEngine(database, indexer, parser)
        
        # Initialize version controller
        version_controller_instance = TaxonomyVersionController(
            storage_path="versions",
            knowledge_graph_db=database
        )
        
        # Initialize export manager
        from ..core.export_manager import ExportManager
        export_manager_instance = ExportManager(database, "exports")
        
        # Store in global components
        app_components['database'] = database
        app_components['cache_coordinator'] = cache_coordinator
        app_components['search_engine'] = search_engine
        app_components['query_engine'] = query_engine
        app_components['version_controller'] = version_controller_instance
        app_components['export_manager'] = export_manager_instance
        
        # Initialize API routes with components
        initialize_api_components(
            search_engine,
            query_engine,
            database,
            cache_coordinator
        )
        
        # Initialize version routes
        import taxonomy_kb.api.version_routes as version_routes_module
        version_routes_module.version_controller = version_controller_instance
        
        # Initialize export routes
        import taxonomy_kb.api.export_routes as export_routes_module
        export_routes_module.export_manager = export_manager_instance
        
        logger.info("All components initialized successfully")
        
    except Exception as e:
        logger.error(f"Component initialization failed: {e}")
        raise


async def cleanup_components():
    """Cleanup API components."""
    try:
        if app_components['database']:
            app_components['database'].close()
        
        if app_components['cache_coordinator']:
            app_components['cache_coordinator'].clear_all_caches()
        
        logger.info("Components cleaned up successfully")
        
    except Exception as e:
        logger.error(f"Component cleanup failed: {e}")


# Create FastAPI app
app = FastAPI(
    title="Taxonomy Knowledge Base API",
    description="""
    A comprehensive API for querying GAAP and SRT taxonomy concepts, relationships, and hierarchies.
    
    This API provides:
    - **Concept Search**: Natural language search for financial concepts
    - **Relationship Queries**: Explore relationships between concepts
    - **Hierarchy Navigation**: Navigate concept hierarchies
    - **Calculation Validation**: Validate calculation relationships
    - **Complex Queries**: Execute complex natural language queries
    - **Batch Operations**: Process multiple requests efficiently
    
    Designed specifically for Large Language Model Agents to access structured financial taxonomy data.
    """,
    version="0.1.0",
    contact={
        "name": "Taxonomy KB Team",
        "email": "support@taxonomy-kb.com",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)


# Custom middleware for request logging and timing
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log requests and add timing information."""
    start_time = time.time()
    
    # Log request
    logger.info(f"{request.method} {request.url.path} - {request.client.host if request.client else 'unknown'}")
    
    try:
        response = await call_next(request)
        
        # Calculate processing time
        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = str(process_time)
        
        # Log response
        logger.info(f"{request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s")
        
        return response
        
    except Exception as e:
        process_time = time.time() - start_time
        logger.error(f"{request.method} {request.url.path} - ERROR - {process_time:.3f}s - {str(e)}")
        raise


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            error_code=f"HTTP_{exc.status_code}"
        ).dict()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions."""
    logger.error(f"Unhandled exception: {str(exc)}\n{traceback.format_exc()}")
    
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="Internal server error",
            detail=str(exc) if app.debug else "An unexpected error occurred",
            error_code="INTERNAL_ERROR"
        ).dict()
    )


# Include routers
app.include_router(concepts_router, prefix="/api/v1")
app.include_router(search_router, prefix="/api/v1")
app.include_router(relationships_router, prefix="/api/v1")
app.include_router(calculations_router, prefix="/api/v1")
app.include_router(hierarchies_router, prefix="/api/v1")
app.include_router(query_router, prefix="/api/v1")
app.include_router(system_router, prefix="/api/v1")

# Import and include agent router
from .agent_interface import agent_router
app.include_router(agent_router, prefix="/api/v1")

# Import and include version management router
from .version_routes import version_router
app.include_router(version_router, prefix="/api/v1")

# Import and include export router
from .export_routes import export_router
app.include_router(export_router, prefix="/api/v1")

# Import and include monitoring router
from .monitoring_routes import router as monitoring_router
app.include_router(monitoring_router, prefix="/api/v1")


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Taxonomy Knowledge Base API",
        "version": "0.1.0",
        "description": "API for querying GAAP and SRT taxonomy data",
        "docs_url": "/docs",
        "openapi_url": "/openapi.json",
        "health_url": "/api/v1/system/health"
    }


# Custom OpenAPI schema
def custom_openapi():
    """Generate custom OpenAPI schema."""
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="Taxonomy Knowledge Base API",
        version="0.1.0",
        description=app.description,
        routes=app.routes,
    )
    
    # Add custom schema information
    openapi_schema["info"]["x-logo"] = {
        "url": "https://taxonomy-kb.com/logo.png"
    }
    
    # Add server information
    openapi_schema["servers"] = [
        {
            "url": "http://localhost:8000",
            "description": "Development server"
        },
        {
            "url": "https://api.taxonomy-kb.com",
            "description": "Production server"
        }
    ]
    
    # Add security schemes for future authentication
    openapi_schema["components"]["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key"
        },
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT"
        }
    }
    
    # Add tags
    openapi_schema["tags"] = [
        {
            "name": "concepts",
            "description": "Operations with taxonomy concepts"
        },
        {
            "name": "search",
            "description": "Search and discovery operations"
        },
        {
            "name": "relationships",
            "description": "Concept relationship operations"
        },
        {
            "name": "calculations",
            "description": "Calculation rule operations"
        },
        {
            "name": "hierarchies",
            "description": "Hierarchy navigation operations"
        },
        {
            "name": "query",
            "description": "Complex query operations"
        },
        {
            "name": "system",
            "description": "System management operations"
        },
        {
            "name": "versions",
            "description": "Version management operations"
        }
    ]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# Custom docs
@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """Custom Swagger UI with additional features."""
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Interactive API Documentation",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
        swagger_ui_parameters={
            "deepLinking": True,
            "displayRequestDuration": True,
            "docExpansion": "none",
            "operationsSorter": "alpha",
            "filter": True,
            "showExtensions": True,
            "showCommonExtensions": True,
            "tryItOutEnabled": True
        }
    )


# Health check endpoint (also available at root level)
@app.get("/health")
async def health():
    """Simple health check."""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "version": "0.1.0"
    }


# Metrics endpoint for monitoring
@app.get("/metrics")
async def metrics():
    """Basic metrics endpoint."""
    try:
        if not app_components['database'] or not app_components['cache_coordinator']:
            return {"error": "Components not initialized"}
        
        db_stats = app_components['database'].get_statistics()
        cache_stats = app_components['cache_coordinator'].get_all_statistics()
        
        return {
            "database": {
                "total_concepts": db_stats.get('total_concepts', 0),
                "total_relationships": db_stats.get('total_relationships', 0),
                "total_calculation_rules": db_stats.get('total_calculation_rules', 0)
            },
            "cache": {
                "hit_rate": cache_stats.get('totals', {}).get('overall_hit_rate', 0),
                "total_size": cache_stats.get('totals', {}).get('total_size', 0),
                "memory_usage_mb": cache_stats.get('totals', {}).get('total_memory_usage_mb', 0)
            }
        }
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        return {"error": str(e)}


# Development utilities
if __name__ == "__main__":
    import uvicorn
    
    # Setup logging for development
    setup_logging("DEBUG", "api.log")
    
    # Run the application
    uvicorn.run(
        "taxonomy_kb.api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
        access_log=True
    )