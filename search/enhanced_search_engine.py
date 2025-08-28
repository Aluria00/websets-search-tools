"""
Enhanced Intelligent Search Engine with Sequential Thinking
Integrates sequential thinking for improved query understanding and result synthesis
"""

import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from search.intelligent_search_engine import IntelligentSearchEngine, SearchResponse
from search.sequential_thinking import SearchThinkingIntegration, ThinkingStrategy
from search.query_intelligence import QueryIntelligence

class EnhancedSearchEngine(IntelligentSearchEngine):
    """
    Enhanced version of IntelligentSearchEngine that uses Sequential Thinking
    for complex query planning and result analysis
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.thinking_integration = SearchThinkingIntegration()
        self.enable_thinking = True
        self.thinking_strategies = {
            'complex_queries': True,
            'result_synthesis': True,
            'strategy_planning': True
        }
        
        self.logger = logging.getLogger(__name__)
    
    async def search_with_thinking(
        self,
        query: str,
        limit: Optional[int] = None,
        use_thinking: bool = True
    ) -> Dict[str, Any]:
        """
        Enhanced search that uses sequential thinking for better results
        """
        
        start_time = datetime.now()
        
        # Analyze query intent first
        intent = self.query_intelligence.analyze_query(query)
        
        # Determine if we should use sequential thinking
        use_thinking = use_thinking and self.enable_thinking
        thinking_session = None
        enhanced_queries = []
        
        if use_thinking:
            self.logger.info("🧠 Engaging Sequential Thinking for enhanced search...")
            
            # Use sequential thinking to plan search strategy
            try:
                enhanced_queries = await self.thinking_integration.plan_search_strategy(
                    query=query,
                    intent=intent
                )
                self.logger.info(f"   Generated {len(enhanced_queries)} enhanced search strategies")
                
            except Exception as e:
                self.logger.warning(f"Sequential thinking planning failed: {e}, falling back to standard search")
                use_thinking = False
        
        # Execute searches (enhanced or standard)
        all_results = []
        
        if enhanced_queries:
            # Execute enhanced queries in parallel
            search_tasks = []
            for eq in enhanced_queries[:3]:  # Limit to top 3 to control costs
                search_tasks.append(self.search(eq, limit=5))
            
            search_responses = await asyncio.gather(*search_tasks, return_exceptions=True)
            
            # Aggregate results
            for response in search_responses:
                if isinstance(response, SearchResponse):
                    all_results.extend(response.results)
        else:
            # Fall back to standard search
            response = await self.search(query, limit=limit)
            all_results = response.results
        
        # Use sequential thinking to analyze and synthesize results if enabled
        analysis = None
        if use_thinking and all_results:
            try:
                self.logger.info("🔬 Analyzing results with Sequential Thinking...")
                
                # Convert results for analysis
                result_data = [
                    {
                        'title': r.title,
                        'url': r.url,
                        'snippet': r.snippet,
                        'score': r.score
                    }
                    for r in all_results[:10]
                ]
                
                analysis = await self.thinking_integration.analyze_results(
                    query=query,
                    results=result_data
                )
                
                self.logger.info("   Analysis complete")
                
            except Exception as e:
                self.logger.warning(f"Result analysis failed: {e}")
        
        # Build enhanced response
        processing_time = (datetime.now() - start_time).total_seconds()
        
        enhanced_response = {
            'query': query,
            'intent': intent,
            'results': all_results[:limit] if limit else all_results,
            'enhanced_queries_used': enhanced_queries,
            'thinking_analysis': analysis,
            'processing_time': processing_time,
            'thinking_enabled': use_thinking,
            'total_results': len(all_results)
        }
        
        return enhanced_response
    
    async def solve_complex_query(self, query: str) -> Dict[str, Any]:
        """
        Use sequential thinking to solve complex, multi-step queries
        """
        
        self.logger.info(f"🎯 Solving complex query: {query}")
        
        # Get context about the query
        intent = self.query_intelligence.analyze_query(query)
        context = {
            'intent': intent,
            'timestamp': datetime.now().isoformat()
        }
        
        # Use sequential thinking to solve
        solution, thinking_session = await self.thinking_integration.solve_complex_query(
            query=query,
            context=context
        )
        
        # Execute search based on solution
        search_response = await self.search(query)
        
        return {
            'query': query,
            'solution': solution,
            'thinking_session': thinking_session,
            'search_results': search_response.results[:10],
            'recommendations': self._generate_recommendations(solution, search_response)
        }
    
    def _generate_recommendations(
        self,
        solution: str,
        search_response: SearchResponse
    ) -> List[str]:
        """Generate actionable recommendations based on thinking and search results"""
        
        recommendations = []
        
        if search_response.results:
            recommendations.append(f"Review top {min(3, len(search_response.results))} results for comprehensive information")
        
        if search_response.suggestions:
            recommendations.append(f"Consider related searches: {', '.join(search_response.suggestions[:3])}")
        
        if solution and "complex" in solution.lower():
            recommendations.append("Break down the query into smaller, specific searches for detailed information")
        
        return recommendations

async def demo_enhanced_search():
    """Demonstration of the enhanced search with sequential thinking"""
    
    print("=" * 80)
    print("Enhanced Search Engine with Sequential Thinking - Demo")
    print("=" * 80)
    
    engine = EnhancedSearchEngine(cache_dir="cache")
    
    # Test queries
    test_queries = [
        "How to implement microservices architecture with Python",
        "Best practices for machine learning model deployment",
        "Comparison of React vs Vue.js for enterprise applications"
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        print("-" * 60)
        
        try:
            # Run enhanced search
            result = await engine.search_with_thinking(
                query=query,
                limit=5,
                use_thinking=True
            )
            
            # Display results
            print(f"✅ Found {result['total_results']} results")
            print(f"⏱️  Processing time: {result['processing_time']:.2f}s")
            
            if result.get('enhanced_queries_used'):
                print(f"🔀 Enhanced queries used:")
                for eq in result['enhanced_queries_used'][:3]:
                    print(f"   - {eq}")
            
            if result.get('thinking_analysis'):
                analysis = result['thinking_analysis']
                print(f"\n📊 Analysis Summary:")
                print(f"   {analysis.get('summary', 'N/A')}")
                
                if analysis.get('key_findings'):
                    print(f"\n🔑 Key Findings:")
                    for finding in analysis['key_findings'][:3]:
                        print(f"   • {finding}")
            
            print(f"\n📄 Top Results:")
            for i, r in enumerate(result['results'][:3], 1):
                print(f"   {i}. {r.title}")
                print(f"      URL: {r.url}")
                print(f"      Score: {r.score:.2f}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
        
        await asyncio.sleep(1)  # Rate limiting
    
    print("\n" + "=" * 80)
    print("Demo completed!")

if __name__ == "__main__":
    asyncio.run(demo_enhanced_search())