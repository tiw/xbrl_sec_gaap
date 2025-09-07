#!/usr/bin/env python3
"""
数据导出和集成功能使用示例
Export and Integration Functionality Usage Examples
"""

import asyncio
import json
import requests
from pathlib import Path
from taxonomy_kb.core.export_manager import ExportManager, ExportRequest, ExportFormat
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB


# ============================================================================
# 示例 1: 基本数据导出 - Basic Data Export
# ============================================================================

async def example_1_basic_export():
    """示例1: 导出GAAP分类标准的所有概念为JSON格式"""
    print("=== 示例1: 基本数据导出 ===")
    
    # 初始化数据库和导出管理器
    db = KnowledgeGraphDB("taxonomy.db")
    export_manager = ExportManager(db, "exports")
    
    # 创建导出请求
    request = ExportRequest(
        format=ExportFormat.JSON,
        include_concepts=True,
        include_relationships=False,
        include_calculations=False,
        taxonomy_sources=["GAAP"],  # 只导出GAAP分类标准
        compress=True,  # 压缩文件
        include_metadata=True
    )
    
    # 执行导出
    task_id = await export_manager.create_export_task(request)
    print(f"创建导出任务: {task_id}")
    
    # 等待完成
    while True:
        task = await export_manager.get_task_status(task_id)
        print(f"进度: {task.progress:.1f}% ({task.processed_items}/{task.total_items})")
        
        if task.status.value == 'completed':
            print(f"✅ 导出完成! 文件: {task.file_path}")
            break
        elif task.status.value == 'failed':
            print(f"❌ 导出失败: {task.error_message}")
            break
        
        await asyncio.sleep(1)


# ============================================================================
# 示例 2: 批量导出多种格式 - Bulk Export Multiple Formats
# ============================================================================

async def example_2_bulk_export():
    """示例2: 同时导出多种格式的数据"""
    print("\n=== 示例2: 批量导出多种格式 ===")
    
    db = KnowledgeGraphDB("taxonomy.db")
    export_manager = ExportManager(db, "exports")
    
    # 创建多个导出请求
    requests = [
        # JSON格式 - 完整数据
        ExportRequest(
            format=ExportFormat.JSON,
            include_concepts=True,
            include_relationships=True,
            include_calculations=True,
            taxonomy_sources=["GAAP"],
            compress=True
        ),
        # CSV格式 - 仅概念数据
        ExportRequest(
            format=ExportFormat.CSV,
            include_concepts=True,
            include_relationships=False,
            include_calculations=False,
            taxonomy_sources=["GAAP"],
            concept_filters={"data_type": "monetary"}  # 只导出货币类型概念
        ),
        # XML格式 - 关系数据
        ExportRequest(
            format=ExportFormat.XML,
            include_concepts=False,
            include_relationships=True,
            include_calculations=False,
            taxonomy_sources=["GAAP"]
        )
    ]
    
    # 并行执行所有导出任务
    task_ids = []
    for i, req in enumerate(requests):
        task_id = await export_manager.create_export_task(req)
        task_ids.append(task_id)
        print(f"创建任务 {i+1}: {task_id} ({req.format.value})")
    
    # 监控所有任务进度
    print("监控导出进度...")
    while True:
        all_completed = True
        for i, task_id in enumerate(task_ids):
            task = await export_manager.get_task_status(task_id)
            format_name = requests[i].format.value.upper()
            print(f"任务{i+1} ({format_name}): {task.status.value} - {task.progress:.1f}%")
            
            if task.status.value not in ['completed', 'failed']:
                all_completed = False
        
        if all_completed:
            break
        
        print("---")
        await asyncio.sleep(2)
    
    # 显示最终结果
    print("\n=== 导出结果 ===")
    for i, task_id in enumerate(task_ids):
        task = await export_manager.get_task_status(task_id)
        format_name = requests[i].format.value.upper()
        if task.status.value == 'completed':
            print(f"✅ {format_name}: {Path(task.file_path).name} ({task.file_size} bytes)")
        else:
            print(f"❌ {format_name}: {task.error_message}")


# ============================================================================
# 示例 3: 使用API进行导出 - Export via API
# ============================================================================

