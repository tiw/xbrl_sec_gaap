#!/usr/bin/env python3
"""
命令行工具使用示例
CLI Usage Examples for Export Functionality
"""

import click
import asyncio
import json
from pathlib import Path
from taxonomy_kb.core.export_manager import ExportManager, ExportRequest, ExportFormat
from taxonomy_kb.storage.knowledge_graph_db import KnowledgeGraphDB


@click.group()
def cli():
    """分类标准知识库导出工具"""
    pass


@cli.command()
@click.option('--format', '-f', type=click.Choice(['json', 'xml', 'csv']), default='json', help='导出格式')
@click.option('--output', '-o', type=click.Path(), help='输出目录')
@click.option('--taxonomy', '-t', multiple=True, help='分类标准来源 (可多选)')
@click.option('--compress/--no-compress', default=True, help='是否压缩文件')
@click.option('--concepts/--no-concepts', default=True, help='是否包含概念')
@click.option('--relationships/--no-relationships', default=True, help='是否包含关系')
@click.option('--calculations/--no-calculations', default=True, help='是否包含计算规则')
def export(format, output, taxonomy, compress, concepts, relationships, calculations):
    """导出分类标准数据
    
    示例:
    python export_cli_examples.py export -f json -t GAAP -t SRT --compress
    python export_cli_examples.py export -f csv -o ./exports --no-relationships
    """
    
    async def run_export():
        # 初始化
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, output or "exports")
        
        # 创建导出请求
        request = ExportRequest(
            format=ExportFormat(format),
            include_concepts=concepts,
            include_relationships=relationships,
            include_calculations=calculations,
            taxonomy_sources=list(taxonomy) if taxonomy else None,
            compress=compress
        )
        
        click.echo(f"🚀 开始导出 {format.upper()} 格式数据...")
        if taxonomy:
            click.echo(f"📚 分类标准: {', '.join(taxonomy)}")
        
        # 执行导出
        task_id = await export_manager.create_export_task(request)
        click.echo(f"📋 任务ID: {task_id}")
        
        # 进度监控
        with click.progressbar(length=100, label='导出进度') as bar:
            last_progress = 0
            while True:
                task = await export_manager.get_task_status(task_id)
                
                # 更新进度条
                progress_diff = task.progress - last_progress
                if progress_diff > 0:
                    bar.update(progress_diff)
                    last_progress = task.progress
                
                if task.status.value == 'completed':
                    bar.update(100 - last_progress)  # 确保到100%
                    click.echo(f"\n✅ 导出完成!")
                    click.echo(f"📁 文件: {task.file_path}")
                    click.echo(f"📊 大小: {task.file_size} bytes")
                    click.echo(f"🔒 校验和: {task.checksum[:16]}...")
                    break
                elif task.status.value == 'failed':
                    click.echo(f"\n❌ 导出失败: {task.error_message}")
                    break
                
                await asyncio.sleep(0.5)
    
    asyncio.run(run_export())


@cli.command()
@click.option('--status', '-s', type=click.Choice(['pending', 'running', 'completed', 'failed']), help='按状态过滤')
@click.option('--limit', '-l', default=10, help='显示数量限制')
def list_tasks(status, limit):
    """列出导出任务
    
    示例:
    python export_cli_examples.py list-tasks
    python export_cli_examples.py list-tasks -s completed -l 5
    """
    
    async def run_list():
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, "exports")
        
        # 获取任务列表
        all_tasks = list(export_manager.tasks.values())
        
        # 过滤
        if status:
            from taxonomy_kb.core.export_manager import ExportStatus
            status_enum = ExportStatus(status)
            all_tasks = [t for t in all_tasks if t.status == status_enum]
        
        # 排序和限制
        all_tasks.sort(key=lambda x: x.created_at, reverse=True)
        tasks = all_tasks[:limit]
        
        if not tasks:
            click.echo("📭 没有找到导出任务")
            return
        
        click.echo(f"📋 导出任务列表 (显示 {len(tasks)} 个)")
        click.echo("-" * 80)
        
        for task in tasks:
            status_icon = {
                'pending': '⏳',
                'running': '🔄',
                'completed': '✅',
                'failed': '❌',
                'cancelled': '🚫'
            }.get(task.status.value, '❓')
            
            click.echo(f"{status_icon} {task.task_id[:8]} | {task.status.value:>10} | {task.progress:>6.1f}% | {task.created_at.strftime('%Y-%m-%d %H:%M')}")
            
            if task.status.value == 'completed' and task.file_path:
                file_name = Path(task.file_path).name
                click.echo(f"    📁 {file_name} ({task.file_size} bytes)")
            elif task.status.value == 'failed' and task.error_message:
                click.echo(f"    ❌ {task.error_message[:50]}...")
    
    asyncio.run(run_list())


