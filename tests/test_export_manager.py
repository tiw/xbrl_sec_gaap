"""Tests for export manager functionality."""

import pytest
import asyncio
import json
import tempfile
import shutil
from pathlib import Path
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from taxonomy_kb.core.export_manager import (
    ExportManager, ExportRequest, ExportFormat, ExportStatus,
    DataConverter, JSONExporter, XMLExporter, CSVExporter
)
from taxonomy_kb.models.base import Concept, Relationship, CalculationRule, PeriodType, BalanceType, RelationshipType
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB


@pytest.fixture
def sample_concepts():
    """Create sample concepts for testing."""
    return [
        Concept(
            id="gaap:Assets",
            name="Assets",
            namespace="http://fasb.org/us-gaap/2025",
            data_type="monetary",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            abstract=False,
            taxonomy_source="GAAP",
            labels={"standard": "Assets", "terse": "Assets"}
        ),
        Concept(
            id="gaap:Liabilities",
            name="Liabilities",
            namespace="http://fasb.org/us-gaap/2025",
            data_type="monetary",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.CREDIT,
            abstract=False,
            taxonomy_source="GAAP",
            labels={"standard": "Liabilities", "terse": "Liabilities"}
        )
    ]


@pytest.fixture
def sample_relationships():
    """Create sample relationships for testing."""
    return [
        Relationship(
            from_concept="gaap:BalanceSheet",
            to_concept="gaap:Assets",
            relationship_type=RelationshipType.PARENT_CHILD,
            role="http://www.xbrl.org/2003/role/link",
            order=1.0
        ),
        Relationship(
            from_concept="gaap:BalanceSheet",
            to_concept="gaap:Liabilities",
            relationship_type=RelationshipType.PARENT_CHILD,
            role="http://www.xbrl.org/2003/role/link",
            order=2.0
        )
    ]


@pytest.fixture
def sample_calculation_rules():
    """Create sample calculation rules for testing."""
    return [
        CalculationRule(
            parent_concept="gaap:Assets",
            child_concepts=["gaap:CurrentAssets", "gaap:NoncurrentAssets"],
            weights={"gaap:CurrentAssets": 1.0, "gaap:NoncurrentAssets": 1.0},
            role="http://www.xbrl.org/2003/role/link"
        )
    ]


@pytest.fixture
def mock_db():
    """Create a mock database."""
    db = Mock(spec=KnowledgeGraphDB)
    db.query_concepts = Mock(return_value=[])
    db.get_all_relationships = Mock(return_value=[])
    db.get_all_calculation_rules = Mock(return_value=[])
    db.count_concepts = Mock(return_value=0)
    db.count_relationships = Mock(return_value=0)
    db.count_calculation_rules = Mock(return_value=0)
    return db