def example_3_api_export():
    """示例3: 通过REST API进行数据导出"""
    print("\n=== 示例3: API导出 ===")
    
    base_url = "http://localhost:8000/api/v1"
    
    # 1. 创建导出任务
    export_request = {
        "format": "json",
        "include_concepts": True,
        "include_relationships": True,
        "include_calculations": True,
        "taxonomy_sources": ["GAAP", "SRT"],
        "compress": True,
        "concept_filters": {
            "abstract": False  # 只导出非抽象概念
        }
    }
    
    print("创建导出任务...")
    response = requests.post(f"{base_url}/export/", json=export_request)
    
    if response.status_code == 200:
        task_data = response.json()
        task_id = task_data["task_id"]
        print(f"任务创建成功: {task_id}")
        
        # 2. 监控任务状态
        print("监控任务进度...")
        while True:
            status_response = requests.get(f"{base_url}/export/tasks/{task_id}")
            if status_response.status_code == 200:
                task_status = status_response.json()
                print(f"状态: {task_status['status']} - 进度: {task_status['progress']:.1f}%")
                
                if task_status['status'] == 'completed':
                    print("✅ 导出完成!")
                    
                    # 3. 下载导出文件
                    download_response = requests.get(f"{base_url}/export/tasks/{task_id}/download")
                    if download_response.status_code == 200:
                        filename = f"export_{task_id[:8]}.zip"
                        with open(filename, 'wb') as f:
                            f.write(download_response.content)
                        print(f"文件已下载: {filename}")
                    break
                elif task_status['status'] == 'failed':
                    print(f"❌ 导出失败: {task_status.get('error_message', '未知错误')}")
                    break
            
            import time
            time.sleep(2)
    else:
        print(f"❌ 创建任务失败: {response.text}")


# ============================================================================
# 示例 4: 高级过滤和自定义导出 - Advanced Filtering
# ============================================================================

async def example_4_advanced_filtering():
    """示例4: 使用高级过滤条件进行定制化导出"""
    print("\n=== 示例4: 高级过滤导出 ===")
    
    db = KnowledgeGraphDB("taxonomy.db")
    export_manager = ExportManager(db, "exports")
    
    # 场景1: 导出所有资产负债表相关概念
    balance_sheet_request = ExportRequest(
        format=ExportFormat.JSON,
        include_concepts=True,
        include_relationships=True,
        include_calculations=True,
        taxonomy_sources=["GAAP"],
        concept_filters={
            "name": "Balance",  # 名称包含"Balance"
            "data_type": "monetary",  # 货币类型
            "abstract": False  # 非抽象概念
        },
        relationship_filters={
            "relationship_type": "parent-child"  # 只包含父子关系
        }
    )
    
    print("导出资产负债表相关数据...")
    task_id = await export_manager.create_export_task(balance_sheet_request)
    
    # 等待完成并验证完整性
    task = await wait_for_completion(export_manager, task_id)
    if task.status.value == 'completed':
        # 验证文件完整性
        validation = await export_manager.validate_export_integrity(task_id)
        if validation['valid']:
            print(f"✅ 导出完成且文件完整: {task.file_path}")
        else:
            print("⚠️ 文件可能已损坏")


# ============================================================================
# 示例 5: 数据转换和集成 - Data Transformation
# ============================================================================

def example_5_data_transformation():
    """示例5: 数据格式转换"""
    print("\n=== 示例5: 数据格式转换 ===")
    
    base_url = "http://localhost:8000/api/v1"
    
    # 转换JSON到CSV格式
    transform_request = {
        "source_format": "json",
        "target_format": "csv",
        "source_file_path": "/exports/taxonomy_export_20250101_120000.json",
        "transformation_options": {
            "flatten_hierarchies": True,
            "include_all_labels": False,
            "separate_files": True
        }
    }
    
    print("执行格式转换...")
    response = requests.post(f"{base_url}/export/transform", json=transform_request)
    
    if response.status_code == 200:
        result = response.json()
        if result["success"]:
            print(f"✅ 转换成功: {result['source_file']} -> {result['target_file']}")
        else:
            print(f"❌ 转换失败: {result.get('error_message', '未知错误')}")
    else:
        print(f"❌ 转换请求失败: {response.text}")


