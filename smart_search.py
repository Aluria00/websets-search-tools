#!/usr/bin/env python3
"""
Smart Autonomous Search - Actually extracts the information users want
Goes deep into pages to get real company data based on query intent
"""

import os
import sys
import json
import re
from datetime import datetime
from typing import List, Dict, Any
import argparse
import time

# Set environment variables
os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'

from dotenv import load_dotenv
load_dotenv()

class SmartAutonomousSearch:
    """Smart search that actually extracts what users want based on query intent"""
    
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        
    def analyze_query_intent(self, user_query: str) -> Dict[str, Any]:
        """Analyze what the user actually wants from their query"""
        print(f"\n🧠 ANALYZING COMPLEX QUERY INTENT")
        
        query_lower = user_query.lower()
        
        intent = {
            'primary_goal': None,
            'industry': None,
            'location': None,
            'company_attributes': [],
            'data_needed': [],
            'search_strategy': 'directory_focused',
            'complex_criteria': [],
            'funding_stage': None,
            'team_attributes': [],
            'tech_requirements': []
        }
        
        # Determine primary goal
        if 'funding' in query_lower or '$' in query_lower or 'raised' in query_lower:
            intent['primary_goal'] = 'funding_information'
            intent['data_needed'] = ['company_name', 'funding_amount', 'funding_date', 'investors']
        elif 'startups' in query_lower:
            intent['primary_goal'] = 'startup_discovery'  
            intent['data_needed'] = ['company_name', 'description', 'founding_date', 'website']
        elif 'companies' in query_lower:
            intent['primary_goal'] = 'company_discovery'
            intent['data_needed'] = ['company_name', 'description', 'website', 'location']
        else:
            intent['primary_goal'] = 'business_intelligence'
            intent['data_needed'] = ['company_name', 'description', 'website']
        
        # Detect industry
        industries = {
            'tech': ['tech', 'technology', 'software', 'startup', 'digital'],
            'biotech': ['biotech', 'biotechnology', 'pharmaceutical', 'medical'],
            'finance': ['fintech', 'finance', 'financial', 'banking'],
            'manufacturing': ['manufacturing', 'industrial', 'production'],
            'packaging': ['packaging', 'container', 'materials']
        }
        
        for industry, terms in industries.items():
            if any(term in query_lower for term in terms):
                intent['industry'] = industry
                break
        
        # Detect location
        locations = ['austin', 'texas', 'san diego', 'california', 'netherlands', 'boston', 'new york']
        for location in locations:
            if location in query_lower:
                intent['location'] = location
                break
        
        # Detect complex criteria for sophisticated queries
        if 'series a' in query_lower:
            intent['funding_stage'] = 'Series A'
            intent['complex_criteria'].append('series_a_funding')
        
        if 'growing' in query_lower and 'team' in query_lower:
            intent['team_attributes'].append('growing_team')
            intent['complex_criteria'].append('growing_engineering_teams')
        
        if 'ci/cd' in query_lower or 'cicd' in query_lower:
            intent['tech_requirements'].append('CI/CD')
            intent['complex_criteria'].append('cicd_implementation')
        
        if 'recently' in query_lower:
            intent['company_attributes'].append('recent')
            intent['complex_criteria'].append('recent_activity')
        
        # Detect company attributes
        attributes = {
            'funded': ['funding', 'funded', 'raised', 'investment'],
            'large': ['large', 'big', 'major', 'enterprise'],
            'new': ['new', 'recent', 'latest', 'emerging'],
            'top': ['top', 'best', 'leading', 'biggest'],
            'growing': ['growing', 'expanding', 'scaling']
        }
        
        for attr, terms in attributes.items():
            if any(term in query_lower for term in terms):
                intent['company_attributes'].append(attr)
        
        print(f"✅ Complex Intent Analysis:")
        print(f"   Goal: {intent['primary_goal']}")
        print(f"   Industry: {intent['industry']}")
        print(f"   Location: {intent['location']}")
        print(f"   Funding Stage: {intent['funding_stage']}")
        print(f"   Complex Criteria: {intent['complex_criteria']}")
        print(f"   Team Attributes: {intent['team_attributes']}")
        print(f"   Tech Requirements: {intent['tech_requirements']}")
        print(f"   Attributes: {intent['company_attributes']}")
        
        return intent
    
    def generate_targeted_searches(self, user_query: str, intent: Dict) -> List[Dict]:
        """Generate searches for complex multi-criteria queries"""
        print(f"\n🎯 GENERATING COMPLEX CRITERIA SEARCHES")
        
        searches = []
        industry = intent['industry']
        location = intent['location']
        goal = intent['primary_goal']
        funding_stage = intent['funding_stage']
        complex_criteria = intent['complex_criteria']
        
        # Strategy 1: Series A funding specific searches
        if 'series_a_funding' in complex_criteria:
            searches.extend([
                {
                    'query': f'software companies Series A funding 2024 2025',
                    'strategy': 'series_a_focus',
                    'expected_sources': ['crunchbase', 'techcrunch', 'pitchbook'],
                    'extraction_focus': 'series_a_companies'
                },
                {
                    'query': f'startups raised Series A recently software',
                    'strategy': 'recent_series_a',
                    'expected_sources': ['venturebeat', 'techcrunch', 'crunchbase'],
                    'extraction_focus': 'recent_funding'
                }
            ])
        
        # Strategy 2: Growing tech teams
        if 'growing_engineering_teams' in complex_criteria:
            searches.extend([
                {
                    'query': f'software companies hiring engineers 2024 growing teams',
                    'strategy': 'growing_teams',
                    'expected_sources': ['built_in', 'glassdoor', 'linkedin'],
                    'extraction_focus': 'hiring_companies'
                },
                {
                    'query': f'tech startups expanding engineering teams',
                    'strategy': 'team_expansion',
                    'expected_sources': ['angel.co', 'wellfound', 'techjobs'],
                    'extraction_focus': 'expanding_startups'
                }
            ])
        
        # Strategy 3: CI/CD implementation
        if 'cicd_implementation' in complex_criteria:
            searches.extend([
                {
                    'query': f'companies implementing CI/CD DevOps practices',
                    'strategy': 'cicd_focus',
                    'expected_sources': ['devops.com', 'infoworld', 'techrepublic'],
                    'extraction_focus': 'devops_companies'
                }
            ])
        
        # Strategy 4: Fallback to general tech funding if no location
        if not location and goal == 'funding_information':
            searches.extend([
                {
                    'query': f'tech companies recent funding rounds startups',
                    'strategy': 'general_tech_funding',
                    'expected_sources': ['crunchbase', 'techcrunch', 'venturebeat'],
                    'extraction_focus': 'tech_funding'
                },
                {
                    'query': f'software startups Series A funding list',
                    'strategy': 'software_funding',
                    'expected_sources': ['crunchbase', 'pitchbook'],
                    'extraction_focus': 'software_series_a'
                }
            ])
        
        # Strategy 5: Comprehensive startup databases
        searches.extend([
            {
                'query': f'startup database software companies funding',
                'strategy': 'startup_database',
                'expected_sources': ['crunchbase', 'angel.co', 'f6s'],
                'extraction_focus': 'startup_listings'
            }
        ])
        
        print(f"Generated {len(searches)} targeted searches:")
        for i, search in enumerate(searches, 1):
            print(f"   {i}. [{search['strategy']}] {search['query']}")
        
        return searches
    
    def execute_and_classify_searches(self, searches: List[Dict]) -> List[Dict]:
        """Execute searches and classify results by usefulness"""
        print(f"\n🔍 EXECUTING TARGETED SEARCHES")
        
        classified_results = []
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                for i, search_info in enumerate(searches, 1):
                    query = search_info['query']
                    print(f"\n   {i}. Searching: '{query}'")
                    
                    try:
                        results = list(ddgs.text(query, max_results=4))
                        
                        for result in results:
                            # Classify each result for business value
                            classification = self._classify_business_result(result, search_info)
                            
                            if classification['is_valuable']:
                                classified_results.append({
                                    'search_query': query,
                                    'search_strategy': search_info['strategy'],
                                    'url': result.get('href', ''),
                                    'title': result.get('title', ''),
                                    'snippet': result.get('body', ''),
                                    'classification': classification,
                                    'raw_result': result
                                })
                                
                                print(f"      ✅ [{classification['result_type']}] {result.get('title', '')[:50]}...")
                        
                        time.sleep(2)
                        
                    except Exception as e:
                        print(f"      ❌ Search failed: {str(e)[:50]}")
                        continue
                        
        except ImportError:
            print("❌ Search capability not available")
            return []
        
        print(f"\n   📊 Found {len(classified_results)} valuable business results")
        return classified_results
    
    def _classify_business_result(self, result: Dict, search_info: Dict) -> Dict:
        """Classify if a search result contains valuable business information"""
        title = result.get('title', '').lower()
        snippet = result.get('body', '').lower()
        url = result.get('href', '').lower()
        
        # Known valuable business sites
        valuable_domains = [
            'built', 'crunchbase', 'linkedin', 'techcrunch', 'inc.com',
            'forbes', 'fastcompany', 'austin', 'chamber', 'bizjournal'
        ]
        
        # Directory indicators
        directory_signals = [
            'top companies', 'company directory', 'business directory', 'list of companies',
            'companies in', 'startups in', 'tech companies', 'funding rounds', 'raised'
        ]
        
        # Anti-patterns (results to avoid)
        avoid_signals = [
            'jobs', 'careers', 'hiring', 'wikipedia', 'definition', 'what is'
        ]
        
        # Scoring
        domain_score = sum(1 for domain in valuable_domains if domain in url or domain in title)
        directory_score = sum(1 for signal in directory_signals if signal in title or signal in snippet)
        avoid_score = sum(1 for signal in avoid_signals if signal in title or signal in snippet)
        
        is_valuable = domain_score > 0 or directory_score > 0
        is_valuable = is_valuable and avoid_score == 0
        
        # Determine result type
        result_type = 'unknown'
        if any(term in title or term in snippet for term in ['directory', 'list of', 'top companies', 'top 100', 'top packaging', 'companies in']):
            result_type = 'company_directory'
        elif any(term in title or term in snippet for term in ['funding', 'raised', 'investment']):
            result_type = 'funding_news'
        elif domain_score > 0:
            result_type = 'business_publication'
        elif any(term in title for term in ['top ', 'list', 'companies', 'businesses']):
            result_type = 'company_directory'  # Catch more directory-style results
        
        return {
            'is_valuable': is_valuable,
            'result_type': result_type,
            'domain_score': domain_score,
            'directory_score': directory_score,
            'avoid_score': avoid_score,
            'confidence': min((domain_score + directory_score) / 3.0, 1.0)
        }
    
    def extract_real_company_data(self, valuable_results: List[Dict], intent: Dict) -> List[Dict]:
        """Extract actual company information using AI and deep analysis"""
        print(f"\n🏢 EXTRACTING REAL COMPANY DATA")
        
        companies = []
        
        # Group results by type for specialized extraction
        directory_results = [r for r in valuable_results if r['classification']['result_type'] == 'company_directory']
        funding_results = [r for r in valuable_results if r['classification']['result_type'] == 'funding_news']
        
        print(f"   📁 Processing {len(directory_results)} directory results")
        print(f"   💰 Processing {len(funding_results)} funding results")
        
        # Process directory results with AI
        for result in directory_results[:3]:  # Limit to avoid rate limits
            extracted = self._ai_extract_from_directory(result, intent)
            companies.extend(extracted)
        
        # Process funding results with specialized patterns
        for result in funding_results[:3]:
            extracted = self._extract_from_funding_news(result, intent)
            companies.extend(extracted)
        
        # If we have too few results, try web scraping
        if len(companies) < 3 and directory_results:
            scraping_results = self._attempt_web_scraping(directory_results[:2], intent)
            companies.extend(scraping_results)
        
        # Deduplicate and validate
        companies = self._deduplicate_and_validate(companies)
        
        print(f"   📋 Extracted {len(companies)} real companies:")
        for i, company in enumerate(companies[:5], 1):
            name = company.get('name', 'Unknown')
            website = company.get('website', 'No website')
            funding = company.get('funding_amount', 'No funding info')
            print(f"      {i}. {name} | {website} | {funding}")
        
        return companies
    
    def _ai_extract_from_directory(self, result: Dict, intent: Dict) -> List[Dict]:
        """Use AI to extract company data from directory pages"""
        if not self.groq_api_key:
            return []
        
        companies = []
        
        try:
            from langchain_groq import ChatGroq
            
            llm = ChatGroq(
                model="llama3-8b-8192",
                api_key=self.groq_api_key,
                temperature=0
            )
            
            title = result.get('title', '')
            snippet = result.get('snippet', '')
            url = result.get('url', '')
            
            # Create focused prompt based on intent
            data_fields = intent.get('data_needed', ['company_name', 'description'])
            location = intent.get('location', '')
            industry = intent.get('industry', '')
            
            prompt = f"""
            Extract real company information from this business directory/listing page content.
            
            Page Title: {title}
            Content: {snippet[:800]}
            URL: {url}
            
            Focus on: {industry} companies in {location}
            
            Extract and return a JSON list with these fields for each company:
            {{
                "name": "actual company name",
                "description": "what the company does",
                "website": "company website if mentioned",
                "location": "company location",
                "industry": "company industry/sector"
            }}
            
            Rules:
            - Only include real companies, not page elements or navigation text
            - Skip generic terms like "See", "More", "View", etc.
            - Include website URLs when available
            - Maximum 5 companies
            
            Return format: [{{...}}, {{...}}]
            """
            
            response = llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Parse JSON response
            json_match = re.search(r'\[.*?\]', content, re.DOTALL)
            if json_match:
                try:
                    extracted_companies = json.loads(json_match.group())
                    
                    for company_data in extracted_companies:
                        if isinstance(company_data, dict) and company_data.get('name'):
                            name = company_data['name'].strip()
                            
                            if self._is_real_company_name(name):
                                company_data['source_url'] = result.get('url', '')
                                company_data['source_title'] = result.get('title', '')
                                company_data['extraction_method'] = 'ai_directory_extraction'
                                company_data['confidence'] = 0.9
                                companies.append(company_data)
                                
                except json.JSONDecodeError:
                    print(f"      ⚠️ AI response not valid JSON")
            
        except Exception as e:
            print(f"      ⚠️ AI extraction failed: {str(e)[:50]}")
        
        return companies
    
    def _extract_from_funding_news(self, result: Dict, intent: Dict) -> List[Dict]:
        """Extract companies from funding news with specific funding information"""
        companies = []
        
        title = result.get('title', '')
        snippet = result.get('snippet', '')
        text = f"{title} {snippet}"
        
        # Funding extraction patterns
        funding_patterns = [
            # "Company raises $XM"
            r'([A-Z][a-zA-Z\s&\-\.]{2,40})\s+(?:raises?|raised|secured?)\s+\$(\d+(?:\.\d+)?)\s*([MB])',
            # "Company closes $XM Series A"
            r'([A-Z][a-zA-Z\s&\-\.]{2,40})\s+(?:closes?|completed?)\s+\$(\d+(?:\.\d+)?)\s*([MB])\s+(?:Series|round)',
            # "$XM funding round for Company"  
            r'\$(\d+(?:\.\d+)?)\s*([MB])\s+.*?(?:for|to)\s+([A-Z][a-zA-Z\s&\-\.]{2,40})',
        ]
        
        for pattern in funding_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                groups = match.groups()
                
                if len(groups) >= 3:
                    # Extract company name and funding
                    company_name = groups[0] if groups[0] else groups[2]
                    amount = groups[1] if len(groups) > 1 else groups[0] 
                    unit = groups[2] if len(groups) > 2 and groups[2] in ['M', 'B'] else 'M'
                    
                    if company_name and amount and self._is_real_company_name(company_name):
                        amount_millions = float(amount) if unit == 'M' else float(amount) * 1000
                        
                        companies.append({
                            'name': company_name.strip(),
                            'funding_amount': f"${amount}{unit}",
                            'funding_millions': amount_millions,
                            'source_url': result.get('url', ''),
                            'source_title': result.get('title', ''),
                            'extraction_method': 'funding_news_extraction',
                            'confidence': 0.95,
                            'funding_context': match.group(0),
                            'description': f"Company that raised {amount}{unit} in funding"
                        })
        
        return companies
    
    def _attempt_web_scraping(self, directory_results: List[Dict], intent: Dict) -> List[Dict]:
        """Attempt to scrape directory pages for more company data"""
        print(f"      🕷️ Attempting to scrape directory pages...")
        
        companies = []
        
        try:
            # Use ScrapeGraphAI if available
            from scrapegraphai.graphs import SmartScraperGraph
            
            config = {
                "llm": {
                    "model": "llama3-8b-8192",
                    "api_key": self.groq_api_key,
                    "model_provider": "groq"
                },
                "verbose": False,
                "headless": True
            }
            
            for result in directory_results[:1]:  # Only scrape 1 to avoid being blocked
                url = result.get('url', '')
                if not url:
                    continue
                
                print(f"         🔍 Scraping: {url[:50]}...")
                
                scraping_prompt = f"""
                Extract company information from this business directory page.
                Return a JSON list of companies with: name, description, website, location.
                Focus on {intent.get('industry', 'technology')} companies.
                Maximum 10 companies.
                """
                
                try:
                    scraper = SmartScraperGraph(
                        prompt=scraping_prompt,
                        source=url,
                        config=config
                    )
                    
                    scraped_data = scraper.run()
                    
                    if scraped_data and isinstance(scraped_data, dict):
                        # Process scraped data
                        if 'companies' in str(scraped_data):
                            # Handle various response formats
                            company_data = scraped_data
                            if isinstance(company_data, list):
                                for company in company_data[:5]:
                                    if isinstance(company, dict) and company.get('name'):
                                        company['extraction_method'] = 'web_scraping'
                                        company['confidence'] = 0.8
                                        company['source_url'] = url
                                        companies.append(company)
                    
                    time.sleep(3)  # Be respectful to websites
                    
                except Exception as e:
                    print(f"         ❌ Scraping failed: {str(e)[:30]}")
                    continue
                    
        except ImportError:
            print(f"      ⚠️ Web scraping not available (ScrapeGraphAI not installed)")
        except Exception as e:
            print(f"      ⚠️ Web scraping error: {str(e)[:50]}")
        
        return companies
    
    def _is_real_company_name(self, name: str) -> bool:
        """Validate if this is a real company name vs page navigation/junk"""
        name = name.strip()
        
        if len(name) < 2 or len(name) > 80:
            return False
        
        # Filter out obvious page elements and navigation
        junk_terms = [
            'see', 'more', 'view', 'click', 'here', 'read', 'learn', 'get', 'find',
            'best', 'top', 'list', 'directory', 'jobs', 'careers', 'hiring', 'apply',
            'home', 'about', 'contact', 'news', 'blog', 'search', 'filter', 'sort',
            'jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec',
            'january', 'february', 'march', 'april', 'june', 'july', 'august', 'september', 
            'october', 'november', 'december', 'monday', 'tuesday', 'wednesday', 'thursday', 
            'friday', 'saturday', 'sunday', 'page', 'pages', 'next', 'previous', 'back',
            'leaders', 'market', 'overview', 'updated', 'recent', 'latest'
        ]
        
        name_lower = name.lower()
        if name_lower in junk_terms:
            return False
        
        # Must start with letter
        if not name[0].isalpha():
            return False
        
        # Should have reasonable complexity (not just single words like "See")
        if len(name.split()) == 1 and len(name) < 4:
            return False
        
        return True
    
    def _deduplicate_and_validate(self, companies: List[Dict]) -> List[Dict]:
        """Remove duplicates and validate company data"""
        seen = set()
        validated = []
        
        for company in companies:
            name = company.get('name', '').strip()
            name_key = name.lower()
            
            if name_key not in seen and self._is_real_company_name(name):
                seen.add(name_key)
                validated.append(company)
        
        return validated
    
    def search(self, user_query: str) -> Dict[str, Any]:
        """Execute smart autonomous search that extracts what users actually want"""
        print(f"🚀 SMART AUTONOMOUS SEARCH")
        print(f"Query: '{user_query}'")
        print("=" * 60)
        
        # Step 1: Analyze what user actually wants
        intent = self.analyze_query_intent(user_query)
        
        # Step 2: Generate targeted searches
        searches = self.generate_targeted_searches(user_query, intent)
        
        # Step 3: Execute and classify results
        valuable_results = self.execute_and_classify_searches(searches)
        
        if not valuable_results:
            return {
                "user_query": user_query,
                "intent": intent,
                "success": False,
                "error": "No valuable business results found",
                "companies": []
            }
        
        # Step 4: Extract real company data
        companies = self.extract_real_company_data(valuable_results, intent)
        
        # Sort by confidence and relevance
        companies.sort(key=lambda x: (
            x.get('funding_millions', 0),
            x.get('confidence', 0)
        ), reverse=True)
        
        results = {
            "user_query": user_query,
            "intent": intent,
            "timestamp": datetime.now().isoformat(),
            "methodology": "smart_autonomous_search",
            "search_strategies": [s['query'] for s in searches],
            "valuable_results_found": len(valuable_results),
            "companies_extracted": len(companies),
            "companies": companies,
            "success": len(companies) > 0
        }
        
        return results

