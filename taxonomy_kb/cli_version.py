"""
CLI commands for version management.
"""

import click
import json
from pathlib import Path
from typing import Optional

from .core.version_integration import TaxonomyVersionController
from .core.logging_config import setup_logging, get_logger


@click.group()
@click.option('--storage-path', default='versions', help='Path for version storage')
@click.option('--log-level', default='INFO', help='Logging level')
@click.pass_context
def version(ctx, storage_path: str, log_level: str):
    """Version management commands for taxonomy knowledge base."""
    setup_logging(log_level)
    
    # Initialize version controller
    controller = TaxonomyVersionController(storage_path)
    
    # Store in context for subcommands
    ctx.ensure_object(dict)
    ctx.obj['controller'] = controller
    ctx.obj['logger'] = get_logger('cli.version')


@version.command()
@click.argument('taxonomy_name')
@click.argument('taxonomy_path')
@click.option('--force', is_flag=True, help='Force update even if no changes detected')
@click.option('--description', help='Description for the new version')
@click.pass_context
def update(ctx, taxonomy_name: str, taxonomy_path: str, force: bool, description: Optional[str]):
    """Process taxonomy update and create new version if changes detected."""
    controller = ctx.obj['controller']
    logger = ctx.obj['logger']
    
    click.echo(f"Processing taxonomy update for {taxonomy_name}...")
    click.echo(f"Taxonomy path: {taxonomy_path}")
    
    try:
        version_id = controller.process_taxonomy_update(
            taxonomy_path, taxonomy_name, force, description
        )
        
        if version_id:
            click.echo(f"✓ Successfully created version: {version_id}")
        else:
            click.echo("ℹ No changes detected - no new version created")
            
    except Exception as e:
        logger.error(f"Update failed: {e}")
        click.echo(f"✗ Update failed: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('taxonomy_name')
@click.argument('taxonomy_path')
@click.pass_context
def detect_changes(ctx, taxonomy_name: str, taxonomy_path: str):
    """Detect changes in taxonomy files without creating a version."""
    controller = ctx.obj['controller']
    logger = ctx.obj['logger']
    
    click.echo(f"Detecting changes for {taxonomy_name}...")
    
    try:
        changed_files = controller.version_manager.detect_changes(taxonomy_path, taxonomy_name)
        
        if changed_files:
            click.echo(f"✓ Detected {len(changed_files)} changed files:")
            for file_path in changed_files:
                click.echo(f"  - {file_path}")
        else:
            click.echo("ℹ No changes detected")
            
    except Exception as e:
        logger.error(f"Change detection failed: {e}")
        click.echo(f"✗ Change detection failed: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('taxonomy_name')
@click.option('--limit', default=10, help='Maximum number of versions to show')
@click.pass_context
def list_versions(ctx, taxonomy_name: str, limit: int):
    """List versions for a taxonomy."""
    controller = ctx.obj['controller']
    
    click.echo(f"Versions for {taxonomy_name}:")
    
    try:
        versions = controller.version_manager.list_versions(taxonomy_name)[:limit]
        
        if not versions:
            click.echo("No versions found")
            return
        
        for version in versions:
            click.echo(f"  {version.version_id}")
            click.echo(f"    Created: {version.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
            click.echo(f"    Concepts: {version.concept_count}")
            click.echo(f"    Relationships: {version.relationship_count}")
            click.echo(f"    Files: {len(version.files)}")
            if version.description:
                click.echo(f"    Description: {version.description}")
            click.echo()
            
    except Exception as e:
        click.echo(f"✗ Failed to list versions: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('taxonomy_name')
@click.pass_context
def status(ctx, taxonomy_name: str):
    """Get current status for a taxonomy."""
    controller = ctx.obj['controller']
    
    try:
        status_info = controller.get_taxonomy_status(taxonomy_name)
        
        click.echo(f"Status for {taxonomy_name}:")
        click.echo(f"  Current version: {status_info.get('current_version', 'None')}")
        click.echo(f"  Total versions: {status_info.get('total_versions', 0)}")
        click.echo(f"  Concepts: {status_info.get('current_concept_count', 0)}")
        click.echo(f"  Relationships: {status_info.get('current_relationship_count', 0)}")
        
        if status_info.get('last_updated'):
            click.echo(f"  Last updated: {status_info['last_updated']}")
            
    except Exception as e:
        click.echo(f"✗ Failed to get status: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('taxonomy_name')
@click.argument('from_version')
@click.argument('to_version')
@click.pass_context
def compare(ctx, taxonomy_name: str, from_version: str, to_version: str):
    """Compare two versions of a taxonomy."""
    controller = ctx.obj['controller']
    
    click.echo(f"Comparing {taxonomy_name} versions {from_version} -> {to_version}...")
    
    try:
        comparison = controller.compare_taxonomy_versions(
            taxonomy_name, from_version, to_version
        )
        
        if not comparison:
            click.echo("✗ Comparison failed - versions not found")
            return
        
        click.echo(f"Summary:")
        for key, value in comparison.summary.items():
            if value > 0:
                click.echo(f"  {key.replace('_', ' ').title()}: {value}")
        
        if comparison.summary['total_changes'] == 0:
            click.echo("  No changes detected")
        
    except Exception as e:
        click.echo(f"✗ Comparison failed: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('taxonomy_name')
@click.argument('version_id')
@click.argument('target_path')
@click.pass_context
def rollback(ctx, taxonomy_name: str, version_id: str, target_path: str):
    """Rollback taxonomy to a specific version."""
    controller = ctx.obj['controller']
    logger = ctx.obj['logger']
    
    click.echo(f"Rolling back {taxonomy_name} to version {version_id}...")
    click.echo(f"Target path: {target_path}")
    
    if not click.confirm("Are you sure you want to rollback? This will overwrite existing files."):
        click.echo("Rollback cancelled")
        return
    
    try:
        success = controller.rollback_taxonomy(taxonomy_name, version_id, target_path)
        
        if success:
            click.echo(f"✓ Successfully rolled back to version {version_id}")
        else:
            click.echo("✗ Rollback failed")
            
    except Exception as e:
        logger.error(f"Rollback failed: {e}")
        click.echo(f"✗ Rollback failed: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('agent_id')
@click.option('--callback-url', help='Webhook URL for notifications')
@click.option('--taxonomies', multiple=True, help='Taxonomies to monitor')
@click.option('--notification-types', multiple=True, help='Types of notifications')
@click.pass_context
def subscribe(ctx, agent_id: str, callback_url: Optional[str], taxonomies: tuple, notification_types: tuple):
    """Subscribe an agent to update notifications."""
    controller = ctx.obj['controller']
    
    taxonomies_list = list(taxonomies) if taxonomies else None
    types_list = list(notification_types) if notification_types else None
    
    try:
        success = controller.subscribe_to_updates(
            agent_id, callback_url, taxonomies_list, types_list
        )
        
        if success:
            click.echo(f"✓ Agent {agent_id} subscribed to notifications")
            if callback_url:
                click.echo(f"  Webhook: {callback_url}")
            if taxonomies_list:
                click.echo(f"  Taxonomies: {', '.join(taxonomies_list)}")
            if types_list:
                click.echo(f"  Types: {', '.join(types_list)}")
        else:
            click.echo("✗ Subscription failed")
            
    except Exception as e:
        click.echo(f"✗ Subscription failed: {e}", err=True)
        raise click.Abort()


@version.command()
@click.argument('agent_id')
@click.option('--limit', default=10, help='Maximum number of notifications')
@click.pass_context
def notifications(ctx, agent_id: str, limit: int):
    """Get notifications for an agent."""
    controller = ctx.obj['controller']
    
    try:
        notifications = controller.get_agent_notifications(agent_id, limit)
        
        if not notifications:
            click.echo(f"No notifications found for agent {agent_id}")
            return
        
        click.echo(f"Notifications for {agent_id}:")
        for notification in notifications:
            click.echo(f"  {notification['id']}")
            click.echo(f"    Type: {notification['type']}")
            click.echo(f"    Taxonomy: {notification.get('taxonomy_name', 'N/A')}")
            click.echo(f"    Time: {notification['timestamp']}")
            if notification['type'] == 'version_update':
                click.echo(f"    Version: {notification.get('version_id', 'N/A')}")
            click.echo()
            
    except Exception as e:
        click.echo(f"✗ Failed to get notifications: {e}", err=True)
        raise click.Abort()


if __name__ == '__main__':
    version()