# ============================================================================
# 示例 6: 定期导出和清理 - Scheduled Export and Cleanup
# ============================================================================

async def example_6_scheduled_export():
    """示例6: 定期导出和文件清理"""
    print("\n=== 示例6: 定期导出和清理 ===")
    
    db = KnowledgeGraphDB("taxonomy.db")
    export_manager = ExportManager(db, "exports")
    
    # 创建每日导出任务
    daily_export_request = ExportRequest(
        format=ExportFormat.JSON,
        include_concepts=True,
        include_relationships=True,
        include_calculations=True,
        taxonomy_sources=["GAAP", "SRT"],
        compress=True,
        include_metadata=True
    )
    
    print("执行每日导出...")
    task_id = await export_manager.create_export_task(daily_export_request)
    task = await wait_for_completion(export_manager, task_id)
    
    if task.status.value == 'completed':
        print(f"✅ 每日导出完成: {task.file_path}")
        
        # 清理7天前的旧文件
        cleaned_count = export_manager.cleanup_old_exports(max_age_days=7)
        print(f"🧹 清理了 {cleaned_count} 个旧文件")


# ============================================================================
# 示例 7: 监控和统计 - Monitoring and Statistics
# ============================================================================

def example_7_monitoring():
    """示例7: 导出系统监控和统计"""
    print("\n=== 示例7: 系统监控 ===")
    
    base_url = "http://localhost:8000/api/v1"
    
    # 获取导出统计信息
    stats_response = requests.get(f"{base_url}/export/statistics")
    if stats_response.status_code == 200:
        stats = stats_response.json()
        print("📊 导出系统统计:")
        print(f"  总任务数: {stats['total_tasks']}")
        print(f"  成功任务: {stats['completed_tasks']}")
        print(f"  失败任务: {stats['failed_tasks']}")
        print(f"  运行中任务: {stats['running_tasks']}")
        print(f"  成功率: {stats['success_rate']:.1f}%")
        print(f"  总导出大小: {stats['total_exported_size_bytes']} bytes")
        print(f"  平均处理时间: {stats['average_processing_time_seconds']:.1f}s")
    
    # 列出最近的导出任务
    tasks_response = requests.get(f"{base_url}/export/tasks?limit=5")
    if tasks_response.status_code == 200:
        tasks = tasks_response.json()
        print("\n📋 最近的导出任务:")
        for task in tasks:
            status_icon = "✅" if task['status'] == 'completed' else "❌" if task['status'] == 'failed' else "🔄"
            print(f"  {status_icon} {task['task_id'][:8]} - {task['status']} ({task['progress']:.1f}%)")


# ============================================================================
# 辅助函数 - Helper Functions
# ============================================================================

async def wait_for_completion(export_manager, task_id, timeout=60):
    """等待导出任务完成"""
    waited = 0
    while waited < timeout:
        task = await export_manager.get_task_status(task_id)
        if task.status.value in ['completed', 'failed']:
            return task
        await asyncio.sleep(1)
        waited += 1
    
    # 超时则取消任务
    await export_manager.cancel_task(task_id)
    raise TimeoutError(f"导出任务 {task_id} 超时")


# ============================================================================
# 主函数 - Main Function
# ============================================================================

async def main():
    """运行所有示例"""
    print("🚀 数据导出和集成功能使用示例")
    print("=" * 60)
    
    try:
        # 注意: 这些示例需要运行中的数据库和API服务
        print("注意: 某些示例需要运行中的数据库和API服务")
        print("请确保已启动 taxonomy-kb 服务")
        print()
        
        # 运行异步示例
        await example_1_basic_export()
        await example_2_bulk_export()
        await example_4_advanced_filtering()
        await example_6_scheduled_export()
        
        # 运行同步示例 (需要API服务)
        print("\n--- 以下示例需要API服务运行 ---")
        # example_3_api_export()
        # example_5_data_transformation()
        # example_7_monitoring()
        
        print("\n🎉 所有示例演示完成!")
        
    except Exception as e:
        print(f"❌ 示例运行出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # 运行示例
    asyncio.run(main())