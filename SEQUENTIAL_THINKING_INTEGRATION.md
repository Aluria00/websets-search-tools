# Sequential Thinking Integration

This document explains how the MCP Sequential Thinking server has been integrated into your search application.

## Overview

The Sequential Thinking MCP server enables dynamic, reflective problem-solving through a structured thinking process. It has been integrated into your search application to enhance:

- **Query Understanding**: Better comprehension of complex search queries
- **Search Strategy Planning**: Generation of optimized search strategies
- **Result Analysis**: Intelligent synthesis of search results
- **Complex Problem Solving**: Multi-step reasoning for complex queries

## Architecture

```
Your Application
    ├── search/
    │   ├── intelligent_search_engine.py (existing)
    │   ├── sequential_thinking.py (NEW - MCP client integration)
    │   └── enhanced_search_engine.py (NEW - enhanced search with thinking)
    ├── demo_sequential_thinking.py (NEW - demonstration script)
    ├── test_sequential_thinking.py (NEW - test suite)
    └── setup_sequential_thinking.sh (NEW - setup script)
```

## Installation

### Prerequisites

- Python 3.7+
- Node.js and npm (for MCP server)
- Your existing search application dependencies

### Setup

1. Run the setup script:
```bash
chmod +x setup_sequential_thinking.sh
./setup_sequential_thinking.sh
```

2. Install Python dependencies (if not already installed):
```bash
pip install rich  # For the demo UI (optional)
```

3. The MCP server will be installed automatically via npx when first used.

## Core Components

### 1. SequentialThinkingClient (`search/sequential_thinking.py`)

The main client for interacting with the MCP server:

```python
from search.sequential_thinking import SequentialThinkingClient

# Initialize client
client = SequentialThinkingClient(
    use_docker=False,  # Use npx by default
    enable_logging=True
)

# Connect to server
await client.connect()

# Start a thinking session
session = await client.start_session(
    query="Your complex query",
    strategy=ThinkingStrategy.LINEAR,
    estimated_steps=5
)

# Execute thinking steps
result = await client.think(
    thought="Breaking down the problem...",
    thought_number=1,
    total_thoughts=5,
    need_next=True
)

# Complete session
await client.complete_session(solution="Solution found")
await client.disconnect()
```

### 2. SearchThinkingIntegration (`search/sequential_thinking.py`)

High-level integration for search-specific use cases:

```python
from search.sequential_thinking import SearchThinkingIntegration

integration = SearchThinkingIntegration()

# Plan search strategies
strategies = await integration.plan_search_strategy(
    query="machine learning deployment",
    intent=query_intent_object
)

# Analyze search results
analysis = await integration.analyze_results(
    query="your query",
    results=search_results_list
)

# Solve complex queries
solution, session = await integration.solve_complex_query(
    query="How to build scalable systems",
    context=optional_context
)
```

### 3. EnhancedSearchEngine (`search/enhanced_search_engine.py`)

Enhanced version of your search engine with sequential thinking:

```python
from search.enhanced_search_engine import EnhancedSearchEngine

# Initialize enhanced engine
engine = EnhancedSearchEngine(cache_dir="cache")

# Search with sequential thinking
result = await engine.search_with_thinking(
    query="your search query",
    limit=10,
    use_thinking=True  # Enable sequential thinking
)

# Access enhanced results
enhanced_queries = result['enhanced_queries_used']
thinking_analysis = result['thinking_analysis']
search_results = result['results']
```

## Thinking Strategies

The integration supports four thinking strategies:

1. **LINEAR**: Step-by-step sequential processing
2. **BRANCHING**: Explore multiple solution paths
3. **ITERATIVE**: Refine thoughts through iterations
4. **HYPOTHESIS**: Generate and test hypotheses

## Usage Examples

### Basic Search Enhancement

```python
from search.enhanced_search_engine import EnhancedSearchEngine

async def enhanced_search_example():
    engine = EnhancedSearchEngine()
    
    # Complex query that benefits from thinking
    result = await engine.search_with_thinking(
        query="How to optimize Python code for production",
        use_thinking=True
    )
    
    # Access thinking-enhanced results
    print(f"Enhanced queries: {result['enhanced_queries_used']}")
    print(f"Analysis: {result['thinking_analysis']['summary']}")
    
    for r in result['results'][:5]:
        print(f"- {r.title} (score: {r.score})")
```

