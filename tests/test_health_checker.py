"""Tests for health checker system."""

import pytest
import time
import threading
from datetime import datetime, timedelta

from taxonomy_kb.core.health_checker import (
    HealthChecker, HealthStatus, HealthCheckResult, RecoveryAction
)


class TestHealthChecker:
    """Test health checking functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.health_checker = HealthChecker()
        
    def teardown_method(self):
        """Clean up after tests."""
        self.health_checker.stop_monitoring()
        
    def test_register_health_check(self):
        """Test registering a custom health check."""
        def custom_check() -> HealthCheckResult:
            return HealthCheckResult(
                name="custom_test",
                status=HealthStatus.HEALTHY,
                message="Test check passed",
                timestamp=datetime.now(),
                response_time_ms=10.0
            )
            
        self.health_checker.register_health_check("custom_test", custom_check)
        
        assert "custom_test" in self.health_checker.health_checks
        
    def test_run_all_checks(self):
        """Test running all health checks."""
        results = self.health_checker.run_all_checks()
        
        # Should have default checks
        assert len(results) > 0
        assert "system_resources" in results
        assert "memory_usage" in results
        assert "disk_space" in results
        
        # All results should be HealthCheckResult instances
        for result in results.values():
            assert isinstance(result, HealthCheckResult)
            assert result.status in [HealthStatus.HEALTHY, HealthStatus.WARNING, HealthStatus.CRITICAL]
            
    def test_get_overall_health(self):
        """Test overall health status calculation."""
        # Run checks to populate results
        self.health_checker.run_all_checks()
        
        overall_status = self.health_checker.get_overall_health()
        
        assert isinstance(overall_status, HealthStatus)
        
    def test_health_report(self):
        """Test comprehensive health report generation."""
        # Run checks first
        self.health_checker.run_all_checks()
        
        report = self.health_checker.get_health_report()
        
        assert "overall_status" in report
        assert "timestamp" in report
        assert "checks" in report
        assert "recovery_attempts" in report
        
        # Check structure of individual check results
        for check_name, check_data in report["checks"].items():
            assert "status" in check_data
            assert "message" in check_data
            assert "response_time_ms" in check_data
            assert "timestamp" in check_data
            
    def test_register_recovery_action(self):
        """Test registering recovery actions."""
        def test_condition(result: HealthCheckResult) -> bool:
            return result.status == HealthStatus.CRITICAL
            
        def test_action() -> bool:
            return True  # Simulate successful recovery
            
        recovery_action = RecoveryAction(
            name="test_recovery",
            condition=test_condition,
            action=test_action,
            max_attempts=3,
            cooldown_seconds=10
        )
        
        self.health_checker.register_recovery_action(recovery_action)
        
        assert len(self.health_checker.recovery_actions) > 0
        assert recovery_action in self.health_checker.recovery_actions
        
    def test_system_resources_check(self):
        """Test system resources health check."""
        result = self.health_checker._check_system_resources()
        
        assert isinstance(result, HealthCheckResult)
        assert result.name == "system_resources"
        assert result.status in [HealthStatus.HEALTHY, HealthStatus.WARNING, HealthStatus.CRITICAL]
        assert result.response_time_ms >= 0
        assert "metadata" in result.__dict__
        
        # Check metadata contains expected fields
        if result.metadata:
            assert "cpu_percent" in result.metadata
            assert "memory_percent" in result.metadata
            
    def test_memory_usage_check(self):
        """Test memory usage health check."""
        result = self.health_checker._check_memory_usage()
        
        assert isinstance(result, HealthCheckResult)
        assert result.name == "memory_usage"
        assert result.status in [HealthStatus.HEALTHY, HealthStatus.WARNING, HealthStatus.CRITICAL]
        
        if result.metadata:
            assert "process_memory_mb" in result.metadata
            assert "system_memory_percent" in result.metadata
            
    def test_disk_space_check(self):
        """Test disk space health check."""
        result = self.health_checker._check_disk_space()
        
        assert isinstance(result, HealthCheckResult)
        assert result.name == "disk_space"
        assert result.status in [HealthStatus.HEALTHY, HealthStatus.WARNING, HealthStatus.CRITICAL]
        
        if result.metadata:
            assert "disk_percent" in result.metadata
            assert "disk_free_gb" in result.metadata
            
    def test_database_connection_check(self):
        """Test database connection health check."""
        result = self.health_checker._check_database_connection()
        
        assert isinstance(result, HealthCheckResult)
        assert result.name == "database_connection"
        # Status could be any value depending on database availability
        assert result.status in [HealthStatus.HEALTHY, HealthStatus.WARNING, HealthStatus.CRITICAL]
        
    def test_continuous_monitoring(self):
        """Test continuous health monitoring."""
        # Start monitoring with short interval
        self.health_checker.start_monitoring(check_interval_seconds=1)
        
        # Wait for a few checks
        time.sleep(2.5)
        
        # Stop monitoring
        self.health_checker.stop_monitoring()
        
        # Should have collected some results
        assert len(self.health_checker.check_results) > 0
        
    def test_recovery_action_execution(self):
        """Test recovery action execution."""
        recovery_executed = False
        
        def test_condition(result: HealthCheckResult) -> bool:
            return result.status == HealthStatus.CRITICAL and "test_trigger" in result.message
            
        def test_action() -> bool:
            nonlocal recovery_executed
            recovery_executed = True
            return True
            
        # Register recovery action
        recovery_action = RecoveryAction(
            name="test_recovery",
            condition=test_condition,
            action=test_action,
            max_attempts=1,
            cooldown_seconds=1
        )
        self.health_checker.register_recovery_action(recovery_action)
        
        # Create a critical health check result
        critical_result = HealthCheckResult(
            name="test_check",
            status=HealthStatus.CRITICAL,
            message="test_trigger critical error",
            timestamp=datetime.now(),
            response_time_ms=0.0
        )
        
        # Manually add to results to trigger recovery
        self.health_checker.check_results["test_check"] = critical_result
        
        # Trigger recovery actions
        self.health_checker._trigger_recovery_actions()
        
        # Recovery should have been executed
        assert recovery_executed
        
    def test_recovery_action_cooldown(self):
        """Test recovery action cooldown mechanism."""
        execution_count = 0
        
        def test_condition(result: HealthCheckResult) -> bool:
            return result.status == HealthStatus.CRITICAL
            
        def test_action() -> bool:
            nonlocal execution_count
            execution_count += 1
            return True
            
        # Register recovery action with short cooldown
        recovery_action = RecoveryAction(
            name="cooldown_test",
            condition=test_condition,
            action=test_action,
            max_attempts=5,
            cooldown_seconds=1
        )
        self.health_checker.register_recovery_action(recovery_action)
        
        # Create critical result
        critical_result = HealthCheckResult(
            name="cooldown_test_check",
            status=HealthStatus.CRITICAL,
            message="critical error",
            timestamp=datetime.now(),
            response_time_ms=0.0
        )
        
        self.health_checker.check_results["cooldown_test_check"] = critical_result
        
        # Execute recovery multiple times quickly
        self.health_checker._trigger_recovery_actions()
        self.health_checker._trigger_recovery_actions()  # Should be blocked by cooldown
        
        # Should only execute once due to cooldown
        assert execution_count == 1
        
        # Wait for cooldown to expire
        time.sleep(1.1)
        
        # Execute again
        self.health_checker._trigger_recovery_actions()
        
        # Should execute again after cooldown
        assert execution_count == 2
        
    def test_recovery_action_max_attempts(self):
        """Test recovery action maximum attempts limit."""
        execution_count = 0
        
        def test_condition(result: HealthCheckResult) -> bool:
            return result.status == HealthStatus.CRITICAL
            
        def test_action() -> bool:
            nonlocal execution_count
            execution_count += 1
            return False  # Always fail to trigger retry
            
        # Register recovery action with max 2 attempts
        recovery_action = RecoveryAction(
            name="max_attempts_test",
            condition=test_condition,
            action=test_action,
            max_attempts=2,
            cooldown_seconds=0  # No cooldown for this test
        )
        self.health_checker.register_recovery_action(recovery_action)
        
        # Create critical result
        critical_result = HealthCheckResult(
            name="max_attempts_check",
            status=HealthStatus.CRITICAL,
            message="critical error",
            timestamp=datetime.now(),
            response_time_ms=0.0
        )
        
        self.health_checker.check_results["max_attempts_check"] = critical_result
        
        # Execute recovery multiple times
        for _ in range(5):
            self.health_checker._trigger_recovery_actions()
            
        # Should only execute max_attempts times
        assert execution_count == 2
        
    def test_custom_health_check_failure(self):
        """Test handling of failed health checks."""
        def failing_check() -> HealthCheckResult:
            raise Exception("Health check failed")
            
        self.health_checker.register_health_check("failing_check", failing_check)
        
        results = self.health_checker.run_all_checks()
        
        # Should have a result for the failing check
        assert "failing_check" in results
        failing_result = results["failing_check"]
        
        assert failing_result.status == HealthStatus.CRITICAL
        assert "Health check failed" in failing_result.message


class TestHealthCheckResult:
    """Test HealthCheckResult data class."""
    
    def test_health_check_result_creation(self):
        """Test HealthCheckResult creation and properties."""
        timestamp = datetime.now()
        
        result = HealthCheckResult(
            name="test_check",
            status=HealthStatus.HEALTHY,
            message="All systems operational",
            timestamp=timestamp,
            response_time_ms=15.5,
            metadata={"cpu": 25.0, "memory": 60.0}
        )
        
        assert result.name == "test_check"
        assert result.status == HealthStatus.HEALTHY
        assert result.message == "All systems operational"
        assert result.timestamp == timestamp
        assert result.response_time_ms == 15.5
        assert result.metadata["cpu"] == 25.0


class TestRecoveryAction:
    """Test RecoveryAction data class."""
    
    def test_recovery_action_creation(self):
        """Test RecoveryAction creation and properties."""
        def test_condition(result: HealthCheckResult) -> bool:
            return True
            
        def test_action() -> bool:
            return True
            
        action = RecoveryAction(
            name="test_action",
            condition=test_condition,
            action=test_action,
            max_attempts=5,
            cooldown_seconds=30
        )
        
        assert action.name == "test_action"
        assert action.max_attempts == 5
        assert action.cooldown_seconds == 30
        assert callable(action.condition)
        assert callable(action.action)