@cli.command()
@click.argument('task_id')
def status(task_id):
    """查看任务状态
    
    示例:
    python export_cli_examples.py status 12345678
    """
    
    async def run_status():
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, "exports")
        
        task = await export_manager.get_task_status(task_id)
        
        if not task:
            click.echo(f"❌ 未找到任务: {task_id}")
            return
        
        status_icon = {
            'pending': '⏳',
            'running': '🔄',
            'completed': '✅',
            'failed': '❌',
            'cancelled': '🚫'
        }.get(task.status.value, '❓')
        
        click.echo(f"📋 任务状态: {task_id}")
        click.echo("-" * 40)
        click.echo(f"状态: {status_icon} {task.status.value}")
        click.echo(f"进度: {task.progress:.1f}%")
        click.echo(f"创建时间: {task.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if task.started_at:
            click.echo(f"开始时间: {task.started_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if task.completed_at:
            click.echo(f"完成时间: {task.completed_at.strftime('%Y-%m-%d %H:%M:%S')}")
            duration = (task.completed_at - task.started_at).total_seconds()
            click.echo(f"耗时: {duration:.1f} 秒")
        
        if task.total_items > 0:
            click.echo(f"处理项目: {task.processed_items}/{task.total_items}")
        
        if task.file_path:
            click.echo(f"输出文件: {task.file_path}")
            click.echo(f"文件大小: {task.file_size} bytes")
            click.echo(f"校验和: {task.checksum}")
        
        if task.error_message:
            click.echo(f"错误信息: {task.error_message}")
    
    asyncio.run(run_status())


@cli.command()
@click.argument('task_id')
@click.option('--output', '-o', type=click.Path(), help='下载到指定文件')
def download(task_id, output):
    """下载导出文件
    
    示例:
    python export_cli_examples.py download 12345678
    python export_cli_examples.py download 12345678 -o my_export.zip
    """
    
    async def run_download():
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, "exports")
        
        task = await export_manager.get_task_status(task_id)
        
        if not task:
            click.echo(f"❌ 未找到任务: {task_id}")
            return
        
        if task.status.value != 'completed':
            click.echo(f"❌ 任务未完成，当前状态: {task.status.value}")
            return
        
        if not task.file_path or not Path(task.file_path).exists():
            click.echo("❌ 导出文件不存在")
            return
        
        # 确定输出文件名
        if output:
            output_path = Path(output)
        else:
            output_path = Path(Path(task.file_path).name)
        
        # 复制文件
        import shutil
        shutil.copy2(task.file_path, output_path)
        
        click.echo(f"✅ 文件已下载: {output_path}")
        click.echo(f"📊 大小: {output_path.stat().st_size} bytes")
    
    asyncio.run(run_download())


@cli.command()
@click.argument('task_id')
def cancel(task_id):
    """取消导出任务
    
    示例:
    python export_cli_examples.py cancel 12345678
    """
    
    async def run_cancel():
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, "exports")
        
        success = await export_manager.cancel_task(task_id)
        
        if success:
            click.echo(f"✅ 任务已取消: {task_id}")
        else:
            click.echo(f"❌ 无法取消任务: {task_id} (任务不存在或已完成)")
    
    asyncio.run(run_cancel())


