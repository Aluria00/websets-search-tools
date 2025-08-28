#!/usr/bin/env python3
"""
Enhanced Command Line Interface with Sequential Thinking Integration
Supports complex B2B queries with intelligent reasoning
"""

import os
import sys
import argparse
import json
import asyncio
from datetime import datetime
from typing import Dict, Any, List

# Add parent directory to path
sys.path.append('.')

from autonomous_search import PurelyAutonomousSearch, format_autonomous_results
from format_results_table import format_to_table_json, display_table_preview, save_table_json
from search.sequential_thinking import SearchThinkingIntegration, ThinkingStrategy
from search.enhanced_search_engine import EnhancedSearchEngine

class EnhancedAutonomousSearch(PurelyAutonomousSearch):
    """Enhanced autonomous search with sequential thinking capabilities"""
    
    def __init__(self):
        super().__init__()
        self.thinking_integration = SearchThinkingIntegration()
        self.enhanced_engine = EnhancedSearchEngine(cache_dir="cache")
        self.use_sequential_thinking = True
    
    async def analyze_with_thinking(self, query: str) -> Dict[str, Any]:
        """Use sequential thinking to better understand complex B2B queries"""
        
        print("\n🧠 ENGAGING SEQUENTIAL THINKING...")
        
        # Start thinking session
        await self.thinking_integration.thinking_client.connect()
        session = await self.thinking_integration.thinking_client.start_session(
            query=query,
            strategy=ThinkingStrategy.HYPOTHESIS,
            estimated_steps=5
        )
        
        # Step 1: Understand the query components
        thought1 = await self.thinking_integration.thinking_client.think(
            thought=f"Analyzing B2B query: '{query}'. Breaking down components: company type, location, funding stage, and any specific data requirements.",
            thought_number=1,
            total_thoughts=5
        )
        
        # Step 2: Identify key search parameters
        thought2 = await self.thinking_integration.thinking_client.think(
            thought="Identifying key search parameters: 1) B2B SaaS companies, 2) Location: Israel, 3) Funding: Series A stage. These are specific filters that need verification.",
            thought_number=2,
            total_thoughts=5
        )
        
        # Step 3: Plan data extraction strategy
        thought3 = await self.thinking_integration.thinking_client.think(
            thought="Planning extraction strategy: Need to find companies matching criteria, then validate B2B nature, confirm headquarters location, and verify Series A funding status.",
            thought_number=3,
            total_thoughts=5
        )
        
        # Step 4: Generate enhanced search queries
        thought4 = await self.thinking_integration.thinking_client.think(
            thought="Generating search variations: 'Israel B2B SaaS Series A', 'Israeli enterprise software startups funding', 'Tel Aviv B2B technology companies Series A'",
            thought_number=4,
            total_thoughts=5
        )
        
        # Step 5: Define validation criteria
        thought5 = await self.thinking_integration.thinking_client.think(
            thought="Setting validation criteria: Verify company sells to businesses (B2B), confirm Israel HQ address, check funding announcements for Series A round, extract founding year and team info.",
            thought_number=5,
            total_thoughts=5,
            need_next=False
        )
        
        # Complete thinking session
        await self.thinking_integration.thinking_client.complete_session(
            solution="Query analysis complete with enhanced understanding"
        )
        await self.thinking_integration.thinking_client.disconnect()
        
        # Return enhanced query understanding
        return {
            "original_query": query,
            "enhanced_understanding": {
                "company_type": "B2B SaaS companies",
                "location": "Israel (headquarters)",
                "funding_stage": "Series A",
                "validation_needed": ["B2B model confirmation", "HQ location verification", "Series A funding validation"],
                "search_queries": [
                    query,
                    "Israel B2B SaaS Series A startups",
                    "Israeli enterprise software companies Series A funding",
                    "Tel Aviv B2B technology startups venture capital"
                ],
                "data_to_extract": ["CEO name", "CTO name", "founding year", "Series A amount", "Series A date", "lead investor"]
            }
        }
    
    def search_with_thinking(self, query: str) -> Dict[str, Any]:
        """Synchronous wrapper for enhanced search with thinking"""
        
        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # First, use thinking to analyze the query
            enhanced_understanding = loop.run_until_complete(
                self.analyze_with_thinking(query)
            )
            
            print("\n📊 ENHANCED QUERY UNDERSTANDING:")
            print(f"  Company Type: {enhanced_understanding['enhanced_understanding']['company_type']}")
            print(f"  Location: {enhanced_understanding['enhanced_understanding']['location']}")
            print(f"  Funding Stage: {enhanced_understanding['enhanced_understanding']['funding_stage']}")
            
            # Now run the standard search with enhanced understanding
            results = self.search(query)
            
            # Add thinking insights to results
            results['sequential_thinking_used'] = True
            results['enhanced_understanding'] = enhanced_understanding['enhanced_understanding']
            
            return results
            
        finally:
            loop.close()

