"""Tests for export API routes."""

import pytest
import asyncio
import json
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, AsyncMock, patch
from fastapi.testclient import TestClient
from datetime import datetime

from taxonomy_kb.api.app import app
from taxonomy_kb.core.export_manager import ExportManager, ExportStatus, ExportFormat
from taxonomy_kb.models.base import Concept, PeriodType, BalanceType


@pytest.fixture
def temp_export_dir():
    """Create a temporary export directory."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir)


@pytest.fixture
def mock_export_manager():
    """Create a mock export manager."""
    manager = Mock(spec=ExportManager)
    manager.create_export_task = AsyncMock()
    manager.get_task_status = AsyncMock()
    manager.cancel_task = AsyncMock()
    manager.validate_export_integrity = AsyncMock()
    manager.cleanup_old_exports = Mock()
    manager.tasks = {}
    return manager


@pytest.fixture
def client_with_mock_export_manager(mock_export_manager):
    """Create a test client with mocked export manager."""
    with patch('taxonomy_kb.api.export_routes.export_manager', mock_export_manager):
        client = TestClient(app)
        yield client


class TestExportAPI:
    """Test export API endpoints."""
    
    def test_create_export_task(self, client_with_mock_export_manager, mock_export_manager):
        """Test creating an export task via API."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        # Setup mock response
        task_id = "test-task-123"
        mock_task = ExportTask(
            task_id=task_id,
            request=Mock(),
            status=ExportStatus.PENDING,
            created_at=datetime.utcnow()
        )
        
        mock_export_manager.create_export_task.return_value = task_id
        mock_export_manager.get_task_status.return_value = mock_task
        
        # Make API request
        response = client_with_mock_export_manager.post(
            "/api/v1/export/",
            json={
                "format": "json",
                "include_concepts": True,
                "include_relationships": False,
                "include_calculations": False,
                "taxonomy_sources": ["GAAP"],
                "compress": True
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["task_id"] == task_id
        assert data["status"] == "pending"
        assert "created_at" in data
        
        # Verify mock was called
        mock_export_manager.create_export_task.assert_called_once()
    
    def test_get_export_task_status(self, client_with_mock_export_manager, mock_export_manager):
        """Test getting export task status via API."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        task_id = "test-task-123"
        mock_task = ExportTask(
            task_id=task_id,
            request=Mock(),
            status=ExportStatus.RUNNING,
            created_at=datetime.utcnow(),
            progress=50.0,
            total_items=1000,
            processed_items=500
        )
        
        mock_export_manager.get_task_status.return_value = mock_task
        
        response = client_with_mock_export_manager.get(f"/api/v1/export/tasks/{task_id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["task_id"] == task_id
        assert data["status"] == "running"
        assert data["progress"] == 50.0
        assert data["total_items"] == 1000
        assert data["processed_items"] == 500
    
    def test_get_nonexistent_task_status(self, client_with_mock_export_manager, mock_export_manager):
        """Test getting status of nonexistent task."""
        mock_export_manager.get_task_status.return_value = None
        
        response = client_with_mock_export_manager.get("/api/v1/export/tasks/nonexistent")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    def test_cancel_export_task(self, client_with_mock_export_manager, mock_export_manager):
        """Test cancelling an export task via API."""
        task_id = "test-task-123"
        mock_export_manager.cancel_task.return_value = True
        
        response = client_with_mock_export_manager.delete(f"/api/v1/export/tasks/{task_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert "cancelled successfully" in data["message"]
        
        mock_export_manager.cancel_task.assert_called_once_with(task_id)
    
    def test_cancel_nonexistent_task(self, client_with_mock_export_manager, mock_export_manager):
        """Test cancelling a nonexistent task."""
        mock_export_manager.cancel_task.return_value = False
        
        response = client_with_mock_export_manager.delete("/api/v1/export/tasks/nonexistent")
        
        assert response.status_code == 400
        assert "Cannot cancel task" in response.json()["detail"]
    
    def test_download_export_file(self, client_with_mock_export_manager, mock_export_manager, temp_export_dir):
        """Test downloading an export file."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        # Create a test file
        test_file = Path(temp_export_dir) / "test_export.json"
        test_file.write_text('{"test": "data"}')
        
        task_id = "test-task-123"
        mock_task = ExportTask(
            task_id=task_id,
            request=Mock(),
            status=ExportStatus.COMPLETED,
            created_at=datetime.utcnow(),
            file_path=str(test_file)
        )
        
        mock_export_manager.get_task_status.return_value = mock_task
        
        response = client_with_mock_export_manager.get(f"/api/v1/export/tasks/{task_id}/download")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/octet-stream"
        assert "test_export.json" in response.headers.get("content-disposition", "")
    
    def test_download_incomplete_task(self, client_with_mock_export_manager, mock_export_manager):
        """Test downloading from an incomplete task."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        task_id = "test-task-123"
        mock_task = ExportTask(
            task_id=task_id,
            request=Mock(),
            status=ExportStatus.RUNNING,
            created_at=datetime.utcnow()
        )
        
        mock_export_manager.get_task_status.return_value = mock_task
        
        response = client_with_mock_export_manager.get(f"/api/v1/export/tasks/{task_id}/download")
        
        assert response.status_code == 400
        assert "not completed" in response.json()["detail"]
    
    def test_validate_export_integrity(self, client_with_mock_export_manager, mock_export_manager):
        """Test validating export integrity via API."""
        task_id = "test-task-123"
        validation_result = {
            "valid": True,
            "original_checksum": "abc123",
            "current_checksum": "abc123",
            "original_size": 1024,
            "current_size": 1024
        }
        
        mock_export_manager.validate_export_integrity.return_value = validation_result
        
        response = client_with_mock_export_manager.get(f"/api/v1/export/tasks/{task_id}/validate")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["valid"] is True
        assert data["original_checksum"] == "abc123"
        assert data["current_checksum"] == "abc123"
        assert data["original_size"] == 1024
        assert data["current_size"] == 1024
    
    def test_create_bulk_export(self, client_with_mock_export_manager, mock_export_manager):
        """Test creating bulk export tasks via API."""
        task_ids = ["task-1", "task-2"]
        mock_export_manager.create_export_task.side_effect = task_ids
        
        response = client_with_mock_export_manager.post(
            "/api/v1/export/bulk",
            json={
                "exports": [
                    {
                        "format": "json",
                        "taxonomy_sources": ["GAAP"],
                        "include_concepts": True,
                        "include_relationships": False
                    },
                    {
                        "format": "csv",
                        "taxonomy_sources": ["SRT"],
                        "include_concepts": True,
                        "include_relationships": True
                    }
                ],
                "parallel_execution": True,
                "max_concurrent_tasks": 2
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total_tasks"] == 2
        assert len(data["task_ids"]) == 2
        assert "estimated_completion_time" in data
        
        # Verify that create_export_task was called twice
        assert mock_export_manager.create_export_task.call_count == 2
    
    def test_list_export_tasks(self, client_with_mock_export_manager, mock_export_manager):
        """Test listing export tasks via API."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        # Create mock tasks
        task1 = ExportTask(
            task_id="task-1",
            request=Mock(),
            status=ExportStatus.COMPLETED,
            created_at=datetime.utcnow()
        )
        task2 = ExportTask(
            task_id="task-2",
            request=Mock(),
            status=ExportStatus.RUNNING,
            created_at=datetime.utcnow()
        )
        
        mock_export_manager.tasks = {"task-1": task1, "task-2": task2}
        
        response = client_with_mock_export_manager.get("/api/v1/export/tasks")
        
        assert response.status_code == 200
        data = response.json()
        
        assert len(data) == 2
        assert any(task["task_id"] == "task-1" for task in data)
        assert any(task["task_id"] == "task-2" for task in data)
    
    def test_list_export_tasks_with_status_filter(self, client_with_mock_export_manager, mock_export_manager):
        """Test listing export tasks with status filter."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        # Create mock tasks with different statuses
        task1 = ExportTask(
            task_id="task-1",
            request=Mock(),
            status=ExportStatus.COMPLETED,
            created_at=datetime.utcnow()
        )
        task2 = ExportTask(
            task_id="task-2",
            request=Mock(),
            status=ExportStatus.RUNNING,
            created_at=datetime.utcnow()
        )
        
        mock_export_manager.tasks = {"task-1": task1, "task-2": task2}
        
        response = client_with_mock_export_manager.get("/api/v1/export/tasks?status=completed")
        
        assert response.status_code == 200
        data = response.json()
        
        assert len(data) == 1
        assert data[0]["task_id"] == "task-1"
        assert data[0]["status"] == "completed"
    
    def test_cleanup_old_exports(self, client_with_mock_export_manager, mock_export_manager):
        """Test cleaning up old exports via API."""
        mock_export_manager.cleanup_old_exports.return_value = 5
        
        response = client_with_mock_export_manager.delete("/api/v1/export/cleanup?max_age_days=7")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "Cleaned up 5 old export files" in data["message"]
        assert data["max_age_days"] == 7
        
        mock_export_manager.cleanup_old_exports.assert_called_once_with(7)
    
    def test_get_supported_formats(self, client_with_mock_export_manager):
        """Test getting supported export formats."""
        response = client_with_mock_export_manager.get("/api/v1/export/formats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert isinstance(data, list)
        assert "json" in data
        assert "xml" in data
        assert "csv" in data
    
    def test_get_export_statistics(self, client_with_mock_export_manager, mock_export_manager):
        """Test getting export statistics via API."""
        from taxonomy_kb.core.export_manager import ExportTask
        
        # Create mock tasks with different statuses
        completed_task = ExportTask(
            task_id="completed-task",
            request=Mock(),
            status=ExportStatus.COMPLETED,
            created_at=datetime.utcnow(),
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            file_size=1024
        )
        failed_task = ExportTask(
            task_id="failed-task",
            request=Mock(),
            status=ExportStatus.FAILED,
            created_at=datetime.utcnow()
        )
        running_task = ExportTask(
            task_id="running-task",
            request=Mock(),
            status=ExportStatus.RUNNING,
            created_at=datetime.utcnow()
        )
        
        mock_export_manager.tasks = {
            "completed-task": completed_task,
            "failed-task": failed_task,
            "running-task": running_task
        }
        
        response = client_with_mock_export_manager.get("/api/v1/export/statistics")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total_tasks"] == 3
        assert data["completed_tasks"] == 1
        assert data["failed_tasks"] == 1
        assert data["running_tasks"] == 1
        assert data["pending_tasks"] == 0
        assert data["success_rate"] > 0
        assert data["total_exported_size_bytes"] == 1024
        assert data["active_tasks"] == 1
    
    def test_transform_data_format(self, client_with_mock_export_manager):
        """Test data format transformation via API."""
        response = client_with_mock_export_manager.post(
            "/api/v1/export/transform",
            json={
                "source_format": "json",
                "target_format": "csv",
                "source_file_path": "/exports/test.json",
                "transformation_options": {
                    "flatten_hierarchies": True
                }
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] is True
        assert data["source_file"] == "/exports/test.json"
        assert data["target_file"] == "/exports/test.csv"
    
    def test_invalid_export_format(self, client_with_mock_export_manager):
        """Test creating export task with invalid format."""
        response = client_with_mock_export_manager.post(
            "/api/v1/export/",
            json={
                "format": "invalid_format",
                "include_concepts": True
            }
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_invalid_status_filter(self, client_with_mock_export_manager, mock_export_manager):
        """Test listing tasks with invalid status filter."""
        mock_export_manager.tasks = {}
        
        response = client_with_mock_export_manager.get("/api/v1/export/tasks?status=invalid_status")
        
        assert response.status_code == 400
        assert "Invalid status" in response.json()["detail"]


class TestExportAPIIntegration:
    """Integration tests for export API."""
    
    @pytest.mark.asyncio
    async def test_full_export_workflow(self, temp_export_dir):
        """Test a complete export workflow."""
        # This would be a more comprehensive integration test
        # that tests the full workflow from API request to file generation
        # For now, we'll skip this as it requires a full database setup
        pass