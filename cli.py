#!/usr/bin/env python3

import click
import requests
import json
import time
from rich.console import Console
from rich.table import Table
from rich.progress import track

console = Console()
API_BASE_URL = "http://localhost:8000"
API_KEY = "fs_websets_dev_key_2024"

@click.group()
def cli():
    """FS - Websets Clone CLI"""
    pass

@cli.command()
@click.option('--query', '-q', required=True, help='Search query')
@click.option('--count', '-k', default=10, help='Number of results')
@click.option('--enrich', '-e', is_flag=True, help='Enrich results with AI')
def search(query, count, enrich):
    """Perform a webset search"""
    console.print(f"[bold cyan]Searching for:[/bold cyan] {query}")
    
    payload = {
        "query": query,
        "k": count,
        "enrich": enrich
    }
    
    try:
        headers = {"X-API-Key": API_KEY}
        response = requests.post(f"{API_BASE_URL}/websets", json=payload, headers=headers)
        response.raise_for_status()
        
        result = response.json()
        task_id = result['task_id']
        
        console.print(f"[yellow]Task ID:[/yellow] {task_id}")
        console.print("[yellow]Processing...[/yellow]")
        
        with console.status("[bold green]Waiting for results...") as status:
            while True:
                response = requests.get(f"{API_BASE_URL}/websets/{task_id}")
                data = response.json()
                
                if 'results' in data:
                    display_results(data['results'])
                    break
                elif data.get('status') == 'failed':
                    console.print(f"[red]Task failed: {data.get('error')}[/red]")
                    break
                
                time.sleep(2)
    
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Error: {e}[/red]")

def display_results(results):
    if not results:
        console.print("[yellow]No results found[/yellow]")
        return
    
    table = Table(title="Search Results")
    table.add_column("URL", style="cyan", no_wrap=False)
    table.add_column("Title", style="magenta")
    table.add_column("Score", style="green")
    
    if results[0].get('properties'):
        table.add_column("Properties", style="yellow")
    
    for result in results[:10]:
        props = ""
        if result.get('properties'):
            props = ", ".join([f"{p['name']}: {p['value']}" 
                             for p in result['properties'][:3]])
        
        table.add_row(
            result['url'][:50] + "..." if len(result['url']) > 50 else result['url'],
            result['title'][:40] + "..." if len(result['title']) > 40 else result['title'],
            f"{result['score']:.3f}",
            props[:50] + "..." if len(props) > 50 else props if props else ""
        )
    
    console.print(table)
    console.print(f"\n[bold]Total results: {len(results)}[/bold]")

@cli.command()
@click.option('--urls', '-u', multiple=True, required=True, help='URLs to crawl')
@click.option('--depth', '-d', default=2, help='Crawl depth')
@click.option('--pages', '-p', default=50, help='Max pages')
def crawl(urls, depth, pages):
    """Start a web crawl"""
    console.print(f"[bold cyan]Starting crawl of {len(urls)} URLs[/bold cyan]")
    
    payload = {
        "seed_urls": list(urls),
        "max_depth": depth,
        "max_pages": pages
    }
    
    try:
        headers = {"X-API-Key": API_KEY}
        response = requests.post(f"{API_BASE_URL}/crawl", json=payload, headers=headers)
        response.raise_for_status()
        
        result = response.json()
        console.print(f"[green]Crawl started![/green]")
        console.print(f"[yellow]Task ID:[/yellow] {result['task_id']}")
    
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Error: {e}[/red]")

@cli.command()
def rebuild_index():
    """Rebuild the search index"""
    console.print("[bold cyan]Rebuilding search index...[/bold cyan]")
    
    try:
        headers = {"X-API-Key": API_KEY}
        response = requests.post(f"{API_BASE_URL}/index/rebuild", headers=headers)
        response.raise_for_status()
        
        result = response.json()
        console.print(f"[green]Index rebuild started![/green]")
        console.print(f"[yellow]Task ID:[/yellow] {result['task_id']}")
    
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Error: {e}[/red]")

@cli.command()
def stats():
    """Show index statistics"""
    try:
        headers = {"X-API-Key": API_KEY}
        response = requests.get(f"{API_BASE_URL}/index/stats", headers=headers)
        response.raise_for_status()
        
        data = response.json()
        
        if data['status'] == 'healthy':
            stats = data['stats']
            console.print("[bold green]Index Statistics:[/bold green]")
            console.print(f"Total vectors: {stats.get('total_vectors', 0)}")
            console.print(f"Dimension: {stats.get('dimension', 0)}")
            console.print(f"Index type: {stats.get('index_type', 'unknown')}")
        else:
            console.print("[yellow]Index not loaded[/yellow]")
    
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Error: {e}[/red]")

@cli.command()
def health():
    """Check system health"""
    try:
        response = requests.get(f"{API_BASE_URL}/health")
        response.raise_for_status()
        
        data = response.json()
        
        table = Table(title="System Health")
        table.add_column("Service", style="cyan")
        table.add_column("Status", style="green")
        
        for service, status in data['services'].items():
            color = "green" if status == "healthy" else "red"
            table.add_row(service.capitalize(), f"[{color}]{status}[/{color}]")
        
        console.print(table)
    
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Error connecting to API: {e}[/red]")

@cli.command()
@click.argument('query')
def parse(query):
    """Parse and expand a search query"""
    try:
        response = requests.post(f"{API_BASE_URL}/query/parse", params={"query": query})
        response.raise_for_status()
        
        data = response.json()
        
        console.print("[bold cyan]Query Analysis:[/bold cyan]")
        console.print(f"Original: {data['original_query']}")
        
        if data.get('parsed'):
            console.print("\n[yellow]Parsed:[/yellow]")
            console.print(json.dumps(data['parsed'], indent=2))
        
        if data.get('expanded_queries'):
            console.print("\n[yellow]Expanded queries:[/yellow]")
            for q in data['expanded_queries']:
                console.print(f"  - {q}")
    
    except requests.exceptions.RequestException as e:
        console.print(f"[red]Error: {e}[/red]")

if __name__ == "__main__":
    cli()