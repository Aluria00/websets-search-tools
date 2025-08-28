#!/usr/bin/env python3
"""
Demo script showing Sequential Thinking integration with search
"""

import asyncio
import sys
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
import logging

# Add parent directory to path
sys.path.append('.')

from search.enhanced_search_engine import EnhancedSearchEngine
from search.sequential_thinking import (
    SequentialThinkingClient,
    SearchThinkingIntegration,
    ThinkingStrategy
)

console = Console()

async def demo_basic_thinking():
    """Demonstrate basic sequential thinking capabilities"""
    
    console.print("\n[bold cyan]Demo 1: Basic Sequential Thinking[/bold cyan]")
    console.print("-" * 60)
    
    client = SequentialThinkingClient(enable_logging=False)
    await client.connect()
    
    query = "How to optimize Python code for performance"
    
    console.print(f"[yellow]Query:[/yellow] {query}\n")
    console.print("[green]Sequential Thinking Process:[/green]")
    
    # Start thinking session
    session = await client.start_session(
        query=query,
        strategy=ThinkingStrategy.LINEAR,
        estimated_steps=4
    )
    
    # Step through thinking process
    thoughts = [
        "Analyzing query: 'How to optimize Python code for performance'. Key aspects: profiling, algorithms, data structures, and Python-specific optimizations.",
        "Common optimization areas: 1) Use built-in functions, 2) Optimize loops, 3) Choose right data structures, 4) Use NumPy for numerical ops, 5) Consider Cython/PyPy.",
        "Profiling is crucial: Use cProfile, line_profiler, memory_profiler to identify bottlenecks before optimizing. Measure, don't guess.",
        "Best practices: Profile first, optimize critical paths, use generators for memory efficiency, consider multiprocessing for CPU-bound tasks."
    ]
    
    for i, thought in enumerate(thoughts, 1):
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            task = progress.add_task(f"[cyan]Thought {i}/4...", total=1)
            
            result = await client.think(
                thought=thought,
                thought_number=i,
                total_thoughts=4,
                need_next=(i < 4)
            )
            
            progress.update(task, completed=1)
        
        console.print(f"  [dim]Step {i}:[/dim] {thought[:100]}...")
        await asyncio.sleep(0.5)
    
    await client.complete_session(solution="Optimization strategy developed")
    await client.disconnect()
    
    console.print("\n[green]✓ Thinking process completed![/green]")

async def demo_search_planning():
    """Demonstrate search strategy planning with sequential thinking"""
    
    console.print("\n[bold cyan]Demo 2: Search Strategy Planning[/bold cyan]")
    console.print("-" * 60)
    
    integration = SearchThinkingIntegration()
    
    queries = [
        "machine learning deployment best practices",
        "microservices vs monolithic architecture",
        "React hooks optimization techniques"
    ]
    
    for query in queries:
        console.print(f"\n[yellow]Planning search for:[/yellow] {query}")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            task = progress.add_task("[cyan]Planning search strategy...", total=1)
            
            # Mock intent object for demo
            class MockIntent:
                class Category:
                    value = "technical"
                primary_category = Category()
            
            strategies = await integration.plan_search_strategy(query, MockIntent())
            progress.update(task, completed=1)
        
        console.print("[green]Generated search strategies:[/green]")
        for i, strategy in enumerate(strategies, 1):
            console.print(f"  {i}. {strategy}")

async def demo_result_analysis():
    """Demonstrate result analysis with sequential thinking"""
    
    console.print("\n[bold cyan]Demo 3: Search Result Analysis[/bold cyan]")
    console.print("-" * 60)
    
    integration = SearchThinkingIntegration()
    
    # Mock search results
    mock_results = [
        {"title": "Python Performance Tips", "url": "example.com/1", "snippet": "Learn how to optimize Python code", "score": 0.95},
        {"title": "Advanced Python Optimization", "url": "example.com/2", "snippet": "Deep dive into Python performance", "score": 0.92},
        {"title": "Python Speed Guide", "url": "example.com/3", "snippet": "Make Python code faster", "score": 0.88},
        {"title": "Performance Best Practices", "url": "example.com/4", "snippet": "Python optimization techniques", "score": 0.85},
        {"title": "Profiling Python Applications", "url": "example.com/5", "snippet": "How to profile Python code", "score": 0.82}
    ]
    
    query = "Python performance optimization"
    
    console.print(f"[yellow]Analyzing results for:[/yellow] {query}")
    console.print(f"[dim]Found {len(mock_results)} results[/dim]\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True
    ) as progress:
        task = progress.add_task("[cyan]Analyzing results with sequential thinking...", total=1)
        
        analysis = await integration.analyze_results(query, mock_results)
        progress.update(task, completed=1)
    
    # Display analysis results
    panel_content = f"""[bold]Summary:[/bold]
{analysis['summary']}

[bold]Key Findings:[/bold]"""
    
    for finding in analysis['key_findings']:
        panel_content += f"\n  • {finding}"
    
    panel_content += "\n\n[bold]Patterns Identified:[/bold]"
    for pattern in analysis['patterns']:
        panel_content += f"\n  • {pattern}"
    
    panel_content += "\n\n[bold]Recommendations:[/bold]"
    for rec in analysis['recommendations']:
        panel_content += f"\n  ✓ {rec}"
    
    console.print(Panel(panel_content, title="Analysis Results", border_style="green"))