@pytest.fixture
def temp_export_dir():
    """Create a temporary export directory."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir)


class TestDataConverter:
    """Test data converter functionality."""
    
    def test_concept_to_dict(self, sample_concepts):
        """Test concept to dictionary conversion."""
        concept = sample_concepts[0]
        result = DataConverter.concept_to_dict(concept)
        
        assert result['id'] == concept.id
        assert result['name'] == concept.name
        assert result['period_type'] == concept.period_type.value
        assert result['balance_type'] == concept.balance_type.value
        assert result['labels'] == concept.labels
    
    def test_relationship_to_dict(self, sample_relationships):
        """Test relationship to dictionary conversion."""
        relationship = sample_relationships[0]
        result = DataConverter.relationship_to_dict(relationship)
        
        assert result['from_concept'] == relationship.from_concept
        assert result['to_concept'] == relationship.to_concept
        assert result['relationship_type'] == relationship.relationship_type.value
        assert result['role'] == relationship.role
    
    def test_calculation_rule_to_dict(self, sample_calculation_rules):
        """Test calculation rule to dictionary conversion."""
        rule = sample_calculation_rules[0]
        result = DataConverter.calculation_rule_to_dict(rule)
        
        assert result['parent_concept'] == rule.parent_concept
        assert result['child_concepts'] == rule.child_concepts
        assert result['weights'] == rule.weights
        assert result['role'] == rule.role


class TestJSONExporter:
    """Test JSON exporter functionality."""
    
    @pytest.mark.asyncio
    async def test_export_concepts(self, sample_concepts, temp_export_dir):
        """Test exporting concepts to JSON."""
        output_path = Path(temp_export_dir) / "concepts.json"
        
        await JSONExporter.export_concepts(sample_concepts, str(output_path))
        
        assert output_path.exists()
        
        with open(output_path, 'r') as f:
            data = json.load(f)
        
        assert data['metadata']['export_type'] == 'concepts'
        assert data['metadata']['count'] == len(sample_concepts)
        assert len(data['concepts']) == len(sample_concepts)
        assert data['concepts'][0]['id'] == sample_concepts[0].id
    
    @pytest.mark.asyncio
    async def test_export_relationships(self, sample_relationships, temp_export_dir):
        """Test exporting relationships to JSON."""
        output_path = Path(temp_export_dir) / "relationships.json"
        
        await JSONExporter.export_relationships(sample_relationships, str(output_path))
        
        assert output_path.exists()
        
        with open(output_path, 'r') as f:
            data = json.load(f)
        
        assert data['metadata']['export_type'] == 'relationships'
        assert data['metadata']['count'] == len(sample_relationships)
        assert len(data['relationships']) == len(sample_relationships)
    
    @pytest.mark.asyncio
    async def test_export_combined(self, sample_concepts, sample_relationships, 
                                 sample_calculation_rules, temp_export_dir):
        """Test exporting combined data to JSON."""
        output_path = Path(temp_export_dir) / "combined.json"
        
        await JSONExporter.export_combined(
            sample_concepts, sample_relationships, sample_calculation_rules, str(output_path)
        )
        
        assert output_path.exists()
        
        with open(output_path, 'r') as f:
            data = json.load(f)
        
        assert data['metadata']['export_type'] == 'combined'
        assert len(data['concepts']) == len(sample_concepts)
        assert len(data['relationships']) == len(sample_relationships)
        assert len(data['calculation_rules']) == len(sample_calculation_rules)


class TestXMLExporter:
    """Test XML exporter functionality."""
    
    @pytest.mark.asyncio
    async def test_export_concepts(self, sample_concepts, temp_export_dir):
        """Test exporting concepts to XML."""
        output_path = Path(temp_export_dir) / "concepts.xml"
        
        await XMLExporter.export_concepts(sample_concepts, str(output_path))
        
        assert output_path.exists()
        
        # Basic check that it's valid XML
        import xml.etree.ElementTree as ET
        tree = ET.parse(output_path)
        root = tree.getroot()
        
        assert root.tag == 'taxonomy_export'
        assert root.find('metadata/export_type').text == 'concepts'
        assert root.find('metadata/count').text == str(len(sample_concepts))
        
        concepts_elem = root.find('concepts')
        assert len(concepts_elem.findall('concept')) == len(sample_concepts)


class TestCSVExporter:
    """Test CSV exporter functionality."""
    
    @pytest.mark.asyncio
    async def test_export_concepts(self, sample_concepts, temp_export_dir):
        """Test exporting concepts to CSV."""
        output_path = Path(temp_export_dir) / "concepts.csv"
        
        await CSVExporter.export_concepts(sample_concepts, str(output_path))
        
        assert output_path.exists()
        
        import csv
        with open(output_path, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        
        assert len(rows) == len(sample_concepts)
        assert rows[0]['id'] == sample_concepts[0].id
        assert rows[0]['name'] == sample_concepts[0].name
    
    @pytest.mark.asyncio
    async def test_export_relationships(self, sample_relationships, temp_export_dir):
        """Test exporting relationships to CSV."""
        output_path = Path(temp_export_dir) / "relationships.csv"
        
        await CSVExporter.export_relationships(sample_relationships, str(output_path))
        
        assert output_path.exists()
        
        import csv
        with open(output_path, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        
        assert len(rows) == len(sample_relationships)
        assert rows[0]['from_concept'] == sample_relationships[0].from_concept


class TestExportManager:
    """Test export manager functionality."""
    
    @pytest.mark.asyncio
    async def test_create_export_task(self, mock_db, temp_export_dir):
        """Test creating an export task."""
        manager = ExportManager(mock_db, temp_export_dir)
        
        request = ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            include_relationships=False,
            include_calculations=False
        )
        
        task_id = await manager.create_export_task(request)
        
        assert task_id is not None
        assert task_id in manager.tasks
        
        task = manager.tasks[task_id]
        assert task.status == ExportStatus.PENDING
        assert task.request.format == ExportFormat.JSON
    
    @pytest.mark.asyncio
    async def test_get_task_status(self, mock_db, temp_export_dir):
        """Test getting task status."""
        manager = ExportManager(mock_db, temp_export_dir)
        
        request = ExportRequest(format=ExportFormat.JSON)
        task_id = await manager.create_export_task(request)
        
        task = await manager.get_task_status(task_id)
        
        assert task is not None
        assert task.task_id == task_id
        assert task.status == ExportStatus.PENDING
    
    @pytest.mark.asyncio
    async def test_cancel_task(self, mock_db, temp_export_dir):
        """Test cancelling a task."""
        manager = ExportManager(mock_db, temp_export_dir)
        
        request = ExportRequest(format=ExportFormat.JSON)
        task_id = await manager.create_export_task(request)
        
        success = await manager.cancel_task(task_id)
        
        assert success is True
        
        task = await manager.get_task_status(task_id)
        assert task.status == ExportStatus.CANCELLED
    
    @pytest.mark.asyncio
    async def test_export_execution(self, mock_db, temp_export_dir, sample_concepts):
        """Test export task execution."""
        # Setup mock database to return sample data
        mock_db.query_concepts.return_value = sample_concepts
        mock_db.get_all_relationships.return_value = []
        mock_db.get_all_calculation_rules.return_value = []
        mock_db.count_concepts.return_value = len(sample_concepts)
        mock_db.count_relationships.return_value = 0
        mock_db.count_calculation_rules.return_value = 0
        
        manager = ExportManager(mock_db, temp_export_dir)
        
        request = ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            include_relationships=False,
            include_calculations=False
        )
        
        task_id = await manager.create_export_task(request)
        
        # Wait for task to complete (with timeout)
        max_wait = 10  # seconds
        waited = 0
        while waited < max_wait:
            task = await manager.get_task_status(task_id)
            if task.status in [ExportStatus.COMPLETED, ExportStatus.FAILED]:
                break
            await asyncio.sleep(0.1)
            waited += 0.1
        
        task = await manager.get_task_status(task_id)
        
        # Check that task completed successfully
        assert task.status == ExportStatus.COMPLETED
        assert task.file_path is not None
        assert Path(task.file_path).exists()
        assert task.file_size > 0
        assert task.checksum is not None
    
    @pytest.mark.asyncio
    async def test_validate_export_integrity(self, mock_db, temp_export_dir, sample_concepts):
        """Test export integrity validation."""
        # Setup mock database
        mock_db.query_concepts.return_value = sample_concepts
        mock_db.get_all_relationships.return_value = []
        mock_db.get_all_calculation_rules.return_value = []
        mock_db.count_concepts.return_value = len(sample_concepts)
        mock_db.count_relationships.return_value = 0
        mock_db.count_calculation_rules.return_value = 0
        
        manager = ExportManager(mock_db, temp_export_dir)
        
        request = ExportRequest(format=ExportFormat.JSON, include_concepts=True)
        task_id = await manager.create_export_task(request)
        
        # Wait for completion
        max_wait = 10
        waited = 0
        while waited < max_wait:
            task = await manager.get_task_status(task_id)
            if task.status == ExportStatus.COMPLETED:
                break
            await asyncio.sleep(0.1)
            waited += 0.1
        
        # Validate integrity
        validation_result = await manager.validate_export_integrity(task_id)
        
        assert validation_result['valid'] is True
        assert validation_result['original_checksum'] == validation_result['current_checksum']
        assert validation_result['original_size'] == validation_result['current_size']
    
    def test_cleanup_old_exports(self, mock_db, temp_export_dir):
        """Test cleanup of old export files."""
        manager = ExportManager(mock_db, temp_export_dir)
        
        # Create some old files
        old_file1 = Path(temp_export_dir) / "old_export1.json"
        old_file2 = Path(temp_export_dir) / "old_export2.json"
        
        old_file1.write_text('{"test": "data"}')
        old_file2.write_text('{"test": "data"}')
        
        # Modify file times to make them appear old
        import os
        old_time = datetime.utcnow().timestamp() - (8 * 24 * 3600)  # 8 days ago
        os.utime(old_file1, (old_time, old_time))
        os.utime(old_file2, (old_time, old_time))
        
        # Run cleanup
        cleaned_count = manager.cleanup_old_exports(max_age_days=7)
        
        assert cleaned_count == 2
        assert not old_file1.exists()
        assert not old_file2.exists()


@pytest.mark.asyncio
async def test_export_with_filters(mock_db, temp_export_dir):
    """Test export with concept filters."""
    # Setup mock to return filtered results
    filtered_concepts = [
        Concept(
            id="gaap:Assets",
            name="Assets",
            namespace="http://fasb.org/us-gaap/2025",
            data_type="monetary",
            period_type=PeriodType.INSTANT,
            balance_type=BalanceType.DEBIT,
            abstract=False,
            taxonomy_source="GAAP"
        )
    ]
    
    mock_db.query_concepts.return_value = filtered_concepts
    mock_db.count_concepts.return_value = 1
    mock_db.get_all_relationships.return_value = []
    mock_db.get_all_calculation_rules.return_value = []
    mock_db.count_relationships.return_value = 0
    mock_db.count_calculation_rules.return_value = 0
    
    manager = ExportManager(mock_db, temp_export_dir)
    
    request = ExportRequest(
        format=ExportFormat.JSON,
        include_concepts=True,
        concept_filters={"data_type": "monetary", "abstract": False},
        taxonomy_sources=["GAAP"]
    )
    
    task_id = await manager.create_export_task(request)
    
    # Wait for completion
    max_wait = 10
    waited = 0
    while waited < max_wait:
        task = await manager.get_task_status(task_id)
        if task.status in [ExportStatus.COMPLETED, ExportStatus.FAILED]:
            break
        await asyncio.sleep(0.1)
        waited += 0.1
    
    task = await manager.get_task_status(task_id)
    assert task.status == ExportStatus.COMPLETED
    
    # Verify that the database was called with correct filters
    mock_db.query_concepts.assert_called()
    call_args = mock_db.query_concepts.call_args[0]
    filters = call_args[0] if call_args else {}
    
    # The filters should include the taxonomy_sources
    assert 'taxonomy_source' in filters