#!/usr/bin/env python3
"""
数据集成和工作流示例
Data Integration and Workflow Examples
"""

import asyncio
import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import schedule
import time
from typing import List, Dict, Any

from taxonomy_kb.core.export_manager import ExportManager, ExportRequest, ExportFormat
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB


# ============================================================================
# 示例 1: 与外部系统集成 - External System Integration
# ============================================================================

class TaxonomyDataIntegrator:
    """分类标准数据集成器"""
    
    def __init__(self, db_path: str = "taxonomy.db", export_dir: str = "exports"):
        self.db = KnowledgeGraphDB(db_path)
        self.export_manager = ExportManager(self.db, export_dir)
    
    async def export_for_erp_system(self, erp_format: str = "csv") -> str:
        """为ERP系统导出数据"""
        print("📊 为ERP系统导出分类标准数据...")
        
        # ERP系统通常需要扁平化的CSV格式
        request = ExportRequest(
            format=ExportFormat.CSV,
            include_concepts=True,
            include_relationships=False,  # ERP通常不需要关系数据
            include_calculations=True,    # 需要计算规则
            taxonomy_sources=["GAAP"],
            concept_filters={
                "abstract": False,        # 只要具体概念
                "data_type": "monetary"   # 只要货币类型
            },
            compress=False  # ERP系统可能不支持压缩
        )
        
        task_id = await self.export_manager.create_export_task(request)
        task = await self._wait_for_completion(task_id)
        
        if task.status.value == 'completed':
            print(f"✅ ERP导出完成: {task.file_path}")
            return task.file_path
        else:
            raise Exception(f"ERP导出失败: {task.error_message}")
    
    async def export_for_bi_system(self) -> str:
        """为BI系统导出数据"""
        print("📈 为BI系统导出分类标准数据...")
        
        # BI系统需要完整的JSON格式数据
        request = ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            include_relationships=True,
            include_calculations=True,
            taxonomy_sources=["GAAP", "SRT"],
            compress=True,
            include_metadata=True
        )
        
        task_id = await self.export_manager.create_export_task(request)
        task = await self._wait_for_completion(task_id)
        
        if task.status.value == 'completed':
            print(f"✅ BI导出完成: {task.file_path}")
            return task.file_path
        else:
            raise Exception(f"BI导出失败: {task.error_message}")
    
    async def export_for_compliance_system(self) -> str:
        """为合规系统导出数据"""
        print("⚖️ 为合规系统导出分类标准数据...")
        
        # 合规系统需要XML格式，包含完整的元数据
        request = ExportRequest(
            format=ExportFormat.XML,
            include_concepts=True,
            include_relationships=True,
            include_calculations=True,
            taxonomy_sources=["GAAP", "SRT"],
            include_metadata=True
        )
        
        task_id = await self.export_manager.create_export_task(request)
        task = await self._wait_for_completion(task_id)
        
        if task.status.value == 'completed':
            print(f"✅ 合规导出完成: {task.file_path}")
            return task.file_path
        else:
            raise Exception(f"合规导出失败: {task.error_message}")
    
    async def _wait_for_completion(self, task_id: str, timeout: int = 300):
        """等待任务完成"""
        waited = 0
        while waited < timeout:
            task = await self.export_manager.get_task_status(task_id)
            if task.status.value in ['completed', 'failed']:
                return task
            await asyncio.sleep(1)
            waited += 1
        
        await self.export_manager.cancel_task(task_id)
        raise TimeoutError(f"任务 {task_id} 超时")


# ============================================================================
# 示例 2: 定期数据同步 - Scheduled Data Synchronization
# ============================================================================

