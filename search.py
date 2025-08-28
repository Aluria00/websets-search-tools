#!/usr/bin/env python3
"""
Universal Autonomous Search CLI
Easy one-line interface to test the autonomous search system
"""

import os
import sys
import argparse
import json
from datetime import datetime
from typing import Dict, Any

# Set environment variables
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

# Add current directory to path
sys.path.append('/Users/amirluria/Projects/websets-clone')

# Check if we're in virtual environment, if not, try to activate it
if 'VIRTUAL_ENV' not in os.environ:
    venv_path = '/Users/amirluria/Projects/websets-clone/venv'
    if os.path.exists(venv_path):
        # Add venv packages to path
        site_packages = os.path.join(venv_path, 'lib', 'python3.13', 'site-packages')
        if os.path.exists(site_packages):
            sys.path.insert(0, site_packages)

from dotenv import load_dotenv
load_dotenv()

def load_search_system(query_type: str = 'auto'):
    """Load appropriate search system based on query type or auto-detect"""
    
    try:
        # Import from the existing search directory
        if query_type == 'biotech' or (len(sys.argv) > 1 and 'biotech' in sys.argv[1].lower() and 'funding' in sys.argv[1].lower()):
            print("🧬 Loading Biotech/Funding Search System")
            # For now, use the hybrid search with specialized prompts
            from search.hybrid_search import AdvancedHybridSearch
            return AdvancedHybridSearch()
        
        elif query_type == 'general' or query_type == 'auto':
            print("🔍 Loading Hybrid Search System") 
            from search.hybrid_search import AdvancedHybridSearch
            return AdvancedHybridSearch()
        
        else:
            print("🔍 Loading Default Search System")
            from search.hybrid_search import AdvancedHybridSearch
            return AdvancedHybridSearch()
            
    except ImportError as e:
        print(f"❌ Failed to import search system: {e}")
        try:
            # Fallback to basic search functionality
            print("🔄 Attempting fallback to basic search...")
            return BasicSearchSystem()
        except:
            print("   Make sure you're running from the correct directory with dependencies installed")
            print("   Try: source venv/bin/activate && python3 search.py \"your query\"")
            raise

def format_results_for_display(results: Dict[str, Any]) -> str:
    """Format search results for easy reading"""
    
    output = []
    output.append("=" * 80)
    output.append("🎯 AUTONOMOUS SEARCH RESULTS")
    output.append("=" * 80)
    
    # Query and metadata
    output.append(f"📝 Query: '{results.get('user_query', 'Unknown')}'")
    output.append(f"🕒 Timestamp: {results.get('timestamp', 'Unknown')}")
    output.append(f"🔬 Method: {results.get('methodology', 'Unknown')}")
    output.append(f"✅ Success: {'YES' if results.get('success') else 'NO'}")
    output.append("")
    
    # Search strategies used
    if results.get('search_strategies') or results.get('search_queries'):
        output.append("📋 SEARCH STRATEGIES USED:")
        output.append("-" * 40)
        
        strategies = results.get('search_strategies', results.get('search_queries', []))
        for i, strategy in enumerate(strategies, 1):
            if isinstance(strategy, dict):
                query = strategy.get('query', str(strategy))
                strategy_name = strategy.get('strategy', 'unknown')
                output.append(f"   {i}. [{strategy_name}] {query}")
            else:
                output.append(f"   {i}. {strategy}")
        output.append("")
    
    # Results summary
    total_results = results.get('total_search_results', 0)
    companies_found = results.get('companies_extracted', results.get('total_companies_found', 0))
    final_count = len(results.get('final_companies', []))
    
    output.append("📊 SEARCH STATISTICS:")
    output.append("-" * 40)
    output.append(f"   🔍 Total search results: {total_results}")
    output.append(f"   🏢 Companies extracted: {companies_found}")
    output.append(f"   ✅ Final qualifying companies: {final_count}")
    output.append("")
    
    # Discovered companies
    final_companies = results.get('final_companies', [])
    if final_companies:
        output.append("🏢 COMPANIES DISCOVERED:")
        output.append("-" * 40)
        
        for i, company in enumerate(final_companies[:10], 1):  # Show top 10
            output.append(f"\n{i}. {company.get('name', 'Unknown Company')}")
            output.append(f"   Confidence: {company.get('confidence', 0):.2f}")
            output.append(f"   Method: {company.get('extraction_method', 'unknown')}")
            
            # Funding information (for biotech searches)
            funding_info = company.get('funding_info', {})
            if funding_info:
                amount = funding_info.get('amount', 'Unknown')
                output.append(f"   Funding: {amount}")
                meets_criteria = funding_info.get('meets_30m_threshold', False)
                output.append(f"   Meets Criteria: {'✅' if meets_criteria else '❌'}")
            
            # Funding status (alternative format)
            funding_status = company.get('funding_status')
            if funding_status:
                output.append(f"   Status: {funding_status}")
            
            # Website if found
            website = company.get('website', company.get('official_website'))
            if website:
                output.append(f"   Website: {website}")
            
            # Source information
            source_title = company.get('source_title', '')
            if source_title:
                output.append(f"   Source: {source_title[:60]}...")
        
        if len(final_companies) > 10:
            output.append(f"\n... and {len(final_companies) - 10} more companies")
    
    else:
        output.append("⚠️ NO COMPANIES DISCOVERED")
        error_msg = results.get('error', 'Unknown reason')
        output.append(f"   Reason: {error_msg}")
    
    output.append("\n" + "=" * 80)
    
    return "\n".join(output)

