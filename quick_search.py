#!/usr/bin/env python3
"""
Quick and simple autonomous search CLI
Standalone system that works without complex dependencies
"""

import os
import sys
import json
import re
from datetime import datetime
from typing import List, Dict, Any
import argparse

# Set environment variables
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

from dotenv import load_dotenv
load_dotenv()

class QuickAutonomousSearch:
    """Simple autonomous search system"""
    
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        
    def generate_search_queries(self, user_query: str) -> List[str]:
        """Generate intelligent search queries"""
        print(f"\n🎯 GENERATING SEARCH QUERIES")
        
        # Parse query components
        query_lower = user_query.lower()
        
        # Industry detection
        industries = {
            'tech': ['tech', 'technology', 'software', 'startup'],
            'biotech': ['biotech', 'biotechnology', 'pharmaceutical'],
            'defense': ['defense', 'military', 'aerospace'],
            'finance': ['fintech', 'finance', 'financial'],
            'packaging': ['packaging', 'container']
        }
        
        detected_industry = None
        for industry, terms in industries.items():
            if any(term in query_lower for term in terms):
                detected_industry = industry
                break
        
        # Location detection
        locations = {
            'austin': ['austin'],
            'texas': ['texas'],
            'san diego': ['san diego'],
            'california': ['california'],
            'netherlands': ['netherlands', 'dutch']
        }
        
        detected_location = None
        for location, terms in locations.items():
            if any(term in query_lower for term in terms):
                detected_location = location
                break
        
        # Generate targeted queries
        queries = []
        
        if detected_industry and detected_location:
            queries.extend([
                f"{detected_industry} companies {detected_location}",
                f"{detected_location} {detected_industry} startups",
                f"{detected_industry} businesses {detected_location}"
            ])
        
        # Funding-specific queries
        if 'funding' in query_lower or '$' in query_lower or 'million' in query_lower:
            if detected_industry and detected_location:
                queries.extend([
                    f"{detected_industry} {detected_location} funding raised",
                    f"{detected_location} {detected_industry} investment",
                    f"{detected_industry} startups {detected_location} series"
                ])
        
        # Fallback queries
        if not queries:
            queries = [user_query, f"{user_query} companies", f"{user_query} businesses"]
        
        print(f"Generated {len(queries)} search queries:")
        for i, query in enumerate(queries, 1):
            print(f"   {i}. {query}")
            
        return queries[:4]  # Limit to avoid rate limits
    
    def execute_searches(self, queries: List[str]) -> List[Dict]:
        """Execute search queries"""
        print(f"\n🔍 EXECUTING SEARCHES")
        
        all_results = []
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                for i, query in enumerate(queries, 1):
                    print(f"\n   {i}. Searching: '{query}'")
                    
                    try:
                        import time
                        results = list(ddgs.text(query, max_results=5))
                        
                        if results:
                            print(f"      ✅ Found {len(results)} results")
                            
                            for result in results:
                                all_results.append({
                                    'query': query,
                                    'url': result.get('href', ''),
                                    'title': result.get('title', ''),
                                    'snippet': result.get('body', ''),
                                    'raw_result': result
                                })
                        else:
                            print(f"      ❌ No results")
                        
                        time.sleep(2)  # Rate limiting
                        
                    except Exception as e:
                        print(f"      ❌ Search failed: {str(e)[:50]}")
                        continue
                        
        except ImportError:
            print("❌ DuckDuckGo search not available")
            print("   Try: pip install duckduckgo-search")
            return []
        except Exception as e:
            print(f"❌ Search system error: {e}")
            return []
        
        print(f"\n   📊 Total results collected: {len(all_results)}")
        return all_results
    
    def extract_companies(self, results: List[Dict]) -> List[Dict]:
        """Extract companies from search results"""
        print(f"\n🏢 EXTRACTING COMPANIES")
        
        companies = []
        
        for result in results:
            title = result.get('title', '')
            snippet = result.get('snippet', '')
            text = f"{title} {snippet}"
            
            # Filter out educational content
            if any(term in text.lower() for term in ['wikipedia', 'britannica', 'definition']):
                continue
            
            # Look for company patterns
            patterns = [
                # Companies with suffixes
                r'\b([A-Z][a-zA-Z\s&\-\.]{2,40}(?:\s+(?:Inc\.?|LLC|Corp\.?|Ltd\.?|Company)))\b',
                
                # Companies in titles (before separators)
                r'^([A-Z][a-zA-Z\s&\-\.]{3,40})(?:\s*[\|\-–])',
                
                # Funding patterns
                r'\b([A-Z][a-zA-Z\s&\-\.]{2,40})\s+(?:raises?|raised|gets?|secures?)\s+\$',
                
                # General company patterns
                r'\b([A-Z][a-zA-Z\s&\-\.]{3,30})\b(?=.*(?:company|startup|business|firm))',
            ]
            
            for pattern in patterns:
                matches = re.finditer(pattern, text, re.MULTILINE)
                for match in matches:
                    company_name = match.group(1).strip()
                    
                    if self._is_valid_company_name(company_name):
                        # Look for funding information
                        funding_info = self._extract_funding_info(text, company_name)
                        
                        companies.append({
                            'name': company_name,
                            'source_url': result.get('url', ''),
                            'source_title': result.get('title', ''),
                            'extraction_method': 'pattern_matching',
                            'confidence': 0.8,
                            'context': text[max(0, match.start()-50):match.end()+50],
                            'funding_info': funding_info
                        })
        
        # Remove duplicates
        seen = set()
        unique_companies = []
        for company in companies:
            name_key = company['name'].lower().strip()
            if name_key not in seen:
                seen.add(name_key)
                unique_companies.append(company)
        
        print(f"   📋 Extracted {len(unique_companies)} unique companies:")
        for i, company in enumerate(unique_companies[:5], 1):
            funding = company.get('funding_info', {})
            funding_str = f" - {funding.get('amount', 'No funding info')}" if funding else ""
            print(f"      {i}. {company['name']}{funding_str}")
        
        return unique_companies
    
    def _is_valid_company_name(self, name: str) -> bool:
        """Validate company name"""
        name = name.strip()
        
        if len(name) < 3 or len(name) > 50:
            return False
        
        if not name[0].isalpha():
            return False
        
        # Filter false positives
        false_positives = [
            'austin', 'texas', 'california', 'companies', 'startups', 
            'the', 'and', 'or', 'in', 'with', 'million', 'funding'
        ]
        
        name_lower = name.lower()
        if any(fp in name_lower for fp in false_positives):
            return False
        
        return True
    
    def _extract_funding_info(self, text: str, company_name: str) -> Dict:
        """Extract funding information for a company"""
        funding_patterns = [
            rf'{re.escape(company_name)}.*?raised.*?\$(\d+(?:\.\d+)?)\s*([MB])',
            rf'{re.escape(company_name)}.*?\$(\d+(?:\.\d+)?)\s*([MB]).*?(?:series|funding)',
            rf'\$(\d+(?:\.\d+)?)\s*([MB]).*?{re.escape(company_name)}'
        ]
        
        for pattern in funding_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount = match.group(1)
                unit = match.group(2).upper()
                
                amount_millions = float(amount) if unit == 'M' else float(amount) / 1000
                
                return {
                    'amount': f"${amount}{unit}",
                    'amount_millions': amount_millions,
                    'context': match.group(0)
                }
        
        return {}
    
    def search(self, user_query: str) -> Dict[str, Any]:
        """Execute complete autonomous search"""
        print(f"🚀 QUICK AUTONOMOUS SEARCH")
        print(f"Query: '{user_query}'")
        print("=" * 60)
        
        # Step 1: Generate search queries
        queries = self.generate_search_queries(user_query)
        
        # Step 2: Execute searches
        search_results = self.execute_searches(queries)
        
        if not search_results:
            return {
                "user_query": user_query,
                "success": False,
                "error": "No search results obtained",
                "companies": []
            }
        
        # Step 3: Extract companies
        companies = self.extract_companies(search_results)
        
        # Sort by confidence and funding
        companies.sort(key=lambda x: (
            x.get('funding_info', {}).get('amount_millions', 0),
            x['confidence']
        ), reverse=True)
        
        results = {
            "user_query": user_query,
            "timestamp": datetime.now().isoformat(),
            "methodology": "quick_autonomous_search",
            "search_queries": queries,
            "total_search_results": len(search_results),
            "companies_found": len(companies),
            "companies": companies,
            "success": len(companies) > 0
        }
        
        return results