def format_smart_results(results: Dict[str, Any]) -> str:
    """Format smart search results"""
    output = []
    output.append("=" * 80)
    output.append("🧠 SMART AUTONOMOUS SEARCH RESULTS")
    output.append("=" * 80)
    
    output.append(f"📝 Query: '{results.get('user_query', 'Unknown')}'")
    intent = results.get('intent', {})
    output.append(f"🎯 Intent: {intent.get('primary_goal', 'Unknown')}")
    output.append(f"🏭 Industry: {intent.get('industry', 'Unknown')}")  
    output.append(f"📍 Location: {intent.get('location', 'Unknown')}")
    output.append(f"✅ Success: {'YES' if results.get('success') else 'NO'}")
    output.append("")
    
    output.append(f"📊 Found {results.get('companies_extracted', 0)} companies from {results.get('valuable_results_found', 0)} valuable sources")
    output.append("")
    
    companies = results.get('companies', [])
    if companies:
        output.append("🏢 REAL COMPANIES DISCOVERED:")
        output.append("-" * 50)
        
        for i, company in enumerate(companies, 1):
            name = company.get('name', 'Unknown')
            output.append(f"\n{i}. {name}")
            
            if company.get('description'):
                output.append(f"   📋 {company['description'][:100]}...")
            
            if company.get('website'):
                output.append(f"   🌐 {company['website']}")
            
            if company.get('funding_amount'):
                output.append(f"   💰 Funding: {company['funding_amount']}")
            
            output.append(f"   🔍 Method: {company.get('extraction_method', 'unknown')}")
            output.append(f"   📊 Confidence: {company.get('confidence', 0):.2f}")
            output.append(f"   📄 Source: {company.get('source_title', '')[:50]}...")
    else:
        output.append("❌ No real companies discovered")
        if results.get('error'):
            output.append(f"   Error: {results['error']}")
    
    output.append("\n" + "=" * 80)
    return "\n".join(output)

def main():
    parser = argparse.ArgumentParser(description='Smart Autonomous Search - Extracts what you actually want')
    parser.add_argument('query', help='Search query')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show detailed output')
    parser.add_argument('--output', '-o', help='Output file')
    
    args = parser.parse_args()
    
    try:
        # Execute smart search
        system = SmartAutonomousSearch()
        results = system.search(args.query)
        
        # Save results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        json_file = f"smart_search_{timestamp}.json"
        
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        # Format and save readable results
        readable_output = format_smart_results(results)
        
        if args.output:
            output_file = args.output
        else:
            output_file = f"smart_search_report_{timestamp}.txt"
        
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
                print(f"\n✅ Found {len(companies)} REAL companies")
                for i, company in enumerate(companies[:3], 1):
                    name = company.get('name', 'Unknown')
                    website = company.get('website', '')
                    funding = company.get('funding_amount', '')
                    
                    details = []
                    if website: details.append(website)
                    if funding: details.append(funding)
                    
                    detail_str = f" | {' | '.join(details)}" if details else ""
                    print(f"   {i}. {name}{detail_str}")
            else:
                print(f"\n❌ No real companies found")
        
        return 0
        
    except Exception as e:
        print(f"❌ Smart search failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())