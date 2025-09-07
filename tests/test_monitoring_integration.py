"""Integration tests for monitoring system."""

import pytest
import time
from fastapi.testclient import TestClient

from taxonomy_kb.api.app import app
from taxonomy_kb.core.performance_monitor import performance_monitor
from taxonomy_kb.core.health_checker import health_checker


class TestMonitoringIntegration:
    """Test monitoring system integration."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.client = TestClient(app)
        
    def teardown_method(self):
        """Clean up after tests."""
        performance_monitor.stop_monitoring()
        health_checker.stop_monitoring()
        
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = self.client.get("/api/v1/monitoring/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "overall_status" in data
        assert "timestamp" in data
        assert "checks" in data
        
    def test_performance_stats_endpoint(self):
        """Test performance statistics endpoint."""
        # Add some test metrics first
        with performance_monitor.track_query("test_query", "test_type"):
            time.sleep(0.001)
            
        response = self.client.get("/api/v1/monitoring/performance/stats?time_window_minutes=1")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "time_window_minutes" in data
        assert "stats" in data
        assert "total_queries" in data["stats"]
        
    def test_system_status_endpoint(self):
        """Test system status endpoint."""
        response = self.client.get("/api/v1/monitoring/system/status")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have basic system information
        assert "status" in data or "timestamp" in data
        
    def test_cache_stats_endpoint(self):
        """Test cache statistics endpoint."""
        response = self.client.get("/api/v1/monitoring/cache/stats")
        
        assert response.status_code == 200
        data = response.json()
        
        # Should have cache information
        assert isinstance(data, dict)
        
    def test_monitoring_start_stop_endpoints(self):
        """Test monitoring start/stop endpoints."""
        # Test start
        response = self.client.post("/api/v1/monitoring/monitoring/start")
        assert response.status_code == 200
        
        # Test stop
        response = self.client.post("/api/v1/monitoring/monitoring/stop")
        assert response.status_code == 200
        
    def test_prometheus_metrics_endpoint(self):
        """Test Prometheus metrics endpoint."""
        # Add some test data
        with performance_monitor.track_query("prometheus_test", "test_type"):
            time.sleep(0.001)
            
        response = self.client.get("/api/v1/monitoring/metrics/prometheus")
        
        assert response.status_code == 200
        
        # Should return plain text metrics
        metrics_text = response.text
        assert "taxonomy_kb_" in metrics_text
        
    def test_bottleneck_analysis_endpoint(self):
        """Test bottleneck analysis endpoint."""
        response = self.client.get("/api/v1/monitoring/analysis/bottlenecks?time_window_minutes=1")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "time_window_minutes" in data
        assert "bottlenecks" in data
        assert isinstance(data["bottlenecks"], list)
        
    def test_performance_summary_endpoint(self):
        """Test performance summary endpoint."""
        response = self.client.get("/api/v1/monitoring/analysis/summary?time_window_minutes=1")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "time_window_minutes" in data
        assert isinstance(data, dict)
        
    def test_optimization_recommendations_endpoint(self):
        """Test optimization recommendations endpoint."""
        response = self.client.get("/api/v1/monitoring/analysis/recommendations")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "recommendations" in data
        assert "timestamp" in data
        assert isinstance(data["recommendations"], list)