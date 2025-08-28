#!/usr/bin/env python3
"""
Command Line Interface for Multi-Dimensional Autonomous Search
"""

import os
import sys
import argparse
import json
from datetime import datetime
from autonomous_search import PurelyAutonomousSearch, format_autonomous_results
from format_results_table import format_to_table_json, display_table_preview, save_table_json

def main():
    parser = argparse.ArgumentParser(
        description='Multi-Dimensional Autonomous Search with Validation',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python search_cli.py "netherlands packaging companies"
  python search_cli.py "austin texas tech companies with series a funding" --verbose
  python search_cli.py "san francisco ai startups" --output results.json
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
    
    args = parser.parse_args()
    
    print("🚀 DYNAMIC DATA EXTRACTION SEARCH")
    print("=" * 60)
    print(f"Query: '{args.query}'")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("💡 Tip: Ask for specific data like 'CEO names', 'revenue', 'employee count'")
    print("=" * 60)
    
    try:
        # Create search system
        system = PurelyAutonomousSearch()
        
        # Execute search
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
                    for i, company in enumerate(companies[:5], 1):
                        name = company.get('company_name', company.get('name', 'Unknown'))
                        website = company.get('website', '')
                        completeness = company.get('enrichment_completeness', 0)
                        
                        website_str = f" | {website}" if website else ""
                        completeness_str = f" | Data: {completeness:.1%}" if completeness else ""
                        print(f"   {i}. {name}{website_str}{completeness_str}")
                        
                        # Show dynamic fields
                        for field in dynamic_fields[:3]:  # Show top 3 dynamic fields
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
                    for i, company in enumerate(validated[:5], 1):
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