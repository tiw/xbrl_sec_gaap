#!/usr/bin/env python3
"""
Demo script for the monitoring and performance optimization system.
"""

import time
import asyncio
import random
from typing import List

from taxonomy_kb.core.performance_monitor import performance_monitor
from taxonomy_kb.core.health_checker import health_checker, RecoveryAction, HealthCheckResult, HealthStatus
from taxonomy_kb.core.load_balancer import load_balancer, LoadBalancingStrategy
from taxonomy_kb.core.performance_analyzer import performance_analyzer
from taxonomy_kb.storage.cache_manager import CacheCoordinator


def simulate_queries():
    """Simulate various types of queries with different performance characteristics."""
    print("🔍 Simulating queries...")
    
    query_types = ["concept_search", "hierarchy_query", "calculation_query", "relationship_query"]
    
    for i in range(20):
        query_type = random.choice(query_types)
        query_id = f"demo_query_{i}"
        
        with performance_monitor.track_query(query_id, query_type) as metrics:
            # Simulate different query durations
            if query_type == "concept_search":
                time.sleep(random.uniform(0.01, 0.05))  # Fast queries
            elif query_type == "hierarchy_query":
                time.sleep(random.uniform(0.05, 0.15))  # Medium queries
            elif query_type == "calculation_query":
                time.sleep(random.uniform(0.1, 0.3))    # Slow queries
            else:
                time.sleep(random.uniform(0.02, 0.1))   # Variable queries
                
            # Simulate cache hits
            metrics.cache_hit = random.random() < 0.7  # 70% cache hit rate
            metrics.result_count = random.randint(1, 50)
            
            # Simulate occasional errors
            if random.random() < 0.05:  # 5% error rate
                raise Exception("Simulated query error")
                
        # Add some delay between queries
        time.sleep(random.uniform(0.001, 0.01))
        
    print(f"✅ Completed {20} simulated queries")


def setup_recovery_actions():
    """Set up example recovery actions."""
    print("🔧 Setting up recovery actions...")
    
    def high_memory_condition(result: HealthCheckResult) -> bool:
        return (result.name == "memory_usage" and 
                result.status == HealthStatus.WARNING and
                result.metadata and 
                result.metadata.get("process_memory_mb", 0) > 500)
    
    def memory_cleanup_action() -> bool:
        print("🧹 Executing memory cleanup recovery action")
        # Simulate memory cleanup
        cache_coordinator = CacheCoordinator()
        cleaned = cache_coordinator.cleanup_all_expired()
        print(f"   Cleaned up {sum(cleaned.values())} expired cache entries")
        return True
    
    memory_recovery = RecoveryAction(
        name="memory_cleanup",
        condition=high_memory_condition,
        action=memory_cleanup_action,
        max_attempts=3,
        cooldown_seconds=30
    )
    
    health_checker.register_recovery_action(memory_recovery)
    print("✅ Recovery actions configured")


def setup_load_balancer():
    """Set up load balancer with example workers."""
    print("⚖️ Setting up load balancer...")
    
    # Add some example workers
    load_balancer.add_worker("worker_1", weight=2, max_connections=50)
    load_balancer.add_worker("worker_2", weight=1, max_connections=30)
    load_balancer.add_worker("worker_3", weight=3, max_connections=80)
    
    print("✅ Load balancer configured with 3 workers")


async def simulate_load_balanced_requests():
    """Simulate load-balanced requests."""
    print("🔄 Simulating load-balanced requests...")
    
    async def sample_request():
        """Sample request function."""
        await asyncio.sleep(random.uniform(0.01, 0.1))
        return f"Result_{random.randint(1, 1000)}"
    
    # Execute several requests through the load balancer
    tasks = []
    for i in range(10):
        task = load_balancer.execute_request(sample_request)
        tasks.append(task)
        
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    successful_requests = sum(1 for r in results if not isinstance(r, Exception))
    print(f"✅ Completed {successful_requests}/10 load-balanced requests")


def demonstrate_performance_analysis():
    """Demonstrate performance analysis capabilities."""
    print("📊 Analyzing performance...")
    
    # Get performance statistics
    stats = performance_monitor.get_performance_stats(time_window_minutes=5)
    print(f"   Total queries: {stats.total_queries}")
    print(f"   Average response time: {stats.avg_response_time_ms:.2f}ms")
    print(f"   95th percentile: {stats.p95_response_time_ms:.2f}ms")
    print(f"   Cache hit rate: {stats.cache_hit_rate:.1%}")
    print(f"   Error rate: {stats.error_rate:.1%}")
    
    # Analyze bottlenecks
    bottlenecks = performance_analyzer.analyze_bottlenecks(time_window_minutes=5)
    if bottlenecks:
        print(f"\n🚨 Found {len(bottlenecks)} performance bottlenecks:")
        for bottleneck in bottlenecks[:3]:  # Show top 3
            print(f"   - {bottleneck.component}: {bottleneck.description}")
            print(f"     Severity: {bottleneck.severity}, Impact: {bottleneck.impact_score:.1f}")
    else:
        print("\n✅ No significant performance bottlenecks detected")
    
    # Get optimization recommendations
    recommendations = performance_analyzer.get_optimization_recommendations()
    if recommendations:
        print(f"\n💡 Optimization recommendations:")
        for rec in recommendations[:5]:  # Show top 5
            print(f"   - {rec}")
    else:
        print("\n✅ No optimization recommendations at this time")