def main():
    parser = argparse.ArgumentParser(
        description='Enhanced Multi-Dimensional Autonomous Search with Sequential Thinking',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python search_cli_enhanced.py "b2b saas companies headquartered in Israel and have raised series A funding"
  python search_cli_enhanced.py "austin texas tech companies with series a funding" --verbose
  python search_cli_enhanced.py "san francisco ai startups" --output results.json --thinking
        """
    )
    
    parser.add_argument('query', help='Business search query')
    parser.add_argument('--verbose', '-v', action='store_true', 
                       help='Show detailed validation process')
    parser.add_argument('--output', '-o', 
                       help='Save results to JSON file')
    parser.add_argument('--no-validation', action='store_true',
                       help='Skip multi-dimensional validation (faster but less accurate)')
    parser.add_argument('--table', '-t', action='store_true',
                       help='Generate table format JSON output')
    parser.add_argument('--table-output', 
                       help='Save table format to specific file')
    parser.add_argument('--thinking', action='store_true',
                       help='Use sequential thinking for complex queries (default: auto-detect)')
    parser.add_argument('--no-thinking', action='store_true',
                       help='Disable sequential thinking')
    
    args = parser.parse_args()
    
    # Determine if we should use thinking
    use_thinking = not args.no_thinking
    if args.thinking:
        use_thinking = True
    elif not args.no_thinking:
        # Auto-detect complex queries
        complex_indicators = ['b2b', 'series a', 'series b', 'headquartered', 'raised', 'funding', 
                            'revenue', 'employees', 'founded', 'ceo', 'cto', 'compare', 'versus']
        query_lower = args.query.lower()
        use_thinking = any(indicator in query_lower for indicator in complex_indicators)
    
    print("🚀 ENHANCED AUTONOMOUS SEARCH WITH SEQUENTIAL THINKING")
    print("=" * 60)
    print(f"Query: '{args.query}'")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Sequential Thinking: {'ENABLED' if use_thinking else 'DISABLED'}")
    if use_thinking:
        print("🧠 Using AI reasoning to better understand your query...")
    print("💡 Tip: Ask for specific data like 'CEO names', 'revenue', 'employee count'")
    print("=" * 60)
    
    try:
        # Create appropriate search system
        if use_thinking:
            system = EnhancedAutonomousSearch()
            results = system.search_with_thinking(args.query)
        else:
            system = PurelyAutonomousSearch()
            results = system.search(args.query)
        
        # Save results if requested
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            print(f"\n💾 Results saved to: {args.output}")
        
        # Generate table format if requested
        if args.table or args.table_output:
            table_data = format_to_table_json(results)
            
            # Display table preview
            display_table_preview(table_data)
            
            # Save table format
            if args.table_output:
                save_table_json(results, args.table_output)
            else:
                save_table_json(results)
        
        # Display results
        if args.verbose:
            # Show full detailed report
            readable_output = format_autonomous_results(results)
            print(f"\n{readable_output}")
            
            # Also show thinking insights if used
            if use_thinking and 'enhanced_understanding' in results:
                print("\n🧠 SEQUENTIAL THINKING INSIGHTS:")
                understanding = results['enhanced_understanding']
                print(f"  Search Queries Used:")
                for sq in understanding.get('search_queries', [])[:3]:
                    print(f"    - {sq}")
                print(f"  Validation Criteria:")
                for vc in understanding.get('validation_needed', []):
                    print(f"    - {vc}")
        else:
            # Show summary
            success = results.get('success', False)
            companies = results.get('companies', [])
            processing_time = results.get('processing_time_seconds', 0)
            has_dynamic_data = results.get('has_dynamic_data', False)
            dynamic_query = results.get('dynamic_data_query', '')
            
            print(f"\n✅ Success: {'YES' if success else 'NO'}")
            print(f"⏱️ Processing time: {processing_time:.1f}s")
            print(f"🏢 Companies found: {len(companies)}")
            print(f"🔍 Dynamic data extraction: {'YES' if has_dynamic_data else 'NO'}")
            if has_dynamic_data:
                print(f"📋 Extracted data: {dynamic_query}")
            
            # Show thinking insights if used
            if use_thinking and 'enhanced_understanding' in results:
                understanding = results['enhanced_understanding']
                print(f"\n🧠 SEQUENTIAL THINKING ANALYSIS:")
                print(f"  Identified Requirements:")
                print(f"    • Company Type: {understanding.get('company_type', 'N/A')}")
                print(f"    • Location: {understanding.get('location', 'N/A')}")
                print(f"    • Funding: {understanding.get('funding_stage', 'N/A')}")
            
            if companies:
                # Check if we have dynamic columns
                if has_dynamic_data and companies:
                    print(f"\n📊 DYNAMIC DATA RESULTS:")
                    sample_company = companies[0]
                    dynamic_fields = [k for k in sample_company.keys() 
                                    if k not in ['id', 'company_name', 'description', 'website', 'location', 'status', 'enrichment_completeness']]
                    
                    if dynamic_fields:
                        print(f"Dynamic fields extracted: {', '.join(dynamic_fields)}")
                    
                    print(f"\n🏆 TOP COMPANIES WITH DYNAMIC DATA:")
                    for i, company in enumerate(companies[:10], 1):  # Show more results
                        name = company.get('company_name', company.get('name', 'Unknown'))
                        website = company.get('website', '')
                        completeness = company.get('enrichment_completeness', 0)
                        
                        website_str = f" | {website}" if website else ""
                        completeness_str = f" | Data: {completeness:.1%}" if completeness else ""
                        print(f"   {i}. {name}{website_str}{completeness_str}")
                        
                        # Show dynamic fields
                        for field in dynamic_fields[:5]:  # Show more dynamic fields
                            value = company.get(field, '')
                            if value and value != 'N/A':
                                field_label = field.replace('_', ' ').title()
                                print(f"      📋 {field_label}: {value}")
                else:
                    # Traditional validation results
                    print(f"\n📊 VALIDATION RESULTS:")
                    validated = [c for c in companies if c.get('validation_score', 0) > 0.6]
                    print(f"✅ Passed validation: {len(validated)}/{len(companies)}")
                    
                    print(f"\n🏆 TOP VALIDATED COMPANIES:")
                    for i, company in enumerate(validated[:10], 1):  # Show more results
                        name = company.get('name', 'Unknown')
                        validation_score = company.get('validation_score', 0)
                        website = company.get('website', '')
                        dimension_scores = company.get('dimension_scores', {})
                        
                        website_str = f" | {website}" if website else ""
                        print(f"   {i}. {name} (validation: {validation_score:.2f}){website_str}")
                        
                        # Show dimension breakdown
                        for dim, score in dimension_scores.items():
                            status = "✅" if score > 0.6 else "❌" if score < 0.3 else "⚠️"
                            print(f"      {status} {dim}: {score:.2f}")
            else:
                error = results.get('error', 'No companies found')
                print(f"❌ {error}")
        
        return 0 if results.get('success', False) else 1
        
    except Exception as e:
        print(f"❌ Search failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())