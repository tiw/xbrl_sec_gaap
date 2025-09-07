"""Tests for performance monitoring system."""

import pytest
import time
import threading
from datetime import datetime, timedelta

from taxonomy_kb.core.performance_monitor import (
    PerformanceMonitor, QueryMetrics, SystemMetrics, PerformanceStats
)


class TestPerformanceMonitor:
    """Test performance monitoring functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.monitor = PerformanceMonitor(max_metrics_history=100)
        
    def teardown_method(self):
        """Clean up after tests."""
        self.monitor.stop_monitoring()
        
    def test_track_query_context_manager(self):
        """Test query tracking context manager."""
        query_id = "test_query_1"
        query_type = "concept_search"
        
        with self.monitor.track_query(query_id, query_type) as metrics:
            time.sleep(0.01)  # Simulate work
            metrics.cache_hit = True
            metrics.result_count = 5
            
        # Check that metrics were recorded
        assert len(self.monitor.query_metrics) == 1
        recorded_metric = self.monitor.query_metrics[0]
        
        assert recorded_metric.query_id == query_id
        assert recorded_metric.query_type == query_type
        assert recorded_metric.duration_ms > 0
        assert recorded_metric.cache_hit is True
        assert recorded_metric.result_count == 5
        
    def test_track_query_with_error(self):
        """Test query tracking with error."""
        query_id = "test_query_error"
        query_type = "concept_search"
        
        with pytest.raises(ValueError):
            with self.monitor.track_query(query_id, query_type) as metrics:
                raise ValueError("Test error")
                
        # Check that error was recorded
        assert len(self.monitor.query_metrics) == 1
        recorded_metric = self.monitor.query_metrics[0]
        
        assert recorded_metric.error == "Test error"
        
    def test_performance_stats_calculation(self):
        """Test performance statistics calculation."""
        # Add some test metrics
        for i in range(10):
            with self.monitor.track_query(f"query_{i}", "test_type") as metrics:
                time.sleep(0.001 * (i + 1))  # Variable duration
                metrics.cache_hit = i % 2 == 0  # 50% cache hit rate
                metrics.result_count = i + 1
                
        stats = self.monitor.get_performance_stats(time_window_minutes=1)
        
        assert stats.total_queries == 10
        assert stats.avg_response_time_ms > 0
        assert stats.p95_response_time_ms > stats.avg_response_time_ms
        assert stats.cache_hit_rate == 0.5  # 50%
        assert stats.error_rate == 0.0
        
    def test_query_type_stats(self):
        """Test query type specific statistics."""
        query_type = "test_type"
        
        # Add metrics for specific query type
        for i in range(5):
            with self.monitor.track_query(f"query_{i}", query_type):
                time.sleep(0.001)
                
        stats = self.monitor.get_query_type_stats(query_type, time_window_minutes=1)
        
        assert stats['count'] == 5
        assert 'avg_duration_ms' in stats
        assert 'p95_duration_ms' in stats
        
    def test_slow_queries_detection(self):
        """Test slow query detection."""
        # Set low threshold for testing
        self.monitor.slow_query_threshold_ms = 5
        
        # Add a slow query
        with self.monitor.track_query("slow_query", "test_type"):
            time.sleep(0.01)  # 10ms
            
        # Add a fast query
        with self.monitor.track_query("fast_query", "test_type"):
            time.sleep(0.001)  # 1ms
            
        slow_queries = self.monitor.get_slow_queries(limit=10, time_window_minutes=1)
        
        assert len(slow_queries) >= 1
        assert slow_queries[0].query_id == "slow_query"
        
    def test_system_monitoring(self):
        """Test system monitoring functionality."""
        # Start monitoring
        self.monitor.start_monitoring(interval_seconds=1)
        
        # Wait for at least one metric
        time.sleep(1.5)
        
        # Stop monitoring
        self.monitor.stop_monitoring()
        
        # Check that system metrics were collected
        assert len(self.monitor.system_metrics) > 0
        
        latest_metric = self.monitor.system_metrics[-1]
        assert isinstance(latest_metric, SystemMetrics)
        assert latest_metric.cpu_usage_percent >= 0
        assert latest_metric.memory_usage_mb > 0
        
    def test_current_system_status(self):
        """Test current system status retrieval."""
        # Add a system metric manually
        metric = SystemMetrics(
            timestamp=datetime.now(),
            cpu_usage_percent=50.0,
            memory_usage_mb=512.0,
            memory_usage_percent=60.0,
            disk_usage_percent=70.0,
            active_connections=5,
            query_queue_size=2
        )
        self.monitor.system_metrics.append(metric)
        
        status = self.monitor.get_current_system_status()
        
        assert status['status'] == 'healthy'
        assert status['cpu_usage_percent'] == 50.0
        assert status['memory_usage_mb'] == 512.0
        assert status['active_queries'] == 0  # No active queries
        
    def test_performance_thresholds(self):
        """Test performance threshold detection."""
        # Set low thresholds for testing
        self.monitor.high_memory_threshold_mb = 100
        self.monitor.high_cpu_threshold_percent = 30
        
        # Add a high resource usage metric
        metric = SystemMetrics(
            timestamp=datetime.now(),
            cpu_usage_percent=90.0,
            memory_usage_mb=200.0,
            memory_usage_percent=80.0,
            disk_usage_percent=50.0,
            active_connections=1,
            query_queue_size=0
        )
        self.monitor.system_metrics.append(metric)
        
        status = self.monitor.get_current_system_status()
        
        # Should be warning due to high resource usage
        assert status['status'] in ['warning', 'critical']
        
    def test_concurrent_query_tracking(self):
        """Test concurrent query tracking."""
        def track_queries(start_id: int, count: int):
            for i in range(count):
                with self.monitor.track_query(f"concurrent_query_{start_id}_{i}", "concurrent_test"):
                    time.sleep(0.001)
                    
        # Start multiple threads
        threads = []
        for i in range(3):
            thread = threading.Thread(target=track_queries, args=(i, 5))
            threads.append(thread)
            thread.start()
            
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
            
        # Check that all queries were tracked
        assert len(self.monitor.query_metrics) == 15  # 3 threads * 5 queries each
        
    def test_metrics_history_limit(self):
        """Test that metrics history respects the maximum limit."""
        monitor = PerformanceMonitor(max_metrics_history=5)
        
        # Add more metrics than the limit
        for i in range(10):
            with monitor.track_query(f"query_{i}", "test_type"):
                pass
                
        # Should only keep the last 5 metrics
        assert len(monitor.query_metrics) == 5
        
        # Should be the most recent queries
        query_ids = [m.query_id for m in monitor.query_metrics]
        assert "query_9" in query_ids
        assert "query_0" not in query_ids


class TestQueryMetrics:
    """Test QueryMetrics data class."""
    
    def test_query_metrics_creation(self):
        """Test QueryMetrics creation and properties."""
        start_time = datetime.now()
        end_time = start_time + timedelta(milliseconds=100)
        
        metrics = QueryMetrics(
            query_id="test_query",
            query_type="concept_search",
            start_time=start_time,
            end_time=end_time,
            duration_ms=100.0,
            memory_usage_mb=50.0,
            cpu_usage_percent=25.0,
            cache_hit=True,
            result_count=10
        )
        
        assert metrics.query_id == "test_query"
        assert metrics.query_type == "concept_search"
        assert metrics.duration_ms == 100.0
        assert metrics.cache_hit is True
        assert metrics.result_count == 10
        assert metrics.error is None


class TestSystemMetrics:
    """Test SystemMetrics data class."""
    
    def test_system_metrics_creation(self):
        """Test SystemMetrics creation and properties."""
        timestamp = datetime.now()
        
        metrics = SystemMetrics(
            timestamp=timestamp,
            cpu_usage_percent=75.0,
            memory_usage_mb=1024.0,
            memory_usage_percent=80.0,
            disk_usage_percent=60.0,
            active_connections=10,
            query_queue_size=5
        )
        
        assert metrics.timestamp == timestamp
        assert metrics.cpu_usage_percent == 75.0
        assert metrics.memory_usage_mb == 1024.0
        assert metrics.active_connections == 10
        assert metrics.query_queue_size == 5


class TestPerformanceStats:
    """Test PerformanceStats data class."""
    
    def test_performance_stats_defaults(self):
        """Test PerformanceStats default values."""
        stats = PerformanceStats()
        
        assert stats.total_queries == 0
        assert stats.avg_response_time_ms == 0.0
        assert stats.cache_hit_rate == 0.0
        assert stats.error_rate == 0.0
        assert stats.queries_per_second == 0.0