def demonstrate_health_monitoring():
    """Demonstrate health monitoring capabilities."""
    print("🏥 Checking system health...")
    
    # Run health checks
    health_results = health_checker.run_all_checks()
    overall_health = health_checker.get_overall_health()
    
    print(f"   Overall health: {overall_health.value}")
    
    for check_name, result in health_results.items():
        status_emoji = {
            HealthStatus.HEALTHY: "✅",
            HealthStatus.WARNING: "⚠️",
            HealthStatus.CRITICAL: "🚨",
            HealthStatus.UNKNOWN: "❓"
        }.get(result.status, "❓")
        
        print(f"   {status_emoji} {check_name}: {result.message}")


def demonstrate_cache_optimization():
    """Demonstrate cache optimization features."""
    print("💾 Demonstrating cache optimization...")
    
    cache_coordinator = CacheCoordinator()
    
    # Add some test data to caches
    for i in range(10):
        cache_coordinator.concept_cache.cache_concept(f"concept_{i}", f"concept_data_{i}")
        cache_coordinator.query_cache.cache_query_result(f"query_{i}", f"result_{i}")
        cache_coordinator.search_cache.cache_search_results(f"search_{i}", {}, [f"result_{i}"])
    
    # Get cache statistics
    stats = cache_coordinator.get_all_statistics()
    print(f"   Total cache entries: {stats.get('totals', {}).get('total_size', 0)}")
    print(f"   Memory usage: {stats.get('totals', {}).get('total_memory_usage_mb', 0):.2f}MB")
    
    # Get cache recommendations
    recommendations = []
    for cache_name, cache in cache_coordinator.caches.items():
        if hasattr(cache, 'get_cache_recommendations'):
            cache_recs = cache.get_cache_recommendations()
            recommendations.extend([f"{cache_name}: {rec}" for rec in cache_recs])
    
    if recommendations:
        print("   Cache recommendations:")
        for rec in recommendations[:3]:
            print(f"     - {rec}")
    else:
        print("   ✅ Cache performance is optimal")


async def main():
    """Main demo function."""
    print("🚀 Starting Taxonomy KB Monitoring & Performance Demo")
    print("=" * 60)
    
    try:
        # Start monitoring services
        print("🔧 Starting monitoring services...")
        performance_monitor.start_monitoring(interval_seconds=2)
        health_checker.start_monitoring(check_interval_seconds=5)
        load_balancer.start_health_monitoring()
        
        # Set up components
        setup_recovery_actions()
        setup_load_balancer()
        
        print("\n" + "=" * 60)
        
        # Run demonstrations
        simulate_queries()
        print()
        
        await simulate_load_balanced_requests()
        print()
        
        demonstrate_cache_optimization()
        print()
        
        demonstrate_health_monitoring()
        print()
        
        demonstrate_performance_analysis()
        print()
        
        # Show load balancer stats
        print("⚖️ Load balancer statistics:")
        lb_stats = load_balancer.get_load_balancer_stats()
        worker_stats = load_balancer.get_worker_stats()
        
        print(f"   Strategy: {lb_stats['strategy']}")
        print(f"   Healthy workers: {lb_stats['healthy_workers']}/{lb_stats['total_workers']}")
        print(f"   Success rate: {lb_stats['recent_success_rate']:.1%}")
        
        print("\n📈 Performance summary:")
        summary = performance_analyzer.get_performance_summary(time_window_minutes=5)
        print(f"   Operations executed: {summary['total_operations']}")
        print(f"   Overall error rate: {summary['overall_error_rate']:.1%}")
        
        if summary['slowest_operations']:
            print("   Slowest operations:")
            for op in summary['slowest_operations'][:3]:
                print(f"     - {op['name']}: {op['avg_time_ms']:.2f}ms avg")
        
    except KeyboardInterrupt:
        print("\n⏹️ Demo interrupted by user")
    except Exception as e:
        print(f"\n❌ Demo error: {e}")
    finally:
        # Clean up
        print("\n🧹 Cleaning up...")
        performance_monitor.stop_monitoring()
        health_checker.stop_monitoring()
        load_balancer.stop_health_monitoring()
        
        print("✅ Demo completed successfully!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())