async def demo_enhanced_search():
    """Demonstrate the full enhanced search with sequential thinking"""
    
    console.print("\n[bold cyan]Demo 4: Enhanced Search Engine[/bold cyan]")
    console.print("-" * 60)
    
    engine = EnhancedSearchEngine(cache_dir="cache")
    
    query = "How to build scalable web applications with Python"
    
    console.print(f"[yellow]Search Query:[/yellow] {query}\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Running enhanced search with sequential thinking...", total=1)
        
        try:
            result = await engine.search_with_thinking(
                query=query,
                limit=5,
                use_thinking=True
            )
            progress.update(task, completed=1)
            
        except Exception as e:
            console.print(f"[red]Error during search: {e}[/red]")
            return
    
    # Display results
    console.print(f"\n[green]✓ Search completed![/green]")
    console.print(f"[dim]Processing time: {result['processing_time']:.2f}s[/dim]\n")
    
    if result.get('enhanced_queries_used'):
        console.print("[bold]Enhanced Queries Generated:[/bold]")
        for eq in result['enhanced_queries_used']:
            console.print(f"  • {eq}")
        console.print()
    
    if result.get('thinking_analysis'):
        console.print("[bold]Thinking Analysis:[/bold]")
        analysis = result['thinking_analysis']
        console.print(f"  Summary: {analysis.get('summary', 'N/A')}")
        console.print()
    
    if result.get('results'):
        table = Table(title="Search Results", show_header=True, header_style="bold magenta")
        table.add_column("#", style="dim", width=3)
        table.add_column("Title", width=40)
        table.add_column("Score", justify="right", width=8)
        table.add_column("URL", width=30)
        
        for i, r in enumerate(result['results'][:5], 1):
            table.add_row(
                str(i),
                r.title[:40],
                f"{r.score:.2f}",
                r.url[:30]
            )
        
        console.print(table)

async def interactive_demo():
    """Interactive demo where user can input queries"""
    
    console.print("\n[bold cyan]Demo 5: Interactive Sequential Thinking Search[/bold cyan]")
    console.print("-" * 60)
    console.print("[dim]Type 'quit' to exit[/dim]\n")
    
    engine = EnhancedSearchEngine(cache_dir="cache")
    
    while True:
        query = console.input("[yellow]Enter your search query: [/yellow]")
        
        if query.lower() in ['quit', 'exit', 'q']:
            console.print("[dim]Goodbye![/dim]")
            break
        
        if not query.strip():
            continue
        
        console.print()
        
        # Check if query seems complex
        is_complex = any(word in query.lower() for word in ['how to', 'why', 'what is', 'compare', 'versus', 'best'])
        
        if is_complex:
            console.print("[cyan]Complex query detected - engaging sequential thinking...[/cyan]")
            
            try:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console
                ) as progress:
                    task = progress.add_task("[cyan]Thinking and searching...", total=1)
                    
                    result = await engine.solve_complex_query(query)
                    progress.update(task, completed=1)
                
                # Display solution
                console.print(f"\n[green]Solution:[/green] {result['solution']}")
                
                if result.get('recommendations'):
                    console.print("\n[bold]Recommendations:[/bold]")
                    for rec in result['recommendations']:
                        console.print(f"  • {rec}")
                
                if result.get('search_results'):
                    console.print(f"\n[bold]Top Results:[/bold]")
                    for i, r in enumerate(result['search_results'][:3], 1):
                        console.print(f"  {i}. {r.title}")
                
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
        else:
            # Simple search
            try:
                result = await engine.search(query, limit=3)
                
                console.print(f"[green]Found {len(result.results)} results:[/green]")
                for i, r in enumerate(result.results, 1):
                    console.print(f"  {i}. {r.title}")
                    
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
        
        console.print()

async def main():
    """Run all demos"""
    
    console.print(Panel.fit(
        "[bold]Sequential Thinking Integration Demo[/bold]\n"
        "Demonstrating MCP Sequential Thinking server integration",
        border_style="cyan"
    ))
    
    demos = [
        ("Basic Sequential Thinking", demo_basic_thinking),
        ("Search Strategy Planning", demo_search_planning),
        ("Result Analysis", demo_result_analysis),
        ("Enhanced Search Engine", demo_enhanced_search),
        ("Interactive Demo", interactive_demo)
    ]
    
    console.print("\n[bold]Available Demos:[/bold]")
    for i, (name, _) in enumerate(demos, 1):
        console.print(f"  {i}. {name}")
    
    console.print(f"  {len(demos) + 1}. Run all demos")
    console.print("  0. Exit\n")
    
    choice = console.input("[yellow]Select demo (0-6): [/yellow]")
    
    try:
        choice = int(choice)
        
        if choice == 0:
            console.print("[dim]Goodbye![/dim]")
            return
        elif choice == len(demos) + 1:
            # Run all demos except interactive
            for name, demo_func in demos[:-1]:
                console.print(f"\n[bold magenta]Running: {name}[/bold magenta]")
                await demo_func()
                await asyncio.sleep(1)
        elif 1 <= choice <= len(demos):
            name, demo_func = demos[choice - 1]
            console.print(f"\n[bold magenta]Running: {name}[/bold magenta]")
            await demo_func()
        else:
            console.print("[red]Invalid choice[/red]")
            
    except ValueError:
        console.print("[red]Invalid input[/red]")
    except KeyboardInterrupt:
        console.print("\n[dim]Interrupted by user[/dim]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(
        level=logging.WARNING,  # Only show warnings and errors for cleaner demo
        format='%(message)s'
    )
    
    # Run the demo
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[dim]Goodbye![/dim]")