def save_detailed_results(results: Dict[str, Any], query: str) -> str:
    """Save detailed JSON results to file"""
    
    # Create filename based on query and timestamp
    safe_query = "".join(c for c in query if c.isalnum() or c in (' ', '-', '_')).rstrip()
    safe_query = safe_query.replace(' ', '_')[:30]
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"search_results_{safe_query}_{timestamp}.json"
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    return filename

def main():
    """Main CLI interface"""
    
    parser = argparse.ArgumentParser(
        description='Universal Autonomous Search System',
        epilog="""
Examples:
  python search.py "sustainable packaging companies Netherlands"
  python search.py "san diego biotech companies with funding" --type biotech
  python search.py "defense tech startups California" --verbose
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('query', 
                       help='Search query to execute')
    
    parser.add_argument('--type', '-t',
                       choices=['auto', 'biotech', 'general'],
                       default='auto',
                       help='Search system type (auto-detects by default)')
    
    parser.add_argument('--verbose', '-v',
                       action='store_true',
                       help='Show detailed execution logs')
    
    parser.add_argument('--output', '-o',
                       help='Output file for readable results (auto-generated if not specified)')
    
    parser.add_argument('--json-only', '-j',
                       action='store_true',
                       help='Only save JSON file, skip readable output')
    
    args = parser.parse_args()
    
    print(f"🚀 AUTONOMOUS SEARCH SYSTEM")
    print(f"Query: '{args.query}'")
    print("=" * 60)
    
    try:
        # Load appropriate search system
        search_system = load_search_system(args.type)
        
        # Execute search
        if hasattr(search_system, 'run_biotech_funding_search'):
            results = search_system.run_biotech_funding_search(args.query)
        elif hasattr(search_system, 'run_final_biotech_search'):
            results = search_system.run_final_biotech_search(args.query)
        elif hasattr(search_system, 'run_improved_search'):
            results = search_system.run_improved_search(args.query)
        else:
            results = search_system.search_businesses(args.query)
        
        # Save detailed JSON results
        json_filename = save_detailed_results(results, args.query)
        print(f"\n📁 Detailed results saved: {json_filename}")
        
        if not args.json_only:
            # Format and display/save readable results
            readable_output = format_results_for_display(results)
            
            if args.output:
                output_filename = args.output
            else:
                # Auto-generate readable filename
                safe_query = "".join(c for c in args.query if c.isalnum() or c in (' ', '-', '_')).rstrip()
                safe_query = safe_query.replace(' ', '_')[:30]
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                output_filename = f"search_report_{safe_query}_{timestamp}.txt"
            
            with open(output_filename, 'w', encoding='utf-8') as f:
                f.write(readable_output)
            
            print(f"📄 Readable report saved: {output_filename}")
            
            if args.verbose:
                print("\n" + readable_output)
            else:
                # Show summary
                final_companies = results.get('final_companies', [])
                if final_companies:
                    print(f"\n✅ SUCCESS: Found {len(final_companies)} companies")
                    print(f"📋 Top 3 discoveries:")
                    for i, company in enumerate(final_companies[:3], 1):
                        name = company.get('name', 'Unknown')
                        confidence = company.get('confidence', 0)
                        print(f"   {i}. {name} (confidence: {confidence:.2f})")
                else:
                    print(f"\n⚠️ No companies discovered")
        
        print(f"\n🎯 Search completed successfully!")
        return 0
        
    except KeyboardInterrupt:
        print(f"\n❌ Search interrupted by user")
        return 1
        
    except Exception as e:
        print(f"\n❌ Search failed: {str(e)}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())