def format_results(results: Dict[str, Any]) -> str:
    """Format results for display"""
    output = []
    output.append("=" * 80)
    output.append("🎯 QUICK AUTONOMOUS SEARCH RESULTS")
    output.append("=" * 80)
    
    output.append(f"📝 Query: '{results.get('user_query', 'Unknown')}'")
    output.append(f"✅ Success: {'YES' if results.get('success') else 'NO'}")
    output.append("")
    
    if results.get('search_queries'):
        output.append("📋 Search Queries Used:")
        for i, query in enumerate(results['search_queries'], 1):
            output.append(f"   {i}. {query}")
        output.append("")
    
    output.append(f"📊 Found {results.get('companies_found', 0)} companies from {results.get('total_search_results', 0)} search results")
    output.append("")
    
    companies = results.get('companies', [])
    if companies:
        output.append("🏢 Companies Discovered:")
        output.append("-" * 40)
        
        for i, company in enumerate(companies, 1):
            output.append(f"\n{i}. {company.get('name', 'Unknown')}")
            output.append(f"   Confidence: {company.get('confidence', 0):.2f}")
            
            funding = company.get('funding_info', {})
            if funding:
                output.append(f"   Funding: {funding.get('amount', 'Unknown')}")
            
            output.append(f"   Source: {company.get('source_title', '')[:50]}...")
    else:
        output.append("❌ No companies discovered")
        if results.get('error'):
            output.append(f"   Error: {results['error']}")
    
    output.append("\n" + "=" * 80)
    return "\n".join(output)

def main():
    parser = argparse.ArgumentParser(description='Quick Autonomous Search')
    parser.add_argument('query', help='Search query')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show detailed output')
    parser.add_argument('--output', '-o', help='Output file')
    
    args = parser.parse_args()
    
    try:
        # Execute search
        system = QuickAutonomousSearch()
        results = system.search(args.query)
        
        # Save JSON results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        json_file = f"quick_search_{timestamp}.json"
        
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        # Format and save/show readable results
        readable_output = format_results(results)
        
        if args.output:
            output_file = args.output
        else:
            output_file = f"quick_search_report_{timestamp}.txt"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(readable_output)
        
        print(f"\n📁 Results saved:")
        print(f"   JSON: {json_file}")
        print(f"   Report: {output_file}")
        
        if args.verbose:
            print(f"\n{readable_output}")
        else:
            # Show summary
            companies = results.get('companies', [])
            if companies:
                print(f"\n✅ Found {len(companies)} companies")
                for i, company in enumerate(companies[:3], 1):
                    funding = company.get('funding_info', {})
                    funding_str = f" - {funding.get('amount')}" if funding else ""
                    print(f"   {i}. {company['name']}{funding_str}")
            else:
                print(f"\n❌ No companies found")
        
        return 0
        
    except Exception as e:
        print(f"❌ Search failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())