"""Export manager for taxonomy data export and integration functionality."""

import json
import csv
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional, Union, AsyncGenerator
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
import asyncio
import uuid
from datetime import datetime
import zipfile
import io
from concurrent.futures import ThreadPoolExecutor
import hashlib

from ..models.base import Concept, Relationship, CalculationRule, HierarchyNode
from ..storage.knowledge_graph_db import KnowledgeGraphDB
from ..core.exceptions import ExportError
from ..core.logging_config import get_logger

logger = get_logger('export_manager')


class ExportFormat(Enum):
    """Supported export formats."""
    JSON = "json"
    XML = "xml"
    CSV = "csv"
    XLSX = "xlsx"


class ExportStatus(Enum):
    """Export task status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ExportRequest:
    """Export request configuration."""
    format: ExportFormat
    include_concepts: bool = True
    include_relationships: bool = True
    include_calculations: bool = True
    include_hierarchies: bool = False
    concept_filters: Optional[Dict[str, Any]] = None
    relationship_filters: Optional[Dict[str, Any]] = None
    taxonomy_sources: Optional[List[str]] = None
    compress: bool = False
    chunk_size: int = 1000
    include_metadata: bool = True


@dataclass
class ExportTask:
    """Export task tracking."""
    task_id: str
    request: ExportRequest
    status: ExportStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = 0.0
    total_items: int = 0
    processed_items: int = 0
    error_message: Optional[str] = None
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None


@dataclass
class ExportResult:
    """Export operation result."""
    task_id: str
    success: bool
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    checksum: Optional[str] = None
    total_items: int = 0
    processing_time_ms: float = 0
    error_message: Optional[str] = None


class DataConverter:
    """Handles conversion between different data formats."""
    
    @staticmethod
    def concept_to_dict(concept: Concept) -> Dict[str, Any]:
        """Convert concept to dictionary."""
        data = asdict(concept)
        # Convert enums to strings
        if 'period_type' in data and hasattr(data['period_type'], 'value'):
            data['period_type'] = data['period_type'].value
        if 'balance_type' in data and data['balance_type'] and hasattr(data['balance_type'], 'value'):
            data['balance_type'] = data['balance_type'].value
        return data
    
    @staticmethod
    def relationship_to_dict(relationship: Relationship) -> Dict[str, Any]:
        """Convert relationship to dictionary."""
        data = asdict(relationship)
        if 'relationship_type' in data and hasattr(data['relationship_type'], 'value'):
            data['relationship_type'] = data['relationship_type'].value
        return data
    
    @staticmethod
    def calculation_rule_to_dict(rule: CalculationRule) -> Dict[str, Any]:
        """Convert calculation rule to dictionary."""
        return asdict(rule)
    
    @staticmethod
    def hierarchy_node_to_dict(node: HierarchyNode, include_children: bool = True) -> Dict[str, Any]:
        """Convert hierarchy node to dictionary."""
        data = {
            'concept': DataConverter.concept_to_dict(node.concept),
            'level': node.level,
            'order': node.order,
            'path': node.get_path()
        }
        
        if include_children and node.children:
            data['children'] = [
                DataConverter.hierarchy_node_to_dict(child, include_children)
                for child in node.children
            ]
        
        return data


class JSONExporter:
    """JSON format exporter."""
    
    @staticmethod
    async def export_concepts(concepts: List[Concept], output_path: str) -> None:
        """Export concepts to JSON format."""
        data = {
            'metadata': {
                'export_type': 'concepts',
                'timestamp': datetime.utcnow().isoformat(),
                'count': len(concepts)
            },
            'concepts': [DataConverter.concept_to_dict(concept) for concept in concepts]
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    async def export_relationships(relationships: List[Relationship], output_path: str) -> None:
        """Export relationships to JSON format."""
        data = {
            'metadata': {
                'export_type': 'relationships',
                'timestamp': datetime.utcnow().isoformat(),
                'count': len(relationships)
            },
            'relationships': [DataConverter.relationship_to_dict(rel) for rel in relationships]
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    async def export_calculation_rules(rules: List[CalculationRule], output_path: str) -> None:
        """Export calculation rules to JSON format."""
        data = {
            'metadata': {
                'export_type': 'calculation_rules',
                'timestamp': datetime.utcnow().isoformat(),
                'count': len(rules)
            },
            'calculation_rules': [DataConverter.calculation_rule_to_dict(rule) for rule in rules]
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    async def export_combined(
        concepts: List[Concept],
        relationships: List[Relationship],
        calculation_rules: List[CalculationRule],
        output_path: str
    ) -> None:
        """Export combined data to JSON format."""
        data = {
            'metadata': {
                'export_type': 'combined',
                'timestamp': datetime.utcnow().isoformat(),
                'counts': {
                    'concepts': len(concepts),
                    'relationships': len(relationships),
                    'calculation_rules': len(calculation_rules)
                }
            },
            'concepts': [DataConverter.concept_to_dict(concept) for concept in concepts],
            'relationships': [DataConverter.relationship_to_dict(rel) for rel in relationships],
            'calculation_rules': [DataConverter.calculation_rule_to_dict(rule) for rule in calculation_rules]
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


class XMLExporter:
    """XML format exporter."""
    
    @staticmethod
    async def export_concepts(concepts: List[Concept], output_path: str) -> None:
        """Export concepts to XML format."""
        root = ET.Element('taxonomy_export')
        metadata = ET.SubElement(root, 'metadata')
        ET.SubElement(metadata, 'export_type').text = 'concepts'
        ET.SubElement(metadata, 'timestamp').text = datetime.utcnow().isoformat()
        ET.SubElement(metadata, 'count').text = str(len(concepts))
        
        concepts_elem = ET.SubElement(root, 'concepts')
        
        for concept in concepts:
            concept_elem = ET.SubElement(concepts_elem, 'concept')
            concept_data = DataConverter.concept_to_dict(concept)
            
            for key, value in concept_data.items():
                if value is not None:
                    if isinstance(value, dict):
                        dict_elem = ET.SubElement(concept_elem, key)
                        for k, v in value.items():
                            ET.SubElement(dict_elem, k).text = str(v) if v is not None else ''
                    elif isinstance(value, list):
                        list_elem = ET.SubElement(concept_elem, key)
                        for item in value:
                            if isinstance(item, dict):
                                item_elem = ET.SubElement(list_elem, 'item')
                                for k, v in item.items():
                                    ET.SubElement(item_elem, k).text = str(v) if v is not None else ''
                            else:
                                ET.SubElement(list_elem, 'item').text = str(item)
                    else:
                        ET.SubElement(concept_elem, key).text = str(value)
        
        tree = ET.ElementTree(root)
        tree.write(output_path, encoding='utf-8', xml_declaration=True)
    
    @staticmethod
    async def export_relationships(relationships: List[Relationship], output_path: str) -> None:
        """Export relationships to XML format."""
        root = ET.Element('taxonomy_export')
        metadata = ET.SubElement(root, 'metadata')
        ET.SubElement(metadata, 'export_type').text = 'relationships'
        ET.SubElement(metadata, 'timestamp').text = datetime.utcnow().isoformat()
        ET.SubElement(metadata, 'count').text = str(len(relationships))
        
        relationships_elem = ET.SubElement(root, 'relationships')
        
        for relationship in relationships:
            rel_elem = ET.SubElement(relationships_elem, 'relationship')
            rel_data = DataConverter.relationship_to_dict(relationship)
            
            for key, value in rel_data.items():
                if value is not None:
                    ET.SubElement(rel_elem, key).text = str(value)
        
        tree = ET.ElementTree(root)
        tree.write(output_path, encoding='utf-8', xml_declaration=True)


class CSVExporter:
    """CSV format exporter."""
    
    @staticmethod
    async def export_concepts(concepts: List[Concept], output_path: str) -> None:
        """Export concepts to CSV format."""
        if not concepts:
            return
        
        # Flatten concept data for CSV
        fieldnames = [
            'id', 'name', 'namespace', 'data_type', 'period_type', 'balance_type',
            'abstract', 'nillable', 'taxonomy_source', 'substitution_group', 'type_name',
            'documentation', 'standard_label', 'verbose_label', 'terse_label'
        ]
        
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for concept in concepts:
                row = {
                    'id': concept.id,
                    'name': concept.name,
                    'namespace': concept.namespace,
                    'data_type': concept.data_type,
                    'period_type': concept.period_type.value if concept.period_type else '',
                    'balance_type': concept.balance_type.value if concept.balance_type else '',
                    'abstract': concept.abstract,
                    'nillable': concept.nillable,
                    'taxonomy_source': concept.taxonomy_source,
                    'substitution_group': concept.substitution_group or '',
                    'type_name': concept.type_name or '',
                    'documentation': concept.documentation or '',
                    'standard_label': concept.labels.get('http://www.xbrl.org/2003/role/label', ''),
                    'verbose_label': concept.labels.get('http://www.xbrl.org/2003/role/verboseLabel', ''),
                    'terse_label': concept.labels.get('http://www.xbrl.org/2003/role/terseLabel', '')
                }
                writer.writerow(row)
    
    @staticmethod
    async def export_relationships(relationships: List[Relationship], output_path: str) -> None:
        """Export relationships to CSV format."""
        if not relationships:
            return
        
        fieldnames = [
            'from_concept', 'to_concept', 'relationship_type', 'role',
            'order', 'weight', 'preferred_label', 'use', 'priority'
        ]
        
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for relationship in relationships:
                row = {
                    'from_concept': relationship.from_concept,
                    'to_concept': relationship.to_concept,
                    'relationship_type': relationship.relationship_type.value,
                    'role': relationship.role,
                    'order': relationship.order,
                    'weight': relationship.weight or '',
                    'preferred_label': relationship.preferred_label or '',
                    'use': relationship.use,
                    'priority': relationship.priority
                }
                writer.writerow(row)


class ExportManager:
    """Main export manager class."""
    
    def __init__(self, db: KnowledgeGraphDB, export_dir: str = "exports"):
        self.db = db
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(exist_ok=True)
        self.tasks: Dict[str, ExportTask] = {}
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def create_export_task(self, request: ExportRequest) -> str:
        """Create a new export task."""
        task_id = str(uuid.uuid4())
        task = ExportTask(
            task_id=task_id,
            request=request,
            status=ExportStatus.PENDING,
            created_at=datetime.utcnow()
        )
        
        self.tasks[task_id] = task
        logger.info(f"Created export task {task_id}")
        
        # Start the export process asynchronously
        asyncio.create_task(self._execute_export_task(task))
        
        return task_id
    
    async def get_task_status(self, task_id: str) -> Optional[ExportTask]:
        """Get the status of an export task."""
        return self.tasks.get(task_id)
    
    async def cancel_task(self, task_id: str) -> bool:
        """Cancel an export task."""
        task = self.tasks.get(task_id)
        if task and task.status in [ExportStatus.PENDING, ExportStatus.RUNNING]:
            task.status = ExportStatus.CANCELLED
            logger.info(f"Cancelled export task {task_id}")
            return True
        return False
    
    async def _execute_export_task(self, task: ExportTask) -> None:
        """Execute an export task."""
        try:
            task.status = ExportStatus.RUNNING
            task.started_at = datetime.utcnow()
            
            logger.info(f"Starting export task {task.task_id}")
            
            # Determine output file path
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"taxonomy_export_{timestamp}_{task.task_id[:8]}.{task.request.format.value}"
            output_path = self.export_dir / filename
            
            # Count total items for progress tracking
            total_items = 0
            if task.request.include_concepts:
                concept_count = await self._count_concepts(task.request.concept_filters, task.request.taxonomy_sources)
                total_items += concept_count
            
            if task.request.include_relationships:
                rel_count = await self._count_relationships(task.request.relationship_filters, task.request.taxonomy_sources)
                total_items += rel_count
            
            if task.request.include_calculations:
                calc_count = await self._count_calculation_rules(task.request.taxonomy_sources)
                total_items += calc_count
            
            task.total_items = total_items
            
            # Export data based on format
            if task.request.format == ExportFormat.JSON:
                await self._export_json(task, str(output_path))
                final_path = output_path
            elif task.request.format == ExportFormat.XML:
                await self._export_xml(task, str(output_path))
                final_path = output_path
            elif task.request.format == ExportFormat.CSV:
                await self._export_csv(task, str(output_path))
                # For CSV, the actual file is a zip file
                final_path = Path(str(output_path).replace('.csv', '.zip'))
            else:
                raise ExportError(f"Unsupported export format: {task.request.format}")
            
            # Compress if requested (only for non-CSV formats, as CSV already creates a zip)
            if task.request.compress and task.request.format != ExportFormat.CSV:
                compressed_path = str(final_path) + ".zip"
                await self._compress_file(str(final_path), compressed_path)
                final_path = Path(compressed_path)
            
            # Calculate file size and checksum
            file_size = final_path.stat().st_size
            checksum = await self._calculate_checksum(str(final_path))
            
            # Update task completion
            task.status = ExportStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            task.file_path = str(final_path)
            task.file_size = file_size
            task.checksum = checksum
            task.progress = 100.0
            
            logger.info(f"Completed export task {task.task_id}")
            
        except Exception as e:
            task.status = ExportStatus.FAILED
            task.error_message = str(e)
            task.completed_at = datetime.utcnow()
            logger.error(f"Export task {task.task_id} failed: {e}")
    
    async def _export_json(self, task: ExportTask, output_path: str) -> None:
        """Export data in JSON format."""
        concepts = []
        relationships = []
        calculation_rules = []
        
        processed = 0
        
        if task.request.include_concepts:
            concepts = await self._fetch_concepts(task.request.concept_filters, task.request.taxonomy_sources)
            processed += len(concepts)
            task.processed_items = processed
            task.progress = (processed / task.total_items) * 100 if task.total_items > 0 else 0
        
        if task.request.include_relationships:
            relationships = await self._fetch_relationships(task.request.relationship_filters, task.request.taxonomy_sources)
            processed += len(relationships)
            task.processed_items = processed
            task.progress = (processed / task.total_items) * 100 if task.total_items > 0 else 0
        
        if task.request.include_calculations:
            calculation_rules = await self._fetch_calculation_rules(task.request.taxonomy_sources)
            processed += len(calculation_rules)
            task.processed_items = processed
            task.progress = (processed / task.total_items) * 100 if task.total_items > 0 else 0
        
        await JSONExporter.export_combined(concepts, relationships, calculation_rules, output_path)
    
    async def _export_xml(self, task: ExportTask, output_path: str) -> None:
        """Export data in XML format."""
        # For XML, we'll export concepts only for now
        if task.request.include_concepts:
            concepts = await self._fetch_concepts(task.request.concept_filters, task.request.taxonomy_sources)
            await XMLExporter.export_concepts(concepts, output_path)
            task.processed_items = len(concepts)
            task.progress = 100.0
    
    async def _export_csv(self, task: ExportTask, output_path: str) -> None:
        """Export data in CSV format."""
        # For CSV, create separate files for different data types
        base_path = Path(output_path)
        base_name = base_path.stem
        base_dir = base_path.parent
        
        processed = 0
        csv_files_created = []
        
        if task.request.include_concepts:
            concepts = await self._fetch_concepts(task.request.concept_filters, task.request.taxonomy_sources)
            if concepts:
                concepts_path = base_dir / f"{base_name}_concepts.csv"
                await CSVExporter.export_concepts(concepts, str(concepts_path))
                csv_files_created.append(concepts_path)
            processed += len(concepts)
            task.processed_items = processed
            task.progress = (processed / task.total_items) * 100 if task.total_items > 0 else 0
        
        if task.request.include_relationships:
            relationships = await self._fetch_relationships(task.request.relationship_filters, task.request.taxonomy_sources)
            if relationships:
                relationships_path = base_dir / f"{base_name}_relationships.csv"
                await CSVExporter.export_relationships(relationships, str(relationships_path))
                csv_files_created.append(relationships_path)
            processed += len(relationships)
            task.processed_items = processed
            task.progress = (processed / task.total_items) * 100 if task.total_items > 0 else 0
        
        if task.request.include_calculations:
            calculation_rules = await self._fetch_calculation_rules(task.request.taxonomy_sources)
            if calculation_rules:
                calc_path = base_dir / f"{base_name}_calculations.csv"
                # Create a simple CSV for calculation rules
                import csv
                with open(calc_path, 'w', newline='', encoding='utf-8') as csvfile:
                    fieldnames = ['parent_concept', 'child_concepts', 'weights', 'role']
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                    writer.writeheader()
                    
                    for rule in calculation_rules:
                        writer.writerow({
                            'parent_concept': rule.parent_concept,
                            'child_concepts': ','.join(rule.child_concepts),
                            'weights': json.dumps(rule.weights),
                            'role': rule.role
                        })
                csv_files_created.append(calc_path)
            processed += len(calculation_rules)
            task.processed_items = processed
            task.progress = (processed / task.total_items) * 100 if task.total_items > 0 else 0
        
        # Create a zip file containing all CSV files
        zip_path = str(base_path).replace('.csv', '.zip')
        
        if csv_files_created:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for csv_file in csv_files_created:
                    zipf.write(csv_file, csv_file.name)
                    csv_file.unlink()  # Remove individual CSV files
        else:
            # If no CSV files were created, create an empty zip
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Add a placeholder file
                zipf.writestr("no_data.txt", "No data was exported based on the current filters.")
        
        # Don't update task.file_path here - it will be set in the main export method
    
    async def _fetch_concepts(self, filters: Optional[Dict[str, Any]], taxonomy_sources: Optional[List[str]]) -> List[Concept]:
        """Fetch concepts from database."""
        filter_dict = filters or {}
        if taxonomy_sources:
            filter_dict['taxonomy_source'] = taxonomy_sources
        
        return self.db.query_concepts(filter_dict, limit=None)
    
    async def _fetch_relationships(self, filters: Optional[Dict[str, Any]], taxonomy_sources: Optional[List[str]]) -> List[Relationship]:
        """Fetch relationships from database."""
        # This would need to be implemented in the database layer
        return self.db.get_all_relationships(filters, taxonomy_sources)
    
    async def _fetch_calculation_rules(self, taxonomy_sources: Optional[List[str]]) -> List[CalculationRule]:
        """Fetch calculation rules from database."""
        # This would need to be implemented in the database layer
        return self.db.get_all_calculation_rules(taxonomy_sources)
    
    async def _count_concepts(self, filters: Optional[Dict[str, Any]], taxonomy_sources: Optional[List[str]]) -> int:
        """Count concepts matching filters."""
        filter_dict = filters or {}
        if taxonomy_sources:
            filter_dict['taxonomy_source'] = taxonomy_sources
        
        return self.db.count_concepts(filter_dict)
    
    async def _count_relationships(self, filters: Optional[Dict[str, Any]], taxonomy_sources: Optional[List[str]]) -> int:
        """Count relationships matching filters."""
        return self.db.count_relationships(filters, taxonomy_sources)
    
    async def _count_calculation_rules(self, taxonomy_sources: Optional[List[str]]) -> int:
        """Count calculation rules."""
        return self.db.count_calculation_rules(taxonomy_sources)
    
    async def _compress_file(self, input_path: str, output_path: str) -> None:
        """Compress a file using ZIP."""
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(input_path, Path(input_path).name)
        
        # Remove the original file
        Path(input_path).unlink()
    
    async def _calculate_checksum(self, file_path: str) -> str:
        """Calculate SHA-256 checksum of a file."""
        hash_sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()
    
    async def validate_export_integrity(self, task_id: str) -> Dict[str, Any]:
        """Validate the integrity of an exported file."""
        task = self.tasks.get(task_id)
        if not task or task.status != ExportStatus.COMPLETED:
            return {"valid": False, "error": "Task not found or not completed"}
        
        if not task.file_path or not Path(task.file_path).exists():
            return {"valid": False, "error": "Export file not found"}
        
        # Recalculate checksum
        current_checksum = await self._calculate_checksum(task.file_path)
        
        # Check file size
        current_size = Path(task.file_path).stat().st_size
        
        return {
            "valid": current_checksum == task.checksum and current_size == task.file_size,
            "original_checksum": task.checksum,
            "current_checksum": current_checksum,
            "original_size": task.file_size,
            "current_size": current_size
        }
    
    def cleanup_old_exports(self, max_age_days: int = 7) -> int:
        """Clean up old export files."""
        cutoff_time = datetime.utcnow().timestamp() - (max_age_days * 24 * 3600)
        cleaned_count = 0
        
        for file_path in self.export_dir.glob("*"):
            if file_path.is_file() and file_path.stat().st_mtime < cutoff_time:
                try:
                    file_path.unlink()
                    cleaned_count += 1
                    logger.info(f"Cleaned up old export file: {file_path}")
                except Exception as e:
                    logger.error(f"Failed to clean up file {file_path}: {e}")
        
        # Also clean up old task records
        task_ids_to_remove = []
        for task_id, task in self.tasks.items():
            if task.created_at.timestamp() < cutoff_time:
                task_ids_to_remove.append(task_id)
        
        for task_id in task_ids_to_remove:
            del self.tasks[task_id]
        
        return cleaned_count