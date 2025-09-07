"""
API routes for system monitoring and performance management.
"""

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict, List, Optional, Any
from datetime import datetime
import tempfile
import os

from ..core.performance_monitor import performance_monitor
from ..core.health_checker import health_checker, HealthStatus
from ..core.load_balancer import load_balancer
from ..core.performance_analyzer import performance_analyzer
from ..storage.cache_manager import CacheCoordinator

router = APIRouter(prefix="/monitoring", tags=["monitoring"])

# Initialize cache coordinator
cache_coordinator = CacheCoordinator()


@router.get("/health")
async def get_health_status():
    """Get overall system health status."""
    try:
        health_report = health_checker.get_health_report()
        return JSONResponse(content=health_report)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get health status: {str(e)}")


@router.get("/health/detailed")
async def get_detailed_health():
    """Get detailed health information including individual check results."""
    try:
        # Run all health checks
        check_results = health_checker.run_all_checks()
        overall_status = health_checker.get_overall_health()
        
        return {
            "overall_status": overall_status.value,
            "timestamp": datetime.now().isoformat(),
            "individual_checks": {
                name: {
                    "status": result.status.value,
                    "message": result.message,
                    "response_time_ms": result.response_time_ms,
                    "metadata": result.metadata or {}
                }
                for name, result in check_results.items()
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get detailed health: {str(e)}")


@router.get("/performance/stats")
async def get_performance_stats(
    time_window_minutes: int = Query(60, ge=1, le=1440, description="Time window in minutes")
):
    """Get performance statistics for the specified time window."""
    try:
        stats = performance_monitor.get_performance_stats(time_window_minutes)
        return {
            "time_window_minutes": time_window_minutes,
            "stats": {
                "total_queries": stats.total_queries,
                "avg_response_time_ms": stats.avg_response_time_ms,
                "p95_response_time_ms": stats.p95_response_time_ms,
                "p99_response_time_ms": stats.p99_response_time_ms,
                "cache_hit_rate": stats.cache_hit_rate,
                "error_rate": stats.error_rate,
                "queries_per_second": stats.queries_per_second,
                "peak_memory_mb": stats.peak_memory_mb,
                "peak_cpu_percent": stats.peak_cpu_percent
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get performance stats: {str(e)}")


@router.get("/performance/query-types")
async def get_query_type_performance(
    query_type: str = Query(..., description="Query type to analyze"),
    time_window_minutes: int = Query(60, ge=1, le=1440, description="Time window in minutes")
):
    """Get performance statistics for a specific query type."""
    try:
        stats = performance_monitor.get_query_type_stats(query_type, time_window_minutes)
        
        if not stats:
            return {
                "query_type": query_type,
                "time_window_minutes": time_window_minutes,
                "message": "No data found for the specified query type and time window"
            }
            
        return {
            "query_type": query_type,
            "time_window_minutes": time_window_minutes,
            "stats": stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get query type performance: {str(e)}")


@router.get("/performance/slow-queries")
async def get_slow_queries(
    limit: int = Query(10, ge=1, le=100, description="Maximum number of slow queries to return"),
    time_window_minutes: int = Query(60, ge=1, le=1440, description="Time window in minutes")
):
    """Get the slowest queries within the specified time window."""
    try:
        slow_queries = performance_monitor.get_slow_queries(limit, time_window_minutes)
        
        return {
            "time_window_minutes": time_window_minutes,
            "limit": limit,
            "slow_queries": [
                {
                    "query_id": query.query_id,
                    "query_type": query.query_type,
                    "duration_ms": query.duration_ms,
                    "start_time": query.start_time.isoformat(),
                    "memory_usage_mb": query.memory_usage_mb,
                    "cache_hit": query.cache_hit,
                    "result_count": query.result_count,
                    "error": query.error
                }
                for query in slow_queries
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get slow queries: {str(e)}")


@router.get("/system/status")
async def get_system_status():
    """Get current system status and resource usage."""
    try:
        status = performance_monitor.get_current_system_status()
        return status
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get system status: {str(e)}")


@router.get("/cache/stats")
async def get_cache_statistics():
    """Get cache statistics from all cache instances."""
    try:
        stats = cache_coordinator.get_all_statistics()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get cache statistics: {str(e)}")


@router.post("/cache/cleanup")
async def cleanup_cache():
    """Clean up expired entries from all caches."""
    try:
        results = cache_coordinator.cleanup_all_expired()
        return {
            "message": "Cache cleanup completed",
            "expired_entries_removed": results,
            "total_removed": sum(results.values())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to cleanup cache: {str(e)}")


@router.post("/cache/clear")
async def clear_all_caches():
    """Clear all cache entries (use with caution)."""
    try:
        cache_coordinator.clear_all_caches()
        return {"message": "All caches cleared successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear caches: {str(e)}")


@router.get("/cache/recommendations")
async def get_cache_recommendations():
    """Get cache optimization recommendations."""
    try:
        recommendations = []
        
        # Get recommendations from each cache
        for cache_name, cache in cache_coordinator.caches.items():
            if hasattr(cache, 'get_cache_recommendations'):
                cache_recs = cache.get_cache_recommendations()
                for rec in cache_recs:
                    recommendations.append(f"{cache_name.title()} Cache: {rec}")
                    
        return {
            "recommendations": recommendations,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get cache recommendations: {str(e)}")


@router.get("/load-balancer/stats")
async def get_load_balancer_stats():
    """Get load balancer statistics."""
    try:
        worker_stats = load_balancer.get_worker_stats()
        lb_stats = load_balancer.get_load_balancer_stats()
        
        return {
            "load_balancer": lb_stats,
            "workers": worker_stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get load balancer stats: {str(e)}")


@router.post("/load-balancer/add-worker")
async def add_worker(
    worker_id: str,
    weight: int = 1,
    max_connections: int = 100
):
    """Add a new worker to the load balancer."""
    try:
        load_balancer.add_worker(worker_id, weight, max_connections)
        return {
            "message": f"Worker {worker_id} added successfully",
            "worker_id": worker_id,
            "weight": weight,
            "max_connections": max_connections
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add worker: {str(e)}")


@router.delete("/load-balancer/remove-worker/{worker_id}")
async def remove_worker(worker_id: str):
    """Remove a worker from the load balancer."""
    try:
        load_balancer.remove_worker(worker_id)
        return {"message": f"Worker {worker_id} removed successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to remove worker: {str(e)}")


@router.get("/analysis/bottlenecks")
async def analyze_bottlenecks(
    time_window_minutes: int = Query(60, ge=1, le=1440, description="Time window in minutes")
):
    """Analyze system bottlenecks."""
    try:
        bottlenecks = performance_analyzer.analyze_bottlenecks(time_window_minutes)
        
        return {
            "time_window_minutes": time_window_minutes,
            "bottlenecks": [
                {
                    "component": b.component,
                    "severity": b.severity,
                    "description": b.description,
                    "impact_score": b.impact_score,
                    "recommendations": b.recommendations,
                    "metrics": b.metrics
                }
                for b in bottlenecks
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to analyze bottlenecks: {str(e)}")


@router.get("/analysis/summary")
async def get_performance_summary(
    time_window_minutes: int = Query(60, ge=1, le=1440, description="Time window in minutes")
):
    """Get comprehensive performance summary."""
    try:
        summary = performance_analyzer.get_performance_summary(time_window_minutes)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get performance summary: {str(e)}")


@router.get("/analysis/recommendations")
async def get_optimization_recommendations():
    """Get optimization recommendations based on performance analysis."""
    try:
        recommendations = performance_analyzer.get_optimization_recommendations()
        return {
            "recommendations": recommendations,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get recommendations: {str(e)}")


@router.post("/analysis/export-report")
async def export_performance_report(
    background_tasks: BackgroundTasks,
    time_window_minutes: int = Query(60, ge=1, le=1440, description="Time window in minutes")
):
    """Export detailed performance report."""
    try:
        # Create temporary file
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
        temp_file.close()
        
        # Export report
        performance_analyzer.export_performance_report(temp_file.name, time_window_minutes)
        
        # Read the file content
        with open(temp_file.name, 'r') as f:
            report_content = f.read()
            
        # Schedule cleanup
        background_tasks.add_task(os.unlink, temp_file.name)
        
        return JSONResponse(
            content={"report": report_content},
            headers={"Content-Type": "application/json"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export performance report: {str(e)}")


@router.post("/monitoring/start")
async def start_monitoring():
    """Start system monitoring services."""
    try:
        performance_monitor.start_monitoring()
        health_checker.start_monitoring()
        load_balancer.start_health_monitoring()
        cache_coordinator.query_cache.start_background_cleanup()
        
        return {"message": "Monitoring services started successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start monitoring: {str(e)}")


@router.post("/monitoring/stop")
async def stop_monitoring():
    """Stop system monitoring services."""
    try:
        performance_monitor.stop_monitoring()
        health_checker.stop_monitoring()
        load_balancer.stop_health_monitoring()
        cache_coordinator.query_cache.stop_background_cleanup()
        
        return {"message": "Monitoring services stopped successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to stop monitoring: {str(e)}")


@router.get("/metrics/prometheus")
async def get_prometheus_metrics():
    """Get metrics in Prometheus format for external monitoring systems."""
    try:
        stats = performance_monitor.get_performance_stats(60)
        system_status = performance_monitor.get_current_system_status()
        cache_stats = cache_coordinator.get_all_statistics()
        
        metrics = []
        
        # Performance metrics
        metrics.append(f"taxonomy_kb_queries_total {stats.total_queries}")
        metrics.append(f"taxonomy_kb_avg_response_time_ms {stats.avg_response_time_ms}")
        metrics.append(f"taxonomy_kb_p95_response_time_ms {stats.p95_response_time_ms}")
        metrics.append(f"taxonomy_kb_cache_hit_rate {stats.cache_hit_rate}")
        metrics.append(f"taxonomy_kb_error_rate {stats.error_rate}")
        metrics.append(f"taxonomy_kb_queries_per_second {stats.queries_per_second}")
        
        # System metrics
        if system_status.get('status') != 'no_data':
            metrics.append(f"taxonomy_kb_cpu_usage_percent {system_status.get('cpu_usage_percent', 0)}")
            metrics.append(f"taxonomy_kb_memory_usage_mb {system_status.get('memory_usage_mb', 0)}")
            metrics.append(f"taxonomy_kb_active_queries {system_status.get('active_queries', 0)}")
        
        # Cache metrics
        if 'totals' in cache_stats:
            totals = cache_stats['totals']
            metrics.append(f"taxonomy_kb_cache_total_size {totals['total_size']}")
            metrics.append(f"taxonomy_kb_cache_total_hits {totals['total_hits']}")
            metrics.append(f"taxonomy_kb_cache_total_misses {totals['total_misses']}")
            metrics.append(f"taxonomy_kb_cache_memory_usage_mb {totals['total_memory_usage_mb']}")
        
        return "\n".join(metrics)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get Prometheus metrics: {str(e)}")