@cli.command()
@click.argument('task_id')
def validate(task_id):
    """验证导出文件完整性
    
    示例:
    python export_cli_examples.py validate 12345678
    """
    
    async def run_validate():
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, "exports")
        
        validation = await export_manager.validate_export_integrity(task_id)
        
        if validation.get('valid'):
            click.echo(f"✅ 文件完整性验证通过")
            click.echo(f"🔒 校验和: {validation['current_checksum'][:16]}...")
            click.echo(f"📊 文件大小: {validation['current_size']} bytes")
        else:
            click.echo(f"❌ 文件完整性验证失败")
            if validation.get('error'):
                click.echo(f"错误: {validation['error']}")
            else:
                click.echo(f"原始校验和: {validation.get('original_checksum', 'N/A')[:16]}...")
                click.echo(f"当前校验和: {validation.get('current_checksum', 'N/A')[:16]}...")
    
    asyncio.run(run_validate())


@cli.command()
@click.option('--max-age', default=7, help='保留天数')
@click.option('--dry-run', is_flag=True, help='仅显示将要删除的文件，不实际删除')
def cleanup(max_age, dry_run):
    """清理旧的导出文件
    
    示例:
    python export_cli_examples.py cleanup --max-age 7
    python export_cli_examples.py cleanup --dry-run
    """
    
    db = KnowledgeGraphDB("taxonomy.db")
    export_manager = ExportManager(db, "exports")
    
    if dry_run:
        click.echo(f"🔍 查找 {max_age} 天前的文件...")
        # 这里应该实现dry-run逻辑
        click.echo("(dry-run模式，不会实际删除文件)")
    else:
        click.echo(f"🧹 清理 {max_age} 天前的导出文件...")
        cleaned_count = export_manager.cleanup_old_exports(max_age_days=max_age)
        click.echo(f"✅ 已清理 {cleaned_count} 个文件")


@cli.command()
def stats():
    """显示导出系统统计信息
    
    示例:
    python export_cli_examples.py stats
    """
    
    async def run_stats():
        db = KnowledgeGraphDB("taxonomy.db")
        export_manager = ExportManager(db, "exports")
        
        all_tasks = list(export_manager.tasks.values())
        
        if not all_tasks:
            click.echo("📭 暂无导出任务")
            return
        
        # 统计信息
        from taxonomy_kb.core.export_manager import ExportStatus
        
        total = len(all_tasks)
        completed = len([t for t in all_tasks if t.status == ExportStatus.COMPLETED])
        failed = len([t for t in all_tasks if t.status == ExportStatus.FAILED])
        running = len([t for t in all_tasks if t.status == ExportStatus.RUNNING])
        pending = len([t for t in all_tasks if t.status == ExportStatus.PENDING])
        
        total_size = sum(t.file_size or 0 for t in all_tasks if t.file_size)
        
        # 计算平均处理时间
        completed_with_times = [
            t for t in all_tasks 
            if t.status == ExportStatus.COMPLETED and t.started_at and t.completed_at
        ]
        
        avg_time = 0
        if completed_with_times:
            total_time = sum(
                (t.completed_at - t.started_at).total_seconds() 
                for t in completed_with_times
            )
            avg_time = total_time / len(completed_with_times)
        
        success_rate = (completed / total * 100) if total > 0 else 0
        
        click.echo("📊 导出系统统计")
        click.echo("-" * 30)
        click.echo(f"总任务数: {total}")
        click.echo(f"已完成: {completed}")
        click.echo(f"失败: {failed}")
        click.echo(f"运行中: {running}")
        click.echo(f"等待中: {pending}")
        click.echo(f"成功率: {success_rate:.1f}%")
        click.echo(f"总导出大小: {total_size:,} bytes")
        click.echo(f"平均处理时间: {avg_time:.1f} 秒")
    
    asyncio.run(run_stats())


if __name__ == '__main__':
    cli()