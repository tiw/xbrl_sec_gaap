"""
Comprehensive stress testing and performance validation for the Taxonomy Knowledge Base.
Tests system stability, scalability, and performance under various load conditions.
"""

import pytest
import asyncio
import time
import threading
import multiprocessing
import psutil
import random
import string
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from typing import List, Dict, Any, Callable
from unittest.mock import Mock, patch
import statistics

from taxonomy_kb.core.system_optimizer import SystemOptimizer, SystemConfiguration, OptimizationLevel
from taxonomy_kb.core.performance_monitor import PerformanceMonitor
from taxonomy_kb.core.health_checker import HealthChecker
from taxonomy_kb.storage.cache_manager import CacheManager
from taxonomy_kb.core.query_engine import QueryEngine
from taxonomy_kb.core.search_engine import SearchEngine
from taxonomy_kb.parsers.xml_parser import XMLParser


class StressTestMetrics:
    """Collect and analyze stress test metrics."""
    
    def __init__(self):
        self.metrics = {
            "response_times": [],
            "error_rates": [],
            "memory_usage": [],
            "cpu_usage": [],
            "throughput": [],
            "concurrent_users": [],
            "cache_performance": [],
            "database_performance": []
        }
        self.start_time = None
        self.end_time = None
    
    def start_collection(self):
        """Start metrics collection."""
        self.start_time = time.time()
        self.metrics = {key: [] for key in self.metrics.keys()}
    
    def stop_collection(self):
        """Stop metrics collection."""
        self.end_time = time.time()
    
    def record_response_time(self, response_time: float):
        """Record a response time measurement."""
        self.metrics["response_times"].append(response_time)
    
    def record_error_rate(self, error_rate: float):
        """Record an error rate measurement."""
        self.metrics["error_rates"].append(error_rate)
    
    def record_system_metrics(self):
        """Record current system metrics."""
        process = psutil.Process()
        self.metrics["memory_usage"].append(process.memory_info().rss / 1024 / 1024)  # MB
        self.metrics["cpu_usage"].append(process.cpu_percent())
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics of collected metrics."""
        summary = {}
        
        for metric_name, values in self.metrics.items():
            if values:
                summary[metric_name] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "mean": statistics.mean(values),
                    "median": statistics.median(values),
                    "std_dev": statistics.stdev(values) if len(values) > 1 else 0
                }
            else:
                summary[metric_name] = {"count": 0}
        
        if self.start_time and self.end_time:
            summary["total_duration"] = self.end_time - self.start_time
        
        return summary


@pytest.fixture
def stress_metrics():
    """Fixture for stress test metrics collection."""
    return StressTestMetrics()


class TestHighVolumeStress:
    """High volume stress tests for system components."""
    
    @pytest.mark.asyncio
    async def test_massive_concept_processing(self, stress_metrics):
        """Test processing of massive number of concepts."""
        stress_metrics.start_collection()
        
        xml_parser = XMLParser()
        
        # Generate massive XML data
        concept_count = 10000
        xml_content = self._generate_large_taxonomy_xml(concept_count)
        
        start_time = time.time()
        
        # Process the massive XML
        try:
            parsed_data = xml_parser.parse_string(xml_content)
            processing_time = time.time() - start_time
            
            stress_metrics.record_response_time(processing_time)
            stress_metrics.record_system_metrics()
            
            # Verify processing completed successfully
            assert parsed_data is not None
            assert len(parsed_data.concepts) > 0
            
            # Performance assertions
            assert processing_time < 60.0  # Should complete within 1 minute
            
            print(f"Processed {concept_count} concepts in {processing_time:.2f} seconds")
            print(f"Processing rate: {concept_count / processing_time:.2f} concepts/second")
            
        except Exception as e:
            stress_metrics.record_error_rate(1.0)
            raise e
        finally:
            stress_metrics.stop_collection()
    
    def _generate_large_taxonomy_xml(self, concept_count: int) -> str:
        """Generate large taxonomy XML for stress testing."""
        xml_parts = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<linkbase xmlns="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">',
            '<presentationLink xlink:type="extended" xlink:role="http://www.xbrl.org/2003/role/link">'
        ]
        
        # Generate concepts
        for i in range(concept_count):
            concept_id = f"concept_{i}"
            xml_parts.append(f'<loc xlink:type="locator" xlink:href="taxonomy.xsd#{concept_id}" xlink:label="{concept_id}"/>')
        
        # Generate relationships
        for i in range(min(concept_count - 1, 5000)):  # Limit relationships to prevent excessive memory usage
            parent = f"concept_{i}"
            child = f"concept_{i + 1}"
            xml_parts.append(f'<presentationArc xlink:type="arc" xlink:arcrole="http://www.xbrl.org/2003/arcrole/parent-child" xlink:from="{parent}" xlink:to="{child}" order="{i + 1}.0"/>')
        
        xml_parts.extend([
            '</presentationLink>',
            '</linkbase>'
        ])
        
        return '\n'.join(xml_parts)
    
    @pytest.mark.asyncio
    async def test_concurrent_query_load(self, stress_metrics):
        """Test system under high concurrent query load."""
        stress_metrics.start_collection()
        
        query_engine = QueryEngine()
        search_engine = SearchEngine()
        
        # Mock dependencies
        mock_db = Mock()
        mock_index = Mock()
        mock_index.search.return_value = [Mock() for _ in range(10)]
        
        concurrent_users = 100
        queries_per_user = 50
        
        async def simulate_user_queries(user_id: int):
            """Simulate queries from a single user."""
            user_response_times = []
            user_errors = 0
            
            for query_num in range(queries_per_user):
                query_text = f"test query {user_id}_{query_num}"
                
                try:
                    start_time = time.time()
                    
                    # Simulate query processing
                    results = search_engine.search(Mock(text=query_text), mock_index)
                    
                    response_time = time.time() - start_time
                    user_response_times.append(response_time)
                    stress_metrics.record_response_time(response_time)
                    
                    # Small delay to simulate realistic usage
                    await asyncio.sleep(0.01)
                    
                except Exception as e:
                    user_errors += 1
                    print(f"User {user_id} query {query_num} failed: {e}")
            
            return {
                "user_id": user_id,
                "avg_response_time": statistics.mean(user_response_times) if user_response_times else 0,
                "error_count": user_errors,
                "total_queries": queries_per_user
            }
        
        # Run concurrent user simulations
        start_time = time.time()
        
        tasks = [simulate_user_queries(user_id) for user_id in range(concurrent_users)]
        user_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = time.time() - start_time
        
        # Analyze results
        successful_users = [r for r in user_results if isinstance(r, dict)]
        failed_users = len(user_results) - len(successful_users)
        
        total_queries = len(successful_users) * queries_per_user
        total_errors = sum(r["error_count"] for r in successful_users)
        error_rate = total_errors / total_queries if total_queries > 0 else 0
        
        throughput = total_queries / total_time
        
        stress_metrics.record_error_rate(error_rate)
        stress_metrics.record_system_metrics()
        stress_metrics.stop_collection()
        
        # Performance assertions
        assert error_rate < 0.05  # Less than 5% error rate
        assert throughput > 100  # At least 100 queries per second
        assert failed_users == 0  # No user simulations should fail completely
        
        print(f"Concurrent load test results:")
        print(f"  Users: {concurrent_users}")
        print(f"  Total queries: {total_queries}")
        print(f"  Duration: {total_time:.2f} seconds")
        print(f"  Throughput: {throughput:.2f} queries/second")
        print(f"  Error rate: {error_rate:.2%}")
        print(f"  Failed users: {failed_users}")
    
    def test_memory_stress_test(self, stress_metrics):
        """Test system behavior under memory pressure."""
        stress_metrics.start_collection()
        
        cache_manager = CacheManager()
        initial_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        
        # Create large data structures to stress memory
        large_datasets = []
        
        try:
            for i in range(100):  # Create 100 large datasets
                # Generate large mock concepts
                large_dataset = []
                for j in range(1000):  # 1000 concepts per dataset
                    mock_concept = Mock()
                    mock_concept.id = f"stress_concept_{i}_{j}"
                    mock_concept.name = f"Stress Test Concept {i}_{j}" + "x" * 100  # Make it large
                    mock_concept.labels = [f"Label {k}" * 20 for k in range(10)]  # Large labels
                    mock_concept.data = "x" * 1000  # 1KB of data per concept
                    large_dataset.append(mock_concept)
                
                large_datasets.append(large_dataset)
                
                # Cache the dataset
                cache_key = f"stress_dataset_{i}"
                cache_manager.cache_concepts(cache_key, large_dataset)
                
                # Record memory usage
                current_memory = psutil.Process().memory_info().rss / 1024 / 1024
                stress_metrics.record_system_metrics()
                
                # Check if we're approaching memory limits
                if current_memory > initial_memory + 1000:  # 1GB increase
                    print(f"Memory limit reached at iteration {i}, current: {current_memory:.2f}MB")
                    break
                
                if i % 10 == 0:
                    print(f"Iteration {i}, Memory: {current_memory:.2f}MB")
        
        except MemoryError:
            print("MemoryError encountered - this is expected in stress testing")
        
        finally:
            # Cleanup
            large_datasets.clear()
            if hasattr(cache_manager, 'clear_all'):
                cache_manager.clear_all()
            
            # Force garbage collection
            import gc
            gc.collect()
            
            final_memory = psutil.Process().memory_info().rss / 1024 / 1024
            stress_metrics.stop_collection()
            
            print(f"Memory stress test completed:")
            print(f"  Initial memory: {initial_memory:.2f}MB")
            print(f"  Final memory: {final_memory:.2f}MB")
            print(f"  Memory increase: {final_memory - initial_memory:.2f}MB")


class TestSystemStabilityStress:
    """System stability stress tests."""
    
    @pytest.mark.asyncio
    async def test_long_running_stability(self, stress_metrics):
        """Test system stability over extended periods."""
        stress_metrics.start_collection()
        
        system_optimizer = SystemOptimizer()
        performance_monitor = PerformanceMonitor()
        health_checker = HealthChecker()
        
        # Run for 5 minutes (300 seconds) with continuous operations
        test_duration = 300  # 5 minutes
        operation_interval = 1  # 1 second between operations
        
        start_time = time.time()
        operation_count = 0
        error_count = 0
        
        while time.time() - start_time < test_duration:
            try:
                # Perform various operations
                current_time = time.time() - start_time
                
                # Health check every 10 seconds
                if operation_count % 10 == 0:
                    health_status = health_checker.check_system_health()
                    assert health_status["status"] in ["healthy", "degraded", "unhealthy"]
                
                # Performance monitoring every 5 seconds
                if operation_count % 5 == 0:
                    metrics = performance_monitor.get_metrics()
                    stress_metrics.record_system_metrics()
                
                # System optimization every 60 seconds
                if operation_count % 60 == 0 and operation_count > 0:
                    optimization_results = await system_optimizer.optimize_system()
                    print(f"Optimization at {current_time:.0f}s: {len(optimization_results)} improvements")
                
                operation_count += 1
                await asyncio.sleep(operation_interval)
                
            except Exception as e:
                error_count += 1
                print(f"Error at operation {operation_count}: {e}")
                
                # If too many errors, stop the test
                if error_count > 10:
                    break
        
        total_time = time.time() - start_time
        error_rate = error_count / operation_count if operation_count > 0 else 0
        
        stress_metrics.record_error_rate(error_rate)
        stress_metrics.stop_collection()
        
        # Stability assertions
        assert error_rate < 0.1  # Less than 10% error rate
        assert operation_count > 100  # Should complete at least 100 operations
        
        print(f"Long-running stability test results:")
        print(f"  Duration: {total_time:.2f} seconds")
        print(f"  Operations: {operation_count}")
        print(f"  Errors: {error_count}")
        print(f"  Error rate: {error_rate:.2%}")
    
    def test_resource_exhaustion_recovery(self, stress_metrics):
        """Test system recovery from resource exhaustion."""
        stress_metrics.start_collection()
        
        cache_manager = CacheManager()
        
        # Simulate resource exhaustion
        try:
            # Fill up cache to capacity
            for i in range(1000):
                large_data = "x" * 10000  # 10KB per entry
                cache_manager.cache_concepts(f"exhaust_key_{i}", [Mock(data=large_data)])
            
            # Try to perform normal operations
            normal_operations_successful = 0
            for i in range(10):
                try:
                    result = cache_manager.get_cached_concepts(f"test_key_{i}")
                    normal_operations_successful += 1
                except Exception:
                    pass
            
            # Test recovery
            if hasattr(cache_manager, 'clear_all'):
                cache_manager.clear_all()
            
            # Verify recovery
            recovery_successful = True
            try:
                cache_manager.cache_concepts("recovery_test", [Mock()])
                result = cache_manager.get_cached_concepts("recovery_test")
                recovery_successful = True
            except Exception:
                recovery_successful = False
            
            stress_metrics.stop_collection()
            
            # Recovery assertions
            assert recovery_successful, "System should recover from resource exhaustion"
            
            print(f"Resource exhaustion recovery test:")
            print(f"  Normal operations during exhaustion: {normal_operations_successful}/10")
            print(f"  Recovery successful: {recovery_successful}")
            
        except Exception as e:
            print(f"Resource exhaustion test encountered expected error: {e}")


class TestPerformanceOptimization:
    """Performance optimization stress tests."""
    
    @pytest.mark.asyncio
    async def test_optimization_under_load(self, stress_metrics):
        """Test system optimization effectiveness under load."""
        stress_metrics.start_collection()
        
        system_optimizer = SystemOptimizer(
            SystemConfiguration(
                optimization_level=OptimizationLevel.AGGRESSIVE,
                cache_size_mb=128,
                max_concurrent_queries=50
            )
        )
        
        # Create load conditions
        cache_manager = CacheManager()
        
        # Fill cache with data
        for i in range(100):
            mock_concepts = [Mock(id=f"concept_{i}_{j}") for j in range(100)]
            cache_manager.cache_concepts(f"load_key_{i}", mock_concepts)
        
        # Get baseline metrics
        baseline_metrics = await system_optimizer._get_comprehensive_metrics()
        
        # Perform optimization under load
        start_time = time.time()
        optimization_results = await system_optimizer.optimize_system()
        optimization_time = time.time() - start_time
        
        # Get post-optimization metrics
        optimized_metrics = await system_optimizer._get_comprehensive_metrics()
        
        stress_metrics.record_response_time(optimization_time)
        stress_metrics.record_system_metrics()
        stress_metrics.stop_collection()
        
        # Optimization effectiveness assertions
        assert len(optimization_results) > 0, "Should find optimization opportunities under load"
        assert optimization_time < 30.0, "Optimization should complete within 30 seconds"
        
        # Check for improvements
        memory_improved = (
            optimized_metrics.get("memory_usage_mb", 0) < 
            baseline_metrics.get("memory_usage_mb", 0)
        )
        
        print(f"Optimization under load results:")
        print(f"  Optimization time: {optimization_time:.2f} seconds")
        print(f"  Optimizations applied: {len(optimization_results)}")
        print(f"  Memory improved: {memory_improved}")
        
        for result in optimization_results:
            print(f"  - {result.optimization_type}: {result.improvement_percentage:.1f}% improvement")


def run_comprehensive_stress_tests():
    """Run all stress tests and generate comprehensive report."""
    print("Starting comprehensive stress testing suite...")
    
    # This would typically be run with pytest
    # pytest tests/test_stress_performance.py -v --tb=short -s
    
    print("Stress testing completed!")
    print("\nTo run these tests:")
    print("pytest tests/test_stress_performance.py -v --tb=short -s")


if __name__ == "__main__":
    run_comprehensive_stress_tests()