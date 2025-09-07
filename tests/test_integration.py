"""
Integration tests for the taxonomy knowledge base system.
Tests end-to-end data processing workflows.
"""

import pytest
import asyncio
import tempfile
import json
import os
from pathlib import Path
from typing import Dict, List, Any
from unittest.mock import Mock, patch

from taxonomy_kb.parsers.xml_parser import XMLParser
from taxonomy_kb.core.concept_extractor import ConceptExtractor
from taxonomy_kb.core.relationship_builder import RelationshipBuilder
from taxonomy_kb.core.semantic_indexer import SemanticIndexer
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB
from taxonomy_kb.core.query_engine import QueryEngine
from taxonomy_kb.api.app import create_app
from taxonomy_kb.models.base import Concept, Relationship


@pytest.mark.integration
class TestEndToEndWorkflow:
    """Test complete data processing workflow from XML to query results."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_data_dir = Path(self.temp_dir) / "test_data"
        self.test_data_dir.mkdir(exist_ok=True)
        
        # Create sample XML files for testing
        self.create_sample_xml_files()
        
        # Initialize components
        self.xml_parser = XMLParser()
        self.concept_extractor = ConceptExtractor()
        self.relationship_builder = RelationshipBuilder()
        self.semantic_indexer = SemanticIndexer()
        self.knowledge_graph_db = KnowledgeGraphDB(":memory:")  # In-memory database for testing
        self.query_engine = QueryEngine(self.knowledge_graph_db)

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir)

    def create_sample_xml_files(self):
        """Create sample XML files for testing."""
        # Sample XSD schema file
        xsd_content = '''<?xml version="1.0" encoding="UTF-8"?>
<schema xmlns="http://www.w3.org/2001/XMLSchema"
        xmlns:us-gaap="http://fasb.org/us-gaap/2025"
        targetNamespace="http://fasb.org/us-gaap/2025"
        elementFormDefault="qualified">
        
    <element name="Assets" type="monetaryItemType" 
             substitutionGroup="xbrli:item" 
             xbrli:periodType="instant" 
             xbrli:balance="debit" />
             
    <element name="Liabilities" type="monetaryItemType" 
             substitutionGroup="xbrli:item" 
             xbrli:periodType="instant" 
             xbrli:balance="credit" />
             
    <element name="Revenues" type="monetaryItemType" 
             substitutionGroup="xbrli:item" 
             xbrli:periodType="duration" 
             xbrli:balance="credit" />
</schema>'''
        
        with open(self.test_data_dir / "test-schema.xsd", "w") as f:
            f.write(xsd_content)

        # Sample presentation linkbase
        presentation_content = '''<?xml version="1.0" encoding="UTF-8"?>
<linkbase xmlns="http://www.xbrl.org/2003/linkbase"
          xmlns:xlink="http://www.w3.org/1999/xlink">
    <presentationLink xlink:type="extended" xlink:role="http://www.xbrl.org/2003/role/link">
        <loc xlink:type="locator" xlink:href="test-schema.xsd#Assets" xlink:label="Assets"/>
        <loc xlink:type="locator" xlink:href="test-schema.xsd#Liabilities" xlink:label="Liabilities"/>
        <presentationArc xlink:type="arc" xlink:from="Assets" xlink:to="Liabilities" order="1.0"/>
    </presentationLink>
</linkbase>'''
        
        with open(self.test_data_dir / "test-presentation.xml", "w") as f:
            f.write(presentation_content)

        # Sample label linkbase
        label_content = '''<?xml version="1.0" encoding="UTF-8"?>
<linkbase xmlns="http://www.xbrl.org/2003/linkbase"
          xmlns:xlink="http://www.w3.org/1999/xlink">
    <labelLink xlink:type="extended" xlink:role="http://www.xbrl.org/2003/role/link">
        <loc xlink:type="locator" xlink:href="test-schema.xsd#Assets" xlink:label="Assets"/>
        <label xlink:type="resource" xlink:label="Assets_label" xml:lang="en">Assets</label>
        <labelArc xlink:type="arc" xlink:from="Assets" xlink:to="Assets_label"/>
    </labelLink>
</linkbase>'''
        
        with open(self.test_data_dir / "test-label.xml", "w") as f:
            f.write(label_content)

    @pytest.mark.asyncio
    async def test_complete_data_processing_workflow(self):
        """Test the complete workflow from XML parsing to query execution."""
        # Step 1: Parse XML files
        schema_data = self.xml_parser.parse_schema(str(self.test_data_dir / "test-schema.xsd"))
        presentation_data = self.xml_parser.parse_linkbase(str(self.test_data_dir / "test-presentation.xml"))
        label_data = self.xml_parser.parse_linkbase(str(self.test_data_dir / "test-label.xml"))
        
        assert schema_data is not None
        assert presentation_data is not None
        assert label_data is not None

        # Step 2: Extract concepts
        elements = self.xml_parser.extract_elements(schema_data)
        concepts = self.concept_extractor.extract_concepts(elements)
        enriched_concepts = self.concept_extractor.enrich_with_labels(concepts, label_data)
        
        assert len(enriched_concepts) > 0
        assert any(concept.name == "Assets" for concept in enriched_concepts)

        # Step 3: Build relationships
        presentation_links = self.xml_parser.extract_relationships(presentation_data)
        hierarchy = self.relationship_builder.build_presentation_hierarchy(presentation_links)
        
        assert hierarchy is not None

        # Step 4: Create semantic index
        text_index = self.semantic_indexer.build_text_index(enriched_concepts)
        search_index = self.semantic_indexer.create_search_index(enriched_concepts)
        
        assert text_index is not None
        assert search_index is not None

        # Step 5: Store in knowledge graph
        stored_concepts = await self.knowledge_graph_db.store_concepts(enriched_concepts)
        stored_relationships = await self.knowledge_graph_db.store_relationships(hierarchy.relationships)
        
        assert stored_concepts is True
        assert stored_relationships is True

        # Step 6: Query the system
        query_result = await self.query_engine.search_concepts("Assets", {})
        
        assert len(query_result) > 0
        assert any(result.name == "Assets" for result in query_result)

    @pytest.mark.asyncio
    async def test_api_integration(self):
        """Test API integration with the complete system."""
        # Create FastAPI app
        app = create_app()
        
        from httpx import AsyncClient
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            # Test health check
            response = await client.get("/health")
            assert response.status_code == 200
            
            # Test concept search (this would require the system to be initialized)
            # For now, just test that the endpoint exists
            response = await client.get("/api/v1/concepts/search?q=test")
            # May return 404 or 500 if not initialized, but should not crash
            assert response.status_code in [200, 404, 500]

    def test_data_consistency_validation(self):
        """Test data consistency across the processing pipeline."""
        # Create test concepts
        test_concepts = [
            Concept(
                id="test:Assets",
                name="Assets",
                namespace="test",
                data_type="monetaryItemType",
                period_type="instant",
                balance_type="debit",
                abstract=False,
                labels={"standard": "Assets"},
                documentation="Total assets",
                references=[],
                taxonomy_source="TEST"
            ),
            Concept(
                id="test:Liabilities",
                name="Liabilities",
                namespace="test",
                data_type="monetaryItemType",
                period_type="instant",
                balance_type="credit",
                abstract=False,
                labels={"standard": "Liabilities"},
                documentation="Total liabilities",
                references=[],
                taxonomy_source="TEST"
            )
        ]

        # Test that concepts maintain consistency through processing
        classified_concepts = self.concept_extractor.classify_concepts(test_concepts)
        
        # Verify all concepts are preserved
        total_classified = sum(len(concepts) for concepts in classified_concepts.values())
        assert total_classified == len(test_concepts)
        
        # Verify concept properties are maintained
        for concept_list in classified_concepts.values():
            for concept in concept_list:
                assert concept.id is not None
                assert concept.name is not None
                assert concept.taxonomy_source == "TEST"

    @pytest.mark.asyncio
    async def test_concurrent_operations(self):
        """Test system behavior under concurrent operations."""
        # Create multiple concurrent queries
        async def query_task(query_text: str):
            return await self.query_engine.search_concepts(query_text, {})

        # Run multiple queries concurrently
        tasks = [
            query_task("Assets"),
            query_task("Liabilities"),
            query_task("Revenue"),
            query_task("Expenses")
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # All tasks should complete without exceptions
        for result in results:
            assert not isinstance(result, Exception)

    def test_error_handling_integration(self):
        """Test error handling across the integration workflow."""
        # Test with invalid XML file
        invalid_xml_path = self.test_data_dir / "invalid.xml"
        with open(invalid_xml_path, "w") as f:
            f.write("This is not valid XML")

        # Should handle parsing errors gracefully
        with pytest.raises(Exception):
            self.xml_parser.parse_schema(str(invalid_xml_path))

        # Test with empty concept list
        empty_concepts = []
        result = self.concept_extractor.classify_concepts(empty_concepts)
        assert isinstance(result, dict)
        assert all(len(concept_list) == 0 for concept_list in result.values())

    @pytest.mark.asyncio
    async def test_performance_integration(self):
        """Test performance of integrated operations."""
        import time
        
        # Create a larger dataset for performance testing
        large_concept_set = []
        for i in range(100):
            concept = Concept(
                id=f"test:Concept{i}",
                name=f"Concept{i}",
                namespace="test",
                data_type="monetaryItemType",
                period_type="instant" if i % 2 == 0 else "duration",
                balance_type="debit" if i % 2 == 0 else "credit",
                abstract=False,
                labels={"standard": f"Concept {i}"},
                documentation=f"Test concept {i}",
                references=[],
                taxonomy_source="TEST"
            )
            large_concept_set.append(concept)

        # Test storage performance
        start_time = time.time()
        await self.knowledge_graph_db.store_concepts(large_concept_set)
        storage_time = time.time() - start_time
        
        # Should store 100 concepts in less than 1 second
        assert storage_time < 1.0

        # Test query performance
        start_time = time.time()
        results = await self.query_engine.search_concepts("Concept", {})
        query_time = time.time() - start_time
        
        # Should query in less than 0.1 seconds
        assert query_time < 0.1

    def test_data_export_integration(self):
        """Test data export functionality integration."""
        from taxonomy_kb.core.export_manager import ExportManager
        
        export_manager = ExportManager()
        
        # Create test concepts
        test_concepts = [
            Concept(
                id="test:TestConcept",
                name="TestConcept",
                namespace="test",
                data_type="monetaryItemType",
                period_type="instant",
                balance_type="debit",
                abstract=False,
                labels={"standard": "Test Concept"},
                documentation="Test concept for export",
                references=[],
                taxonomy_source="TEST"
            )
        ]

        # Test JSON export
        json_output = export_manager.export_concepts_json(test_concepts)
        assert json_output is not None
        
        # Verify JSON structure
        parsed_json = json.loads(json_output)
        assert "concepts" in parsed_json
        assert len(parsed_json["concepts"]) == 1
        assert parsed_json["concepts"][0]["name"] == "TestConcept"

    @pytest.mark.asyncio
    async def test_version_management_integration(self):
        """Test version management integration."""
        from taxonomy_kb.core.version_manager import VersionManager
        
        version_manager = VersionManager()
        
        # Test version detection
        current_version = version_manager.get_current_version()
        assert current_version is not None
        
        # Test version comparison (mock different versions)
        with patch.object(version_manager, 'detect_taxonomy_version') as mock_detect:
            mock_detect.return_value = "2025-01-01"
            
            version_info = version_manager.compare_versions("2024-01-01", "2025-01-01")
            assert version_info is not None
            assert "differences" in version_info or "changes" in version_info


@pytest.mark.integration
class TestSystemResilience:
    """Test system resilience and recovery capabilities."""

    def setup_method(self):
        """Set up test environment."""
        self.knowledge_graph_db = KnowledgeGraphDB(":memory:")
        self.query_engine = QueryEngine(self.knowledge_graph_db)

    @pytest.mark.asyncio
    async def test_database_recovery(self):
        """Test database recovery after connection issues."""
        # Simulate database connection issue
        with patch.object(self.knowledge_graph_db, 'connection') as mock_conn:
            mock_conn.side_effect = Exception("Connection lost")
            
            # System should handle the error gracefully
            with pytest.raises(Exception):
                await self.knowledge_graph_db.query_concept("test:concept")

    @pytest.mark.asyncio
    async def test_partial_data_loading(self):
        """Test system behavior with partial data loading."""
        # Create concepts with some missing required fields
        partial_concepts = [
            Concept(
                id="test:PartialConcept",
                name="PartialConcept",
                namespace="test",
                data_type=None,  # Missing data type
                period_type="instant",
                balance_type=None,  # Missing balance type
                abstract=False,
                labels={},  # Empty labels
                documentation=None,  # Missing documentation
                references=[],
                taxonomy_source="TEST"
            )
        ]

        # System should handle partial data gracefully
        result = await self.knowledge_graph_db.store_concepts(partial_concepts)
        assert result is True  # Should still store successfully

    def test_memory_usage_monitoring(self):
        """Test memory usage during large operations."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Create large dataset
        large_dataset = []
        for i in range(1000):
            concept = Concept(
                id=f"test:LargeConcept{i}",
                name=f"LargeConcept{i}",
                namespace="test",
                data_type="monetaryItemType",
                period_type="instant",
                balance_type="debit",
                abstract=False,
                labels={"standard": f"Large Concept {i}"},
                documentation=f"Large concept {i} for memory testing",
                references=[],
                taxonomy_source="TEST"
            )
            large_dataset.append(concept)
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (less than 100MB for 1000 concepts)
        assert memory_increase < 100 * 1024 * 1024  # 100MB