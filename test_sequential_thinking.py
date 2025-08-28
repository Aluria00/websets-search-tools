#!/usr/bin/env python3
"""
Test script for Sequential Thinking integration
"""

import asyncio
import sys
import json
from datetime import datetime

# Add parent directory to path
sys.path.append('.')

from search.sequential_thinking import (
    SequentialThinkingClient,
    SearchThinkingIntegration,
    ThinkingStrategy,
    ThoughtNode,
    ThinkingSession
)

async def test_basic_client():
    """Test basic Sequential Thinking client functionality"""
    print("\n=== Test 1: Basic Client ===")
    
    client = SequentialThinkingClient(enable_logging=False)
    
    try:
        # Test connection
        connected = await client.connect()
        assert connected, "Failed to connect to Sequential Thinking server"
        print("✓ Connected to server")
        
        # Test session creation
        session = await client.start_session(
            query="Test query",
            strategy=ThinkingStrategy.LINEAR,
            estimated_steps=3
        )
        assert session is not None, "Failed to create session"
        assert session.query == "Test query", "Query not set correctly"
        print("✓ Session created")
        
        # Test thinking
        result = await client.think(
            thought="This is a test thought",
            thought_number=1,
            total_thoughts=3,
            need_next=True
        )
        assert result is not None, "No result from thinking"
        print("✓ Thinking step executed")
        
        # Test session completion
        completed_session = await client.complete_session(solution="Test solution")
        assert completed_session.completed == True, "Session not marked as completed"
        assert completed_session.solution == "Test solution", "Solution not set"
        print("✓ Session completed")
        
        # Disconnect
        await client.disconnect()
        print("✓ Disconnected from server")
        
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        await client.disconnect()
        return False

async def test_search_integration():
    """Test search thinking integration"""
    print("\n=== Test 2: Search Integration ===")
    
    integration = SearchThinkingIntegration()
    
    try:
        # Mock intent class
        class MockIntent:
            class Category:
                value = "technical"
            primary_category = Category()
        
        # Test search strategy planning
        strategies = await integration.plan_search_strategy(
            query="Python optimization techniques",
            intent=MockIntent()
        )
        assert strategies is not None, "No strategies returned"
        assert len(strategies) > 0, "Empty strategies list"
        assert "Python optimization techniques" in strategies[0], "Original query not in strategies"
        print(f"✓ Generated {len(strategies)} search strategies")
        
        # Test result analysis
        mock_results = [
            {"title": "Test Result 1", "url": "test1.com", "snippet": "Test snippet 1", "score": 0.9},
            {"title": "Test Result 2", "url": "test2.com", "snippet": "Test snippet 2", "score": 0.8}
        ]
        
        analysis = await integration.analyze_results(
            query="Test query",
            results=mock_results
        )
        assert analysis is not None, "No analysis returned"
        assert "summary" in analysis, "No summary in analysis"
        assert "key_findings" in analysis, "No key findings in analysis"
        print("✓ Result analysis completed")
        
        # Test complex query solving
        solution, session = await integration.solve_complex_query(
            query="How to build scalable systems",
            context={"test": True}
        )
        assert solution is not None, "No solution returned"
        assert session is not None, "No session returned"
        assert session.completed == True, "Session not completed"
        print("✓ Complex query solved")
        
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        return False

async def test_thinking_strategies():
    """Test different thinking strategies"""
    print("\n=== Test 3: Thinking Strategies ===")
    
    client = SequentialThinkingClient(enable_logging=False)
    
    try:
        await client.connect()
        
        strategies = [
            ThinkingStrategy.LINEAR,
            ThinkingStrategy.BRANCHING,
            ThinkingStrategy.ITERATIVE,
            ThinkingStrategy.HYPOTHESIS
        ]
        
        for strategy in strategies:
            session = await client.start_session(
                query=f"Test {strategy.value}",
                strategy=strategy,
                estimated_steps=2
            )
            
            # Execute a thought
            result = await client.think(
                thought=f"Testing {strategy.value} strategy",
                thought_number=1,
                total_thoughts=2
            )
            
            # Complete session
            await client.complete_session(solution=f"{strategy.value} tested")
            
            print(f"✓ {strategy.value} strategy tested")
        
        await client.disconnect()
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        await client.disconnect()
        return False

