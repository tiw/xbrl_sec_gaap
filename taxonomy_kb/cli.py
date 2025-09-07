"""Command line interface for taxonomy knowledge base."""

import click
from pathlib import Path
from typing import Optional

from .core.logging_config import setup_logging, get_logger


@click.group()
@click.option('--log-level', default='INFO', help='Logging level')
@click.option('--log-file', help='Log file path')
@click.pass_context
def main(ctx: click.Context, log_level: str, log_file: Optional[str]):
    """Taxonomy Knowledge Base CLI."""
    ctx.ensure_object(dict)
    
    # Setup logging
    setup_logging(log_level, log_file)
    logger = get_logger('cli')
    logger.info(f"Starting Taxonomy KB CLI with log level: {log_level}")


@main.command()
@click.argument('taxonomy_path', type=click.Path(exists=True, path_type=Path))
@click.option('--output', '-o', help='Output directory for processed data')
def parse(taxonomy_path: Path, output: Optional[str]):
    """Parse taxonomy files and extract concepts."""
    logger = get_logger('cli.parse')
    
    click.echo(f"Parsing taxonomy from: {taxonomy_path}")
    
    try:
        from .parsers.xml_parser import XMLParser
        
        parser = XMLParser()
        
        # Find XSD files in the taxonomy directory
        xsd_files = list(taxonomy_path.glob('**/*.xsd'))
        
        if not xsd_files:
            click.echo("No XSD files found in the specified directory.", err=True)
            return
        
        click.echo(f"Found {len(xsd_files)} XSD files")
        
        for xsd_file in xsd_files:
            try:
                click.echo(f"Parsing: {xsd_file.name}")
                schema = parser.parse_schema(str(xsd_file))
                concepts = parser.extract_elements(schema)
                click.echo(f"  Extracted {len(concepts)} concepts")
                
            except Exception as e:
                logger.error(f"Error parsing {xsd_file}: {e}")
                click.echo(f"  Error: {e}", err=True)
        
        click.echo("Parsing completed!")
        
    except Exception as e:
        logger.error(f"Parse command failed: {e}")
        click.echo(f"Error: {e}", err=True)


@main.command()
@click.option('--host', default='127.0.0.1', help='Host to bind to')
@click.option('--port', default=8000, help='Port to bind to')
@click.option('--reload', is_flag=True, help='Enable auto-reload for development')
@click.option('--db-path', default='taxonomy.db', help='Database file path')
@click.option('--workers', default=1, help='Number of worker processes')
def serve(host: str, port: int, reload: bool, db_path: str, workers: int):
    """Start the API server."""
    logger = get_logger('cli.serve')
    
    click.echo(f"Starting Taxonomy Knowledge Base API server on {host}:{port}")
    click.echo(f"Database: {db_path}")
    click.echo(f"Workers: {workers}")
    
    try:
        import uvicorn
        from .api.app import app
        
        # Set database path in environment for the app to use
        import os
        os.environ['TAXONOMY_DB_PATH'] = db_path
        
        uvicorn.run(
            "taxonomy_kb.api.app:app",
            host=host,
            port=port,
            reload=reload,
            workers=workers if not reload else 1,  # Single worker for reload mode
            log_level="info",
            access_log=True
        )
        
    except ImportError:
        click.echo("uvicorn is required to run the server. Install with: pip install uvicorn", err=True)
    except Exception as e:
        logger.error(f"Server failed to start: {e}")
        click.echo(f"Error: {e}", err=True)


@main.command()
@click.argument('concept_id')
def query(concept_id: str):
    """Query a specific concept by ID."""
    logger = get_logger('cli.query')
    
    click.echo(f"Querying concept: {concept_id}")
    
    # Placeholder implementation
    click.echo("Query functionality will be implemented in later tasks.")


@main.command()
@click.argument('search_term')
@click.option('--limit', default=10, help='Maximum number of results')
def search(search_term: str, limit: int):
    """Search for concepts by term."""
    logger = get_logger('cli.search')
    
    click.echo(f"Searching for: {search_term} (limit: {limit})")
    
    # Placeholder implementation
    click.echo("Search functionality will be implemented in later tasks.")


# Add version management commands
from .cli_version import version
main.add_command(version)


if __name__ == '__main__':
    main()