### Complex Query Solving

```python
async def solve_complex_query():
    engine = EnhancedSearchEngine()
    
    result = await engine.solve_complex_query(
        "Compare microservices vs monolithic architecture for e-commerce"
    )
    
    print(f"Solution: {result['solution']}")
    print(f"Recommendations: {result['recommendations']}")
```

### Custom Thinking Session

```python
from search.sequential_thinking import SequentialThinkingClient, ThinkingStrategy

async def custom_thinking():
    client = SequentialThinkingClient()
    await client.connect()
    
    session = await client.start_session(
        query="Design a recommendation system",
        strategy=ThinkingStrategy.BRANCHING,
        estimated_steps=6
    )
    
    # Custom thinking process
    thoughts = [
        "Understanding requirements: user preferences, item features",
        "Exploring collaborative filtering approach",
        "Exploring content-based filtering approach",
        "Considering hybrid approach",
        "Evaluating scalability and performance",
        "Final architecture recommendation"
    ]
    
    for i, thought in enumerate(thoughts, 1):
        await client.think(
            thought=thought,
            thought_number=i,
            total_thoughts=6,
            need_next=(i < 6)
        )
    
    await client.complete_session()
    await client.disconnect()
```

## Testing

Run the test suite to verify the integration:

```bash
python test_sequential_thinking.py
```

This will test:
- Basic client connectivity
- Search integration functions
- Different thinking strategies
- Branching and revision capabilities
- Error handling

## Demo

Run the interactive demo to see the integration in action:

```bash
python demo_sequential_thinking.py
```

The demo includes:
1. Basic sequential thinking demonstration
2. Search strategy planning
3. Result analysis with thinking
4. Enhanced search engine demo
5. Interactive search with thinking

## Configuration

The integration can be configured through the `EnhancedSearchEngine` class:

```python
engine = EnhancedSearchEngine(
    cache_dir="cache",
    max_concurrent_crawls=10
)

# Enable/disable thinking features
engine.enable_thinking = True
engine.thinking_strategies = {
    'complex_queries': True,
    'result_synthesis': True,
    'strategy_planning': True
}
```

## Performance Considerations

- The MCP server adds ~1-3 seconds overhead for thinking operations
- Thinking is most beneficial for complex, multi-faceted queries
- Simple queries may not benefit from sequential thinking
- The system automatically determines when to use thinking based on query complexity

## Docker Support

For production deployments, you can use Docker:

```python
client = SequentialThinkingClient(use_docker=True)
```

Ensure the Docker image is available:
```bash
docker pull mcp/sequentialthinking
```

## Troubleshooting

### Server Connection Issues

If the MCP server fails to connect:

1. Verify npm is installed: `npm --version`
2. Test the server manually: `npx @modelcontextprotocol/server-sequential-thinking`
3. Check firewall/security settings
4. Try Docker mode as an alternative

### Performance Issues

If thinking is slow:

1. Reduce the number of thinking steps
2. Use simpler thinking strategies (LINEAR vs BRANCHING)
3. Enable thinking only for complex queries
4. Consider caching thinking results

### Integration Issues

If the integration doesn't work:

1. Check all dependencies are installed
2. Verify the MCP server is accessible
3. Review logs for error messages
4. Run the test suite to identify specific issues

## Future Enhancements

Potential improvements to consider:

1. **Caching**: Cache thinking results for similar queries
2. **Parallel Thinking**: Run multiple thinking sessions concurrently
3. **Learning**: Store and reuse successful thinking patterns
4. **Custom Strategies**: Implement domain-specific thinking strategies
5. **Monitoring**: Add metrics for thinking performance and effectiveness

## Support

For issues or questions:

1. Check the test suite for examples
2. Review the demo script for usage patterns
3. Enable logging for debugging
4. Consult the MCP Sequential Thinking documentation

## License

The integration code follows your project's license. The MCP Sequential Thinking server is MIT licensed.