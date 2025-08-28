#!/usr/bin/env python3
"""
Demonstration of Dynamic Data Extraction Capabilities
Shows how the system handles any user-requested information dynamically
"""

from dynamic_enrichment import DynamicDataExtractor
from format_results_table import format_to_table_json
import json

def demo_dynamic_field_parsing():
    """Demonstrate dynamic field parsing from various user queries"""
    
    print("🚀 DYNAMIC DATA EXTRACTION CAPABILITIES DEMO")
    print("=" * 80)
    print("This system can extract ANY information requested by users - not hardcoded fields!")
    print("=" * 80)
    
    extractor = DynamicDataExtractor()
    
    # Show various types of dynamic requests
    demo_queries = [
        {
            "query": "Find Tel Aviv B2B SaaS companies and get their CEO names and revenue",
            "description": "Classic CEO/revenue extraction"
        },
        {
            "query": "Show me NYC fintech startups with their CTO names and employee count", 
            "description": "Different role (CTO) and company size metric"
        },
        {
            "query": "List AI companies with their founding years and key customers",
            "description": "Historical data and business relationships"
        },
        {
            "query": "Find biotech companies and get their main products and funding amounts",
            "description": "Product information and funding details"
        },
        {
            "query": "Get Berlin mobility startups with their technology stack and office locations",
            "description": "Technical details and geographic information"
        },
        {
            "query": "Find e-commerce platforms and get their GMV and number of merchants",
            "description": "Business metrics specific to e-commerce"
        }
    ]
    
    for i, demo in enumerate(demo_queries, 1):
        print(f"\n{i}. {demo['description'].upper()}")
        print(f"Query: \"{demo['query']}\"")
        
        # Parse dynamic fields
        dynamic_fields = extractor.parse_dynamic_fields_from_query(demo['query'])
        
        if dynamic_fields:
            print("🔍 Dynamic Fields Identified:")
            for field in dynamic_fields:
                field_name = field.get('field_name', '')
                description = field.get('description', '')
                keywords = field.get('search_keywords', [])
                
                print(f"   ✅ {field_name}")
                print(f"      Description: {description}")
                print(f"      Keywords: {', '.join(keywords[:3])}")
        else:
            print("   ❌ No dynamic fields identified")
        print("-" * 60)

def demo_table_generation():
    """Demonstrate dynamic table column generation"""
    
    print("\n\n📊 DYNAMIC TABLE GENERATION DEMO")
    print("=" * 60)
    print("Tables are generated dynamically based on extracted data - no hardcoded columns!")
    
    # Simulate different types of extracted data
    scenarios = [
        {
            "name": "CEO & Revenue Extraction",
            "companies": [
                {
                    'company_name': 'Monday.com',
                    'description': 'Work OS platform for teams',
                    'website': 'https://monday.com', 
                    'location': 'Tel Aviv',
                    'ceo_name': 'Roy Mann',
                    'revenue': '$900M ARR',
                    'enrichment_completeness': 0.9
                },
                {
                    'company_name': 'Fiverr',
                    'description': 'Global freelance marketplace',
                    'website': 'https://fiverr.com',
                    'location': 'Tel Aviv', 
                    'ceo_name': 'Micha Kaufman',
                    'revenue': '$300M+ annual',
                    'enrichment_completeness': 0.8
                }
            ]
        },
        {
            "name": "CTO & Tech Stack Extraction", 
            "companies": [
                {
                    'company_name': 'Stripe',
                    'description': 'Online payment processing',
                    'website': 'https://stripe.com',
                    'location': 'San Francisco',
                    'cto_name': 'David Singleton', 
                    'technology_stack': 'Ruby, Scala, React, AWS',
                    'employee_count': '8000+',
                    'enrichment_completeness': 0.7
                }
            ]
        },
        {
            "name": "Founding & Client Extraction",
            "companies": [
                {
                    'company_name': 'Palantir',
                    'description': 'Data analytics platform',
                    'website': 'https://palantir.com',
                    'location': 'Denver',
                    'founding_year': '2003',
                    'key_clients': 'US Government, NHS, BP',
                    'main_products': 'Gotham, Foundry, Apollo',
                    'enrichment_completeness': 0.6
                }
            ]
        }
    ]
    
    for scenario in scenarios:
        print(f"\n📋 SCENARIO: {scenario['name']}")
        print("-" * 40)
        
        # Create mock results
        mock_results = {
            'user_query': f'Demo: {scenario["name"]}',
            'has_dynamic_data': True,
            'companies': scenario['companies'],
            'methodology': 'dynamic_data_extraction_search',
            'processing_time_seconds': 45.2
        }
        
        # Generate table
        table_data = format_to_table_json(mock_results)
        
        # Show columns
        print("Columns generated:")
        for col in table_data['columns']:
            if col['key'] != 'id':
                print(f"  • {col['label']} ({col['key']})")
        
        # Show sample data
        print(f"\nSample data for {scenario['companies'][0]['company_name']}:")
        sample_row = table_data['rows'][0]
        for key, value in sample_row.items():
            if key not in ['id', 'status'] and value and value != '':
                label = key.replace('_', ' ').title()
                print(f"  • {label}: {value}")

def demo_extraction_strategies():
    """Show the multi-strategy approach to data extraction"""
    
    print("\n\n🎯 MULTI-STRATEGY DATA EXTRACTION")
    print("=" * 60)
    print("The system uses 4 different strategies to find requested information:")
    
    strategies = [
        {
            "name": "Company Website Crawling",
            "description": "Crawls the company's official website for information",
            "use_case": "Best for: About pages, executive bios, product info"
        },
        {
            "name": "Targeted Search",
            "description": "Searches specifically for 'Company Name + requested data'", 
            "use_case": "Best for: Recent news, funding announcements, leadership changes"
        },
        {
            "name": "News & Articles",
            "description": "Focuses on news sources and press releases",
            "use_case": "Best for: Financial data, partnerships, milestones"
        },
        {
            "name": "Business Databases",
            "description": "Searches Crunchbase, LinkedIn company pages, etc.",
            "use_case": "Best for: Verified company data, employee counts, locations"
        }
    ]
    
    for i, strategy in enumerate(strategies, 1):
        print(f"\n{i}. {strategy['name']}")
        print(f"   How it works: {strategy['description']}")
        print(f"   {strategy['use_case']}")

if __name__ == "__main__":
    demo_dynamic_field_parsing()
    demo_table_generation()
    demo_extraction_strategies()
    
    print("\n\n🎉 DYNAMIC SYSTEM SUMMARY")
    print("=" * 60)
    print("✅ Parses ANY user-requested data fields (not just CEO/revenue)")
    print("✅ Dynamically generates table columns based on extracted data")
    print("✅ Uses multiple strategies to find information on actual websites")
    print("✅ Works with CEO names, CTO names, revenue, founding years, etc.")
    print("✅ No hardcoded fields - completely flexible to user requests")
    print("✅ Generates proper table output for any combination of data")
    
    print("\n💡 EXAMPLE QUERIES THE SYSTEM CAN HANDLE:")
    examples = [
        "Get London fintech companies with their head of engineering names",
        "Find SaaS companies and their annual recurring revenue",
        "List AI startups with their main investors and funding rounds",
        "Get e-commerce companies with their gross merchandise volume",
        "Find biotech companies with their lead scientist names and drug pipeline"
    ]
    
    for example in examples:
        print(f"   • \"{example}\"")
    
    print(f"\n🚀 The system is now truly dynamic - no more hardcoded limitations!")