class TaxonomyDataSynchronizer:
    """分类标准数据同步器"""
    
    def __init__(self):
        self.integrator = TaxonomyDataIntegrator()
        self.sync_history = []
    
    async def daily_sync(self):
        """每日数据同步"""
        print(f"🔄 开始每日数据同步 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        sync_record = {
            'timestamp': datetime.now(),
            'status': 'running',
            'exports': {}
        }
        
        try:
            # 同步到不同系统
            tasks = [
                ('ERP', self.integrator.export_for_erp_system()),
                ('BI', self.integrator.export_for_bi_system()),
                ('Compliance', self.integrator.export_for_compliance_system())
            ]
            
            for system_name, task in tasks:
                try:
                    file_path = await task
                    sync_record['exports'][system_name] = {
                        'status': 'success',
                        'file_path': file_path,
                        'timestamp': datetime.now()
                    }
                    print(f"✅ {system_name} 系统同步完成")
                except Exception as e:
                    sync_record['exports'][system_name] = {
                        'status': 'failed',
                        'error': str(e),
                        'timestamp': datetime.now()
                    }
                    print(f"❌ {system_name} 系统同步失败: {e}")
            
            sync_record['status'] = 'completed'
            print("✅ 每日数据同步完成")
            
        except Exception as e:
            sync_record['status'] = 'failed'
            sync_record['error'] = str(e)
            print(f"❌ 每日数据同步失败: {e}")
        
        self.sync_history.append(sync_record)
        
        # 保存同步历史
        self._save_sync_history()
    
    def _save_sync_history(self):
        """保存同步历史"""
        history_file = Path("sync_history.json")
        
        # 转换datetime对象为字符串
        serializable_history = []
        for record in self.sync_history:
            serializable_record = record.copy()
            serializable_record['timestamp'] = record['timestamp'].isoformat()
            
            for system, details in record.get('exports', {}).items():
                if 'timestamp' in details:
                    serializable_record['exports'][system]['timestamp'] = details['timestamp'].isoformat()
            
            serializable_history.append(serializable_record)
        
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(serializable_history, f, indent=2, ensure_ascii=False)
    
    def schedule_sync(self):
        """安排定期同步"""
        print("📅 安排定期数据同步...")
        
        # 每天凌晨2点执行同步
        schedule.every().day.at("02:00").do(lambda: asyncio.run(self.daily_sync()))
        
        # 每周一执行完整同步
        schedule.every().monday.at("01:00").do(lambda: asyncio.run(self.weekly_full_sync()))
        
        print("✅ 定期同步已安排")
        print("  - 每日同步: 02:00")
        print("  - 每周完整同步: 周一 01:00")
    
    async def weekly_full_sync(self):
        """每周完整同步"""
        print("🔄 开始每周完整数据同步...")
        
        # 执行完整的数据导出，包括所有分类标准
        request = ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            include_relationships=True,
            include_calculations=True,
            taxonomy_sources=None,  # 所有分类标准
            compress=True,
            include_metadata=True
        )
        
        task_id = await self.integrator.export_manager.create_export_task(request)
        task = await self.integrator._wait_for_completion(task_id)
        
        if task.status.value == 'completed':
            print(f"✅ 每周完整同步完成: {task.file_path}")
            
            # 清理旧文件
            cleaned = self.integrator.export_manager.cleanup_old_exports(max_age_days=30)
            print(f"🧹 清理了 {cleaned} 个旧文件")
        else:
            print(f"❌ 每周完整同步失败: {task.error_message}")


# ============================================================================
# 示例 3: 数据质量监控 - Data Quality Monitoring
# ============================================================================