async def test_branching_and_revision():
    """Test branching and revision capabilities"""
    print("\n=== Test 4: Branching and Revision ===")
    
    client = SequentialThinkingClient(enable_logging=False)
    
    try:
        await client.connect()
        
        session = await client.start_session(
            query="Complex problem with multiple solutions",
            strategy=ThinkingStrategy.BRANCHING,
            estimated_steps=5
        )
        
        # Initial thought
        await client.think(
            thought="Initial approach to the problem",
            thought_number=1,
            total_thoughts=5
        )
        print("✓ Initial thought added")
        
        # Branch from thought 1
        await client.think(
            thought="Alternative approach (branch A)",
            thought_number=2,
            total_thoughts=5,
            branch_from=1,
            branch_id="branch_a"
        )
        print("✓ Created branch A")
        
        # Another branch from thought 1
        await client.think(
            thought="Another alternative (branch B)",
            thought_number=3,
            total_thoughts=5,
            branch_from=1,
            branch_id="branch_b"
        )
        print("✓ Created branch B")
        
        # Revise thought 1
        await client.think(
            thought="Revised initial approach with improvements",
            thought_number=4,
            total_thoughts=5,
            is_revision=True,
            revises_thought=1
        )
        print("✓ Revised thought 1")
        
        # Final conclusion
        await client.think(
            thought="Final solution combining best approaches",
            thought_number=5,
            total_thoughts=5,
            need_next=False
        )
        print("✓ Final thought added")
        
        await client.complete_session(solution="Multi-path solution found")
        await client.disconnect()
        
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        await client.disconnect()
        return False

async def test_error_handling():
    """Test error handling and edge cases"""
    print("\n=== Test 5: Error Handling ===")
    
    client = SequentialThinkingClient(enable_logging=False)
    
    try:
        # Test thinking without connection
        try:
            result = await client.think(
                thought="This should auto-connect",
                thought_number=1
            )
            print("✓ Auto-connection on think")
        except Exception:
            print("✗ Failed to auto-connect")
            return False
        
        # Test with very long thought
        long_thought = "Test " * 1000  # Very long thought
        result = await client.think(
            thought=long_thought,
            thought_number=2
        )
        print("✓ Handled long thought")
        
        # Test with special characters
        special_thought = "Test with special chars: @#$%^&*(){}[]|\\<>?'\""
        result = await client.think(
            thought=special_thought,
            thought_number=3
        )
        print("✓ Handled special characters")
        
        await client.disconnect()
        
        # Test reconnection
        await client.connect()
        print("✓ Reconnection successful")
        
        await client.disconnect()
        
        return True
        
    except Exception as e:
        print(f"✗ Test failed: {e}")
        await client.disconnect()
        return False

async def run_all_tests():
    """Run all tests"""
    print("=" * 50)
    print("Sequential Thinking Integration Tests")
    print("=" * 50)
    
    tests = [
        ("Basic Client", test_basic_client),
        ("Search Integration", test_search_integration),
        ("Thinking Strategies", test_thinking_strategies),
        ("Branching and Revision", test_branching_and_revision),
        ("Error Handling", test_error_handling)
    ]
    
    results = []
    
    for name, test_func in tests:
        try:
            result = await test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n✗ {name} crashed: {e}")
            results.append((name, False))
    
    # Summary
    print("\n" + "=" * 50)
    print("Test Summary")
    print("=" * 50)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASSED" if result else "✗ FAILED"
        print(f"{name:.<30} {status}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    return passed == total

if __name__ == "__main__":
    import logging
    
    # Suppress logs for cleaner test output
    logging.basicConfig(level=logging.ERROR)
    
    try:
        success = asyncio.run(run_all_tests())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nTests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nTest suite failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)