class DataQualityMonitor:
    """数据质量监控器"""
    
    def __init__(self):
        self.integrator = TaxonomyDataIntegrator()
    
    async def validate_export_quality(self, task_id: str) -> Dict[str, Any]:
        """验证导出数据质量"""
        print(f"🔍 验证导出数据质量: {task_id}")
        
        # 获取任务信息
        task = await self.integrator.export_manager.get_task_status(task_id)
        
        if not task or task.status.value != 'completed':
            return {'valid': False, 'error': '任务未完成或不存在'}
        
        quality_report = {
            'task_id': task_id,
            'file_path': task.file_path,
            'file_size': task.file_size,
            'checksum': task.checksum,
            'checks': {}
        }
        
        # 1. 文件完整性检查
        integrity_result = await self.integrator.export_manager.validate_export_integrity(task_id)
        quality_report['checks']['integrity'] = integrity_result
        
        # 2. 数据格式检查
        format_check = self._validate_file_format(task.file_path)
        quality_report['checks']['format'] = format_check
        
        # 3. 数据内容检查
        content_check = await self._validate_data_content(task.file_path)
        quality_report['checks']['content'] = content_check
        
        # 4. 数据一致性检查
        consistency_check = await self._validate_data_consistency(task.file_path)
        quality_report['checks']['consistency'] = consistency_check
        
        # 计算总体质量分数
        quality_report['quality_score'] = self._calculate_quality_score(quality_report['checks'])
        
        print(f"📊 数据质量分数: {quality_report['quality_score']}/100")
        
        return quality_report
    
    def _validate_file_format(self, file_path: str) -> Dict[str, Any]:
        """验证文件格式"""
        try:
            path = Path(file_path)
            
            if not path.exists():
                return {'valid': False, 'error': '文件不存在'}
            
            if path.suffix.lower() == '.json':
                with open(path, 'r', encoding='utf-8') as f:
                    json.load(f)
                return {'valid': True, 'format': 'json'}
            
            elif path.suffix.lower() == '.xml':
                import xml.etree.ElementTree as ET
                ET.parse(path)
                return {'valid': True, 'format': 'xml'}
            
            elif path.suffix.lower() == '.zip':
                import zipfile
                with zipfile.ZipFile(path, 'r') as zf:
                    zf.testzip()
                return {'valid': True, 'format': 'zip'}
            
            else:
                return {'valid': True, 'format': 'unknown'}
        
        except Exception as e:
            return {'valid': False, 'error': str(e)}
    
    async def _validate_data_content(self, file_path: str) -> Dict[str, Any]:
        """验证数据内容"""
        try:
            path = Path(file_path)
            
            if path.suffix.lower() == '.json':
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                checks = {
                    'has_metadata': 'metadata' in data,
                    'has_concepts': 'concepts' in data and len(data.get('concepts', [])) > 0,
                    'has_relationships': 'relationships' in data,
                    'has_calculations': 'calculation_rules' in data,
                    'concept_count': len(data.get('concepts', [])),
                    'relationship_count': len(data.get('relationships', [])),
                    'calculation_count': len(data.get('calculation_rules', []))
                }
                
                return {'valid': True, 'checks': checks}
            
            else:
                return {'valid': True, 'message': '非JSON格式，跳过内容检查'}
        
        except Exception as e:
            return {'valid': False, 'error': str(e)}
    
    async def _validate_data_consistency(self, file_path: str) -> Dict[str, Any]:
        """验证数据一致性"""
        try:
            path = Path(file_path)
            
            if path.suffix.lower() == '.json':
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                concepts = data.get('concepts', [])
                relationships = data.get('relationships', [])
                
                # 检查关系中引用的概念是否存在
                concept_ids = {c['id'] for c in concepts}
                
                missing_concepts = set()
                for rel in relationships:
                    if rel['from_concept'] not in concept_ids:
                        missing_concepts.add(rel['from_concept'])
                    if rel['to_concept'] not in concept_ids:
                        missing_concepts.add(rel['to_concept'])
                
                consistency_checks = {
                    'concept_reference_integrity': len(missing_concepts) == 0,
                    'missing_concept_count': len(missing_concepts),
                    'missing_concepts': list(missing_concepts)[:10]  # 只显示前10个
                }
                
                return {'valid': len(missing_concepts) == 0, 'checks': consistency_checks}
            
            else:
                return {'valid': True, 'message': '非JSON格式，跳过一致性检查'}
        
        except Exception as e:
            return {'valid': False, 'error': str(e)}
    
    def _calculate_quality_score(self, checks: Dict[str, Any]) -> int:
        """计算质量分数"""
        score = 0
        max_score = 100
        
        # 文件完整性 (30分)
        if checks.get('integrity', {}).get('valid', False):
            score += 30
        
        # 格式正确性 (20分)
        if checks.get('format', {}).get('valid', False):
            score += 20
        
        # 内容完整性 (30分)
        content_checks = checks.get('content', {}).get('checks', {})
        if content_checks.get('has_metadata', False):
            score += 10
        if content_checks.get('has_concepts', False):
            score += 10
        if content_checks.get('concept_count', 0) > 0:
            score += 10
        
        # 数据一致性 (20分)
        if checks.get('consistency', {}).get('valid', False):
            score += 20
        
        return min(score, max_score)


# ============================================================================
# 示例 4: 数据分析和报告 - Data Analysis and Reporting
# ============================================================================

class TaxonomyDataAnalyzer:
    """分类标准数据分析器"""
    
    def __init__(self):
        self.integrator = TaxonomyDataIntegrator()
    
    async def generate_export_report(self, days: int = 30) -> Dict[str, Any]:
        """生成导出报告"""
        print(f"📊 生成过去 {days} 天的导出报告...")
        
        # 获取所有任务
        all_tasks = list(self.integrator.export_manager.tasks.values())
        
        # 过滤指定天数内的任务
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        recent_tasks = [t for t in all_tasks if t.created_at >= cutoff_date]
        
        if not recent_tasks:
            return {'message': f'过去 {days} 天内没有导出任务'}
        
        # 统计分析
        from taxonomy_kb.core.export_manager import ExportStatus
        
        report = {
            'period': f'过去 {days} 天',
            'total_tasks': len(recent_tasks),
            'status_breakdown': {
                'completed': len([t for t in recent_tasks if t.status == ExportStatus.COMPLETED]),
                'failed': len([t for t in recent_tasks if t.status == ExportStatus.FAILED]),
                'running': len([t for t in recent_tasks if t.status == ExportStatus.RUNNING]),
                'pending': len([t for t in recent_tasks if t.status == ExportStatus.PENDING]),
                'cancelled': len([t for t in recent_tasks if t.status == ExportStatus.CANCELLED])
            },
            'format_breakdown': {},
            'taxonomy_breakdown': {},
            'size_statistics': {},
            'performance_statistics': {}
        }
        
        # 格式分布
        format_counts = {}
        for task in recent_tasks:
            format_name = task.request.format.value
            format_counts[format_name] = format_counts.get(format_name, 0) + 1
        report['format_breakdown'] = format_counts
        
        # 分类标准分布
        taxonomy_counts = {}
        for task in recent_tasks:
            if task.request.taxonomy_sources:
                for taxonomy in task.request.taxonomy_sources:
                    taxonomy_counts[taxonomy] = taxonomy_counts.get(taxonomy, 0) + 1
        report['taxonomy_breakdown'] = taxonomy_counts
        
        # 文件大小统计
        completed_tasks = [t for t in recent_tasks if t.status == ExportStatus.COMPLETED and t.file_size]
        if completed_tasks:
            sizes = [t.file_size for t in completed_tasks]
            report['size_statistics'] = {
                'total_size': sum(sizes),
                'average_size': sum(sizes) / len(sizes),
                'min_size': min(sizes),
                'max_size': max(sizes),
                'file_count': len(sizes)
            }
        
        # 性能统计
        completed_with_times = [
            t for t in recent_tasks 
            if t.status == ExportStatus.COMPLETED and t.started_at and t.completed_at
        ]
        
        if completed_with_times:
            processing_times = [
                (t.completed_at - t.started_at).total_seconds() 
                for t in completed_with_times
            ]
            
            report['performance_statistics'] = {
                'average_processing_time': sum(processing_times) / len(processing_times),
                'min_processing_time': min(processing_times),
                'max_processing_time': max(processing_times),
                'total_processing_time': sum(processing_times)
            }
        
        # 成功率
        if report['total_tasks'] > 0:
            report['success_rate'] = (report['status_breakdown']['completed'] / report['total_tasks']) * 100
        
        print("✅ 导出报告生成完成")
        return report
    
    def save_report_to_file(self, report: Dict[str, Any], filename: str = None):
        """保存报告到文件"""
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"export_report_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"📄 报告已保存: {filename}")


# ============================================================================
# 主要使用示例 - Main Usage Examples
# ============================================================================

async def main():
    """运行集成示例"""
    print("🚀 分类标准数据集成和工作流示例")
    print("=" * 60)
    
    try:
        # 示例1: 系统集成
        print("\n=== 示例1: 外部系统集成 ===")
        integrator = TaxonomyDataIntegrator()
        
        # 模拟为不同系统导出数据
        # erp_file = await integrator.export_for_erp_system()
        # bi_file = await integrator.export_for_bi_system()
        # compliance_file = await integrator.export_for_compliance_system()
        
        # 示例2: 数据质量监控
        print("\n=== 示例2: 数据质量监控 ===")
        quality_monitor = DataQualityMonitor()
        
        # 创建一个测试导出
        request = ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            taxonomy_sources=["GAAP"]
        )
        
        task_id = await integrator.export_manager.create_export_task(request)
        task = await integrator._wait_for_completion(task_id)
        
        if task.status.value == 'completed':
            quality_report = await quality_monitor.validate_export_quality(task_id)
            print(f"📊 数据质量报告:")
            print(f"  质量分数: {quality_report['quality_score']}/100")
            print(f"  文件完整性: {'✅' if quality_report['checks']['integrity']['valid'] else '❌'}")
            print(f"  格式正确性: {'✅' if quality_report['checks']['format']['valid'] else '❌'}")
        
        # 示例3: 数据分析和报告
        print("\n=== 示例3: 数据分析和报告 ===")
        analyzer = TaxonomyDataAnalyzer()
        
        report = await analyzer.generate_export_report(days=7)
        print(f"📈 导出统计报告:")
        print(f"  总任务数: {report.get('total_tasks', 0)}")
        print(f"  成功率: {report.get('success_rate', 0):.1f}%")
        
        if 'format_breakdown' in report:
            print("  格式分布:")
            for format_name, count in report['format_breakdown'].items():
                print(f"    {format_name}: {count}")
        
        # 保存报告
        analyzer.save_report_to_file(report)
        
        # 示例4: 定期同步设置
        print("\n=== 示例4: 定期同步设置 ===")
        synchronizer = TaxonomyDataSynchronizer()
        synchronizer.schedule_sync()
        
        print("✅ 所有集成示例演示完成!")
        
    except Exception as e:
        print(f"❌ 示例运行出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())