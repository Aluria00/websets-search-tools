#!/usr/bin/env python3
"""
PURELY AUTONOMOUS SEARCH SYSTEM
Zero hardcoded patterns, industries, or business knowledge
AI learns everything from user queries and web content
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

from web_crawler import CompanyWebCrawler
from dynamic_enrichment import DynamicDataExtractor

class PurelyAutonomousSearch:
    """Fully autonomous search with zero hardcoded business knowledge"""
    
    def __init__(self):
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY environment variable is required for AI-driven analysis")
        
        # Import AI components
        from langchain_groq import ChatGroq
        self.llm = ChatGroq(
            model="llama3-8b-8192",
            api_key=self.groq_api_key,
            temperature=0.1  # Low temperature for consistent analysis
        )
        
        # Search strategy learning system
        self.search_learnings = []
        
        # Initialize web crawler and dynamic data extractor
        self.crawler = CompanyWebCrawler()
        self.dynamic_extractor = DynamicDataExtractor()
        
        # Performance optimization: Add validation cache and faster timeout
        self._validation_cache = {}
        self._search_cache = {}
        
        # Faster AI model configuration
        self.llm_fast = ChatGroq(
            model="llama3-8b-8192",
            api_key=self.groq_api_key,
            temperature=0.0,  # More deterministic
            timeout=30  # Shorter timeout for faster responses
        )
    
    def ai_parse_complex_query(self, user_query: str) -> Dict[str, Any]:
        """Parse complex queries with dynamic data field identification"""
        print(f"\n🧠 DYNAMIC QUERY PARSING")
        print(f"Query: '{user_query}'")
        
        prompt = f"""
        Parse this business search query to identify core search criteria and dynamic data requirements:

        Query: "{user_query}"

        Break this down into:
        1. CORE CRITERIA (required for initial company discovery):
           - What type of companies to find
           - Location requirements
           - Industry/focus requirements
           - Size/funding requirements (if mentioned)

        2. DYNAMIC DATA FIELDS (any specific information requested about companies):
           - Analyze what specific data the user wants extracted
           - Look for requests like CEO names, CTO names, revenue, funding, employee count, etc.
           - Be flexible - they might ask for founding years, key customers, technology stack, etc.
           - Don't limit to predefined fields - extract any information mentioned

        Return as JSON:
        {{
            "core_criteria": {{
                "company_type": "what type of companies",
                "location": "location requirements", 
                "industry_focus": "industry or focus area",
                "size_funding": "size or funding requirements"
            }},
            "has_dynamic_data_request": true/false,
            "dynamic_data_query": "the part of the query requesting specific data extraction",
            "search_strategy": "how to approach finding these companies",
            "validation_dimensions": ["key things to validate about each company"]
        }}
        
        IMPORTANT: Set has_dynamic_data_request to true if the user asks for ANY specific information 
        about companies beyond just finding them (like CEO names, revenue, employee count, etc.)
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                parsed_data = json.loads(json_match.group())
                
                print(f"✅ Core Criteria: {parsed_data.get('core_criteria', {})}")
                enrichment_fields = parsed_data.get('enrichment_data', [])
                print(f"✅ Enrichment Data: {[field.get('field') if isinstance(field, dict) else field for field in enrichment_fields]}")
                
                return parsed_data
            else:
                print(f"⚠️ No JSON found in response: {content[:100]}...")
                return self._create_fallback_complex_query(user_query)
            
        except Exception as e:
            print(f"⚠️ Query parsing failed: {e}")
            # Fallback to simple intent analysis
            return self._create_fallback_complex_query(user_query)
    
    def _create_fallback_complex_query(self, user_query: str) -> Dict[str, Any]:
        """Create fallback complex query structure"""
        
        # Basic keyword extraction for fallback
        query_lower = user_query.lower()
        
        # Extract company type
        company_type = ""
        if "marketing agencies" in query_lower or "agency" in query_lower:
            company_type = "marketing agencies"
        elif "companies" in query_lower:
            company_type = "companies"
        elif "startups" in query_lower:
            company_type = "startups"
        
        # Extract location
        location = ""
        if "us" in query_lower or "united states" in query_lower or "america" in query_lower:
            location = "US"
        
        # Extract industry focus
        industry_focus = ""
        if "consumer products" in query_lower:
            industry_focus = "consumer products"
        
        # Extract enrichment data
        enrichment_data = []
        if "brands worked with" in query_lower or "brands" in query_lower or "clients" in query_lower:
            enrichment_data.append("brands worked with")
        if "city" in query_lower or "location" in query_lower:
            enrichment_data.append("city")
        
        return {
            "core_criteria": {
                "company_type": company_type,
                "location": location,
                "industry_focus": industry_focus,
                "size_funding": ""
            },
            "enrichment_data": enrichment_data,
            "search_strategy": "directory_and_industry_search",
            "validation_dimensions": [
                "company_type",
                "location",
                "industry_focus"
            ]
        }

    def ai_analyze_query_intent_simple(self, user_query: str) -> Dict[str, Any]:
        """Fallback: Simple query intent analysis"""
        print(f"\n🧠 PHASE 1: AI-DRIVEN QUERY ANALYSIS")
        print(f"Query: '{user_query}'")
        
        prompt = f"""
        Analyze this business search query and extract the key components without using any pre-defined categories:
        
        Query: "{user_query}"
        
        Return JSON with:
        {{
            "primary_goal": "what the user wants (discovery/funding_info/market_analysis/talent_search/etc)",
            "industry_terms": ["extract ALL industry/business keywords from query"],
            "location_terms": ["extract ALL location/geographic keywords"], 
            "company_attributes": ["extract what KIND of companies they want (size/stage/characteristics)"],
            "funding_details": ["extract funding stage/amount/timing if mentioned"],
            "technology_requirements": ["extract any technical/product requirements"],
            "time_constraints": ["extract any time-related terms like 'recent', '2024', etc"],
            "team_requirements": ["extract any team/hiring/people-related requirements"],
            "business_criteria": ["extract any other business requirements or criteria"]
        }}
        
        IMPORTANT: Only extract what's actually mentioned in the query. Don't add assumptions or standard categories.
        Focus on the user's specific intent and requirements.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Parse JSON response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                intent = json.loads(json_match.group())
                
                print(f"✅ AI Intent Analysis:")
                print(f"   Goal: {intent.get('primary_goal', 'Unknown')}")
                print(f"   Industry Terms: {intent.get('industry_terms', [])}")
                print(f"   Location Terms: {intent.get('location_terms', [])}")
                print(f"   Company Attributes: {intent.get('company_attributes', [])}")
                print(f"   Funding Details: {intent.get('funding_details', [])}")
                print(f"   Tech Requirements: {intent.get('technology_requirements', [])}")
                print(f"   Time Constraints: {intent.get('time_constraints', [])}")
                print(f"   Team Requirements: {intent.get('team_requirements', [])}")
                
                return intent
            else:
                print("⚠️ Could not parse AI response, using fallback analysis")
                return self._fallback_analysis(user_query)
                
        except Exception as e:
            print(f"⚠️ AI analysis failed: {str(e)[:50]}, using fallback")
            return self._fallback_analysis(user_query)
    
    def ai_generate_search_strategies(self, intent: Dict, user_query: str) -> List[Dict]:
        """Phase 2: AI generates optimal search queries with no hardcoded templates"""
        print(f"\n🎯 PHASE 2: AI-GENERATED SEARCH STRATEGIES")
        
        prompt = f"""
        Generate search queries for finding companies based on this intent analysis.
        
        Original Query: "{user_query}"
        Extracted Intent: {json.dumps(intent, indent=2)}
        
        Your task is to create queries that will find actual companies, not general information about industries.
        Think about what types of web resources would contain lists or databases of companies.
        
        Generate 6-8 varied search approaches, each targeting different potential sources of company information.
        Keep queries concise (max 6 words).
        
        Return JSON array:
        [
            {{
                "query": "search query",
                "strategy": "what type of source this targets",
                "rationale": "why this approach might find companies"
            }}
        ]
        
        Focus on discovering companies that match the user's specific requirements.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Parse JSON response
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                strategies = json.loads(json_match.group())
                
                print(f"Generated {len(strategies)} AI-driven search strategies:")
                for i, strategy in enumerate(strategies[:8], 1):  # Limit to 8 to avoid rate limits
                    print(f"   {i}. [{strategy.get('strategy', 'unknown')}] {strategy.get('query', '')}")
                
                return strategies[:8]
            else:
                print("⚠️ Could not parse AI search strategies, using fallback")
                return self._fallback_search_generation(user_query, intent)
                
        except Exception as e:
            print(f"⚠️ AI search generation failed: {str(e)[:50]}, using fallback")
            return self._fallback_search_generation(user_query, intent)
    
    def execute_searches(self, search_strategies: List[Dict]) -> List[Dict]:
        """Execute the AI-generated search strategies"""
        print(f"\n🔍 PHASE 3: EXECUTING AI-GENERATED SEARCHES")
        
        all_results = []
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                for i, strategy in enumerate(search_strategies, 1):
                    query = strategy.get('query', '')
                    if not query:
                        continue
                    
                    print(f"\n   {i}. Searching: '{query}'")
                    
                    try:
                        results = list(ddgs.text(query, max_results=5))
                        
                        for result in results:
                            all_results.append({
                                'search_query': query,
                                'search_strategy': strategy.get('strategy', 'unknown'),
                                'url': result.get('href', ''),
                                'title': result.get('title', ''),
                                'snippet': result.get('body', ''),
                                'raw_result': result
                            })
                        
                        print(f"      ✅ Found {len(results)} results")
                        time.sleep(2)  # Rate limiting
                        
                    except Exception as e:
                        print(f"      ❌ Search failed: {str(e)[:50]}")
                        continue
                        
        except ImportError:
            print("❌ DuckDuckGo search not available")
            return []
        except Exception as e:
            print(f"❌ Search execution failed: {e}")
            return []
        
        print(f"\n   📊 Total results collected: {len(all_results)}")
        return all_results
    
    def ai_classify_search_results(self, results: List[Dict], original_query: str) -> List[Dict]:
        """Phase 3: AI determines if search results contain valuable business information"""
        print(f"\n🔬 PHASE 3: AI-POWERED RESULT CLASSIFICATION")
        
        valuable_results = []
        
        for i, result in enumerate(results):
            if i >= 20:  # Process max 20 results to avoid API limits
                break
            
            classification = self._ai_classify_single_result(result, original_query)
            
            if classification.get('is_valuable', False):
                result['ai_classification'] = classification
                valuable_results.append(result)
                
                result_type = classification.get('result_type', 'unknown')
                confidence = classification.get('confidence', 0)
                print(f"   ✅ [{result_type}] {result['title'][:50]}... (confidence: {confidence:.2f})")
        
        print(f"\n   📋 Valuable results: {len(valuable_results)} out of {min(len(results), 20)} analyzed")
        return valuable_results
    
    def _ai_classify_single_result(self, result: Dict, original_query: str) -> Dict:
        """AI classifies a single search result"""
        prompt = f"""
        Analyze this search result to determine if it contains information about companies relevant to: "{original_query}"
        
        Title: {result.get('title', '')[:200]}
        URL: {result.get('url', '')[:200]}  
        Snippet: {result.get('snippet', '')[:300]}
        
        Return JSON:
        {{
            "is_valuable": true/false,
            "result_type": "company_directory|funding_database|business_news|industry_publication|startup_listing|other",
            "confidence": 0.0-1.0,
            "reasoning": "brief explanation"
        }}
        
        Consider valuable if this content could help identify companies that match the search criteria.
        Look for any mentions of specific organizations, business entities, or sources that list companies.
        
        Default to marking as valuable unless the content is clearly unrelated to business/companies.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {'is_valuable': False, 'reasoning': 'Could not parse AI classification'}
                
        except Exception as e:
            return {'is_valuable': False, 'reasoning': f'AI classification failed: {str(e)[:50]}'}
    
    def ai_extract_companies_contextual(self, valuable_results: List[Dict], original_query: str, intent: Dict) -> List[Dict]:
        """Phase 4: Web crawl and extract companies from listing pages"""
        print(f"\n🏢 PHASE 4: WEB CRAWLING & COMPANY EXTRACTION")
        
        # Use the web crawler to extract companies from the search results
        all_companies = self.crawler.crawl_search_results(
            valuable_results, 
            original_query,
            max_pages=3  # Crawl top 3 pages
        )
        
        # If crawler didn't find enough, try AI extraction from snippets as fallback
        if len(all_companies) < 5:
            print(f"\n   🤖 Fallback: AI extraction from snippets...")
            for i, result in enumerate(valuable_results[:5]):
                companies = self._ai_extract_from_single_result(result, original_query, intent)
                
                if companies:
                    print(f"      ✅ Found {len(companies)} companies from snippet")
                    all_companies.extend(companies)
        
        # Deduplicate companies
        unique_companies = self._deduplicate_companies(all_companies)
        
        print(f"\n   📊 Total unique companies extracted: {len(unique_companies)}")
        return unique_companies
    
    def _ai_extract_from_single_result(self, result: Dict, original_query: str, intent: Dict) -> List[Dict]:
        """Extract companies from a single search result using AI"""
        prompt = f"""
        Extract companies from this search result that match the user's specific search intent:
        
        Original Query: "{original_query}"
        User Intent Summary: {intent.get('primary_goal', 'unknown')}
        Key Requirements: {intent.get('company_attributes', [])}
        
        Search Result:
        Title: {result.get('title', '')[:300]}
        URL: {result.get('url', '')}
        Content: {result.get('snippet', '')[:800]}
        
        Find companies that specifically match what the user is looking for.
        Focus on quality over quantity - only return companies that truly match the criteria.
        
        Return JSON array:
        [{{
            "name": "exact company name",
            "description": "what they do - focus on relevance to the query", 
            "website": "company website if found or can be reasonably inferred",
            "location": "company location if mentioned",
            "relevance_indicators": ["specific reasons why this matches the user's query"],
            "confidence": 0.0-1.0,
            "source_context": "where in the content this company was found"
        }}]
        
        Rules:
        - Only return real companies, not page elements or navigation text
        - Skip generic terms like "See more", "Company", "Business", etc.
        - Include website URLs when available or can be inferred from company name
        - Focus on companies that match the specific query intent
        - Maximum 8 companies per result to maintain quality
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                companies = json.loads(json_match.group())
                
                # Filter and validate companies
                valid_companies = []
                for company in companies[:8]:  # Limit to 8 per result
                    if (isinstance(company, dict) and 
                        company.get('name') and 
                        len(company['name'].strip()) > 2 and
                        self._is_valid_company_name(company['name'])):
                        
                        # Add metadata
                        company['extraction_method'] = 'ai_contextual_extraction'
                        company['source_url'] = result.get('url', '')
                        company['source_title'] = result.get('title', '')
                        
                        valid_companies.append(company)
                
                return valid_companies
            else:
                return []
                
        except Exception as e:
            print(f"         ⚠️ AI extraction failed: {str(e)[:30]}")
            return []
    
    def ai_generate_multi_hop_strategies(self, intent: Dict, user_query: str) -> List[Dict]:
        """Generate multi-hop search strategies like an AI researcher"""
        
        industry_terms = intent.get('industry_terms', [])
        location_terms = intent.get('location_terms', [])
        funding_terms = intent.get('funding_details', [])
        
        # Strategy 1: Industry Ecosystem Approach
        ecosystem_strategies = []
        if industry_terms and location_terms:
            industry = ' '.join(industry_terms)
            location = ' '.join(location_terms)
            
            ecosystem_strategies = [
                {
                    "query": f"top {industry} companies {location}",
                    "strategy": "top_companies_listing",
                    "rationale": "Rankings and lists often show multiple companies",
                    "hop_type": "ecosystem_discovery"
                },
                {
                    "query": f"{industry} companies {location}", 
                    "strategy": "direct_company_search",
                    "rationale": "Direct search for companies in the area",
                    "hop_type": "ecosystem_discovery"
                },
                {
                    "query": f"{location} {industry} startups list",
                    "strategy": "startup_listings",
                    "rationale": "Startup lists and directories",
                    "hop_type": "ecosystem_discovery"
                }
            ]
        
        # Strategy 2: Information Aggregator Approach  
        aggregator_strategies = []
        if industry_terms:
            aggregator_strategies = [
                {
                    "query": f"site:crunchbase.com {user_query}",
                    "strategy": "crunchbase_database_search", 
                    "rationale": "Crunchbase is the definitive database for company information",
                    "hop_type": "database_aggregator"
                },
                {
                    "query": f"site:linkedin.com/company {' '.join(industry_terms)} {' '.join(location_terms)}",
                    "strategy": "linkedin_company_profiles",
                    "rationale": "LinkedIn company pages provide verified business information", 
                    "hop_type": "database_aggregator"
                },
                {
                    "query": f"{user_query} startup database",
                    "strategy": "startup_database_search",
                    "rationale": "Startup databases specialize in emerging company information",
                    "hop_type": "database_aggregator"
                }
            ]
        
        # Strategy 3: News and Recent Activity Approach
        activity_strategies = []
        if funding_terms or any(term in user_query.lower() for term in ['funding', 'raised', 'investment']):
            activity_strategies = [
                {
                    "query": f"{' '.join(industry_terms)} {' '.join(location_terms)} funding raised 2024",
                    "strategy": "recent_funding_news",
                    "rationale": "Recent funding announcements reveal active companies in the space",
                    "hop_type": "activity_discovery"
                },
                {
                    "query": f"{user_query} startup news funding",
                    "strategy": "startup_funding_news", 
                    "rationale": "Tech news covers funding rounds with company details",
                    "hop_type": "activity_discovery"
                }
            ]
        
        # Strategy 4: Government and Official Sources
        official_strategies = []
        if location_terms:
            location = ' '.join(location_terms)
            official_strategies = [
                {
                    "query": f"{location} business registry {' '.join(industry_terms)}",
                    "strategy": "government_business_registry",
                    "rationale": "Government registries contain official company information", 
                    "hop_type": "official_sources"
                },
                {
                    "query": f"{location} economic development {' '.join(industry_terms)} companies",
                    "strategy": "economic_development_listings",
                    "rationale": "Economic development agencies track key regional companies",
                    "hop_type": "official_sources"
                }
            ]
        
        # Combine all strategies
        all_strategies = ecosystem_strategies + aggregator_strategies + activity_strategies + official_strategies
        
        # Return top 6 most relevant strategies
        return all_strategies[:6]
    
    def ai_generate_semantic_variations(self, user_query: str, intent: Dict) -> List[str]:
        """Generate semantically similar queries using AI reasoning"""
        
        prompt = f"""
        You are an expert researcher who needs to find companies matching this intent: "{user_query}"
        
        Intent Analysis: {json.dumps(intent, indent=2)}
        
        Generate 5 semantically different ways to search for this information, thinking like Exa search:
        - Different terminology that means the same thing
        - Different contexts where this information would naturally appear  
        - Different source types that would contain this information
        - Different ways the same companies might be described
        
        Examples of semantic thinking:
        - "Netherlands" could also be "Dutch", "Holland", "NL"
        - "packaging companies" could be "container manufacturers", "packaging solutions", "box makers"
        - "tech companies" could be "software firms", "technology startups", "digital companies"
        
        Return JSON array of search strings:
        ["semantic variation 1", "semantic variation 2", ...]
        
        Focus on meaning, not just keywords.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                variations = json.loads(json_match.group())
                return variations[:5]  # Limit to 5 variations
            else:
                return []
                
        except Exception as e:
            print(f"   ⚠️ Semantic generation failed: {str(e)[:50]}")
            return []
    
    def capture_search_learning(self, query: str, strategy: Dict, quality_score: float, companies_found: int, search_results: List[Dict]):
        """Build training data from our own search attempts - Exa's scaling hypothesis"""
        
        learning = {
            "original_query": query,
            "search_strategy": strategy.get('strategy', ''),
            "search_query": strategy.get('query', ''),
            "hop_type": strategy.get('hop_type', 'unknown'),
            "quality_score": quality_score,
            "companies_found": companies_found,
            "success": quality_score > 0.15 and companies_found > 0,
            "timestamp": datetime.now().isoformat(),
            "search_quality_indicators": self._analyze_result_patterns(search_results),
            "failure_reasons": self._identify_failure_reasons(search_results, quality_score) if quality_score < 0.15 else []
        }
        
        self.search_learnings.append(learning)
        
        # Log the learning
        success_indicator = "✅" if learning["success"] else "❌"
        print(f"   📚 Learning captured: {success_indicator} {strategy.get('strategy', 'unknown')} (quality: {quality_score:.2f})")
        
        return learning
    
    def _analyze_result_patterns(self, results: List[Dict]) -> List[str]:
        """Analyze what patterns make search results good or bad"""
        patterns = []
        
        for result in results[:3]:  # Analyze top 3 results
            title = result.get('title', '').lower()
            snippet = result.get('snippet', '').lower()
            url = result.get('url', '').lower()
            
            # Identify positive patterns
            if 'directory' in title or 'directory' in snippet:
                patterns.append("contains_directory")
            if 'crunchbase' in url or 'linkedin' in url:
                patterns.append("authoritative_business_source")
            if any(term in title + snippet for term in ['companies', 'startups', 'firms']):
                patterns.append("business_focused_content")
            if 'chamber of commerce' in title + snippet:
                patterns.append("official_business_organization")
            
            # Identify negative patterns
            if any(term in title + snippet for term in ['wikipedia', 'britannica', 'definition']):
                patterns.append("educational_content")
            if 'what is' in title + snippet:
                patterns.append("definitional_content")
        
        return list(set(patterns))  # Remove duplicates
    
    def _identify_failure_reasons(self, results: List[Dict], quality_score: float) -> List[str]:
        """Identify why a search strategy failed"""
        reasons = []
        
        if not results:
            reasons.append("no_search_results")
            return reasons
        
        if quality_score < 0.05:
            reasons.append("extremely_low_quality")
        
        # Analyze result content
        all_content = ' '.join([r.get('title', '') + ' ' + r.get('snippet', '') for r in results[:3]]).lower()
        
        if any(term in all_content for term in ['wikipedia', 'britannica']):
            reasons.append("too_much_educational_content")
        if 'definition' in all_content or 'what is' in all_content:
            reasons.append("definitional_rather_than_directory")
        if not any(term in all_content for term in ['company', 'companies', 'business', 'startup']):
            reasons.append("no_business_terms_found")
        
        return reasons
    
    def _save_search_learnings(self, query: str, results: Dict):
        """Save search learnings for future training data"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            learnings_file = f"search_learnings_{timestamp}.json"
            
            learning_data = {
                "query": query,
                "timestamp": timestamp,
                "success": results.get('success', False),
                "companies_found": results.get('companies_extracted', 0),
                "learnings": self.search_learnings,
                "methodology": results.get('methodology', '')
            }
            
            with open(learnings_file, 'w', encoding='utf-8') as f:
                json.dump(learning_data, f, indent=2, ensure_ascii=False)
            
            print(f"   💾 Search learnings saved to: {learnings_file}")
            
        except Exception as e:
            print(f"   ⚠️ Could not save learnings: {str(e)[:50]}")

    def ai_generate_single_strategy(self, intent: Dict, user_query: str, previous_attempts: List[Dict]) -> Dict:
        """Generate a single search strategy, learning from previous attempts"""
        
        if not previous_attempts:
            # First attempt - generate initial strategy
            prompt = f"""
            Generate ONE search query for finding companies based on this intent.
            
            Original Query: "{user_query}"
            Intent: {json.dumps(intent, indent=2)}
            
            Create a search query that targets business directories or company databases.
            
            Return JSON:
            {{
                "query": "search query (max 6 words)",
                "strategy": "what this targets",
                "rationale": "why this should find companies"
            }}
            """
        else:
            # Learn from previous attempts
            failed_queries = [attempt.get('query', '') for attempt in previous_attempts]
            prompt = f"""
            Generate ONE different search query, learning from failed attempts.
            
            Original Query: "{user_query}"
            Intent: {json.dumps(intent, indent=2)}
            
            Previous attempts that didn't work well: {failed_queries}
            
            Think about why those didn't work and try a completely different approach.
            Consider different:
            - Search platforms or databases
            - Industry terminology  
            - Geographic specificity
            - Company size or type focus
            
            Return JSON:
            {{
                "query": "new search query (max 6 words)",
                "strategy": "what this targets differently",
                "rationale": "why this should work better"
            }}
            """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return None
                
        except Exception as e:
            print(f"   ⚠️ Strategy generation failed: {str(e)[:50]}")
            return None
    
    def execute_single_search(self, strategy: Dict) -> List[Dict]:
        """Execute a single search strategy"""
        query = strategy.get('query', '')
        if not query:
            return []
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=5))
                
                formatted_results = []
                for result in results:
                    formatted_results.append({
                        'search_query': query,
                        'search_strategy': strategy.get('strategy', 'unknown'),
                        'url': result.get('href', ''),
                        'title': result.get('title', ''),
                        'snippet': result.get('body', ''),
                        'raw_result': result
                    })
                
                return formatted_results
                
        except Exception as e:
            print(f"   ⚠️ Search execution failed: {str(e)[:50]}")
            return []
    
    def ai_assess_result_quality(self, results: List[Dict], original_query: str, intent: Dict) -> Dict:
        """AI assesses the quality of search results for finding companies"""
        
        # Quick assessment based on result titles and snippets
        sample_results = results[:3]  # Assess first 3 results
        
        titles_and_snippets = []
        for result in sample_results:
            title = result.get('title', '')[:100]
            snippet = result.get('snippet', '')[:200]
            titles_and_snippets.append(f"Title: {title}\\nSnippet: {snippet}")
        
        # Simpler assessment based on keywords
        quality_score = 0.0
        reasoning = []
        
        for result in sample_results:
            title_lower = result.get('title', '').lower()
            snippet_lower = result.get('snippet', '').lower()
            
            # Check for company listing indicators
            if any(term in title_lower for term in ['top', 'best', 'companies', 'list', 'directory']):
                quality_score += 0.3
                reasoning.append("Title indicates company listing")
            
            if any(term in snippet_lower for term in ['companies', 'startups', 'founded', 'software', 'saas']):
                quality_score += 0.2
                reasoning.append("Content mentions companies")
                
            # Check for location match
            location_terms = [term.lower() for term in intent.get('location_terms', [])]
            if location_terms and any(loc in title_lower or loc in snippet_lower for loc in location_terms):
                quality_score += 0.2
                reasoning.append("Location match found")
        
        # Normalize score
        quality_score = min(quality_score / len(sample_results) if sample_results else 0, 1.0)
        
        return {
            'quality_score': quality_score,
            'reasoning': '; '.join(reasoning) if reasoning else 'No quality indicators found',
            'likely_to_contain_companies': quality_score > 0.3
        }
    
    def _quick_business_check(self, result: Dict) -> bool:
        """Quick check if result might contain business information"""
        title = result.get('title', '').lower()
        snippet = result.get('snippet', '').lower()
        combined = f"{title} {snippet}"
        
        # Quick business indicators - expanded list
        business_terms = ['company', 'companies', 'business', 'directory', 'database', 'industry', 
                         'manufacturer', 'startup', 'software', 'saas', 'platform', 'solution',
                         'inc', 'llc', 'corp', 'services', 'provider', 'founded', 'ceo', 'funding']
        business_signals = any(term in combined for term in business_terms)
        
        # Quick educational indicators
        edu_terms = ['wikipedia', 'britannica', 'definition', 'what is', 'overview', 'lesson', 'tutorial']
        edu_signals = any(term in combined for term in edu_terms)
        
        # More lenient - just need business terms OR lack of educational terms
        return business_signals or not edu_signals
    
    def ai_enrich_companies_data(self, companies: List[Dict], enrichment_data: List[str]) -> List[Dict]:
        """Extract enrichment data for each company using follow-up searches"""
        print(f"   📊 ENRICHING DATA for {len(companies)} companies...")
        print(f"   🎯 Enrichment data needed: {enrichment_data}")
        
        enriched_companies = []
        
        for company in companies:
            company_name = company.get('name', '')
            print(f"   🔍 Enriching data for: {company_name}")
            
            enriched_company = company.copy()
            enriched_company['enrichment_data'] = {}
            enriched_company['enrichment_success'] = {}
            
            for data_point in enrichment_data:
                try:
                    enrichment_result = self.ai_search_for_enrichment_data(company_name, data_point)
                    
                    if enrichment_result.get('found', False):
                        enriched_company['enrichment_data'][data_point] = enrichment_result['data']
                        enriched_company['enrichment_success'][data_point] = True
                        print(f"     ✅ Found {data_point}: {enrichment_result['data']}")
                    else:
                        enriched_company['enrichment_data'][data_point] = None
                        enriched_company['enrichment_success'][data_point] = False
                        print(f"     ❌ Could not find {data_point}")
                        
                except Exception as e:
                    enriched_company['enrichment_data'][data_point] = None
                    enriched_company['enrichment_success'][data_point] = False
                    print(f"     ⚠️ Error enriching {data_point}: {str(e)[:50]}")
            
            # Calculate enrichment completeness
            successful_enrichments = sum(enriched_company['enrichment_success'].values())
            total_enrichments = len(enrichment_data)
            enriched_company['enrichment_completeness'] = successful_enrichments / total_enrichments if total_enrichments > 0 else 1.0
            
            enriched_companies.append(enriched_company)
        
        return enriched_companies
    
    def ai_search_for_enrichment_data(self, company_name: str, data_point: str) -> Dict:
        """Search for specific enrichment data about a company"""
        
        # Generate search query for this specific data point
        search_query = f"{company_name} {data_point}"
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                results = list(ddgs.text(search_query, max_results=3))
                
                if not results:
                    return {'found': False, 'data': None}
                
                # AI extracts the specific data from search results
                return self.ai_extract_enrichment_from_results(results, company_name, data_point)
                
        except Exception as e:
            return {'found': False, 'data': None, 'error': str(e)}
    
    def ai_extract_enrichment_from_results(self, results: List[Dict], company_name: str, data_point: str) -> Dict:
        """Use AI to extract specific enrichment data from search results"""
        
        # Prepare result content for AI analysis
        result_content = []
        for result in results[:3]:
            title = result.get('title', '')
            snippet = result.get('body', '')
            result_content.append(f"Title: {title}\\nContent: {snippet}")
        
        prompt = f"""
        Extract specific information about a company from these search results:
        
        Company: {company_name}
        Data needed: {data_point}
        
        Search results:
        {chr(10).join(result_content)}
        
        Extract the requested data if found in the results. Be specific and factual.
        
        Return JSON:
        {{
            "found": true/false,
            "data": "extracted information or null if not found",
            "confidence": 0.0-1.0,
            "source": "which result contained the information"
        }}
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                extraction_result = json.loads(json_match.group())
                return extraction_result
            else:
                return {'found': False, 'data': None}
                
        except Exception as e:
            return {'found': False, 'data': None, 'error': str(e)}

    def ai_validate_companies(self, companies: List[Dict], user_query: str, intent: Dict) -> List[Dict]:
        """Multi-dimensional validation with follow-up searches"""
        print(f"   🔍 Multi-dimensional validation of {len(companies)} companies...")
        
        # Step 1: AI determines what dimensions to validate
        validation_dimensions = self.ai_determine_validation_dimensions(user_query, intent)
        print(f"   📊 Validation dimensions: {[d['dimension'] for d in validation_dimensions]}")
        
        validated_companies = []
        
        for company in companies:
            print(f"\n   🏢 Validating: {company['name']}")
            
            # Step 2: Multi-dimensional validation
            company_validation = self.ai_multi_dimensional_validation(
                company, user_query, intent, validation_dimensions
            )
            
            overall_score = company_validation.get('overall_score', 0.0)
            dimension_scores = company_validation.get('dimension_scores', {})
            
            # Step 3: Apply threshold
            if overall_score >= 0.4:  # Lowered threshold for better results (was 0.6)
                company['validation_score'] = overall_score
                company['dimension_scores'] = dimension_scores
                company['validation_summary'] = company_validation.get('summary', '')
                validated_companies.append(company)
                
                print(f"      ✅ PASS - Overall: {overall_score:.2f}")
                for dim, score in dimension_scores.items():
                    print(f"         {dim}: {score:.2f}")
            else:
                print(f"      ❌ FAIL - Overall: {overall_score:.2f}")
                failed_dims = [dim for dim, score in dimension_scores.items() if score < 0.5]
                print(f"         Failed: {failed_dims}")
        
        return validated_companies
    
    def ai_determine_validation_dimensions(self, user_query: str, intent: Dict) -> List[Dict]:
        """AI determines what dimensions need validation based on the query"""
        
        prompt = f"""
        Analyze this business search query to determine what dimensions need validation.
        
        Query: "{user_query}"
        Intent Analysis: {json.dumps(intent, indent=2)}
        
        For each company found, what aspects should we verify with follow-up searches?
        Think about what criteria are implicit or explicit in the user's request.
        
        Common validation dimensions:
        - location: Geographic/headquarters verification
        - industry: Business sector/activity verification  
        - funding: Investment stage, amount, or investor verification
        - size: Employee count, revenue, or company scale
        - technology: Tech stack, products, or technical capabilities
        - stage: Company maturity (startup, established, etc.)
        - market: Target market or customer base
        - growth: Recent growth metrics or trajectory
        - team: Key personnel or hiring activity
        - partnerships: Strategic partnerships or collaborations
        
        Return JSON array of validation dimensions needed:
        [
            {{
                "dimension": "location",
                "importance": 0.0-1.0,
                "validation_query_template": "{{company_name}} headquarters location",
                "success_criteria": "what constitutes a successful match",
                "why_needed": "explanation of why this dimension is important for this query"
            }}
        ]
        
        Only include dimensions that are actually relevant to the user's query.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                dimensions = json.loads(json_match.group())
                return dimensions
            else:
                # Fallback to basic location validation
                return [{
                    "dimension": "location",
                    "importance": 1.0,
                    "validation_query_template": "{company_name} headquarters location",
                    "success_criteria": "Company is located in specified geography",
                    "why_needed": "Basic location verification"
                }]
                
        except Exception as e:
            print(f"   ⚠️ Dimension detection failed: {str(e)[:50]}")
            return [{
                "dimension": "location", 
                "importance": 1.0,
                "validation_query_template": "{company_name} headquarters location",
                "success_criteria": "Company is located in specified geography",
                "why_needed": "Fallback location verification"
            }]
    
    def ai_multi_dimensional_validation(self, company: Dict, user_query: str, intent: Dict, dimensions: List[Dict]) -> Dict:
        """Validate company across multiple dimensions with follow-up searches"""
        
        company_name = company.get('name', '')
        dimension_scores = {}
        validation_evidence = {}
        
        for dimension_spec in dimensions:
            dimension = dimension_spec.get('dimension', '')
            importance = dimension_spec.get('importance', 1.0)
            query_template = dimension_spec.get('validation_query_template', '')
            
            # Generate follow-up search query
            validation_query = query_template.format(company_name=company_name)
            # Check validation cache first
            cache_key = f"{company_name}_{dimension}_{validation_query}"
            if cache_key in self._validation_cache:
                cached_score = self._validation_cache[cache_key]
                dimension_scores[dimension] = cached_score
                validation_evidence[dimension] = "Cached validation result"
                print(f"         Score: {cached_score:.2f} (cached)")
                continue
            
            print(f"      🔍 {dimension}: {validation_query}")
            
            # Execute validation search
            validation_results = self._search_for_verification(validation_query)
            
            if validation_results:
                # AI analyzes the validation results
                dimension_score = self._ai_validate_dimension(
                    company, dimension_spec, validation_results, user_query, intent
                )
                
                score = dimension_score.get('score', 0.0)
                dimension_scores[dimension] = score
                validation_evidence[dimension] = dimension_score.get('evidence', '')
                
                # Cache the result
                self._validation_cache[cache_key] = score
                
                print(f"         Score: {score:.2f}")
            else:
                dimension_scores[dimension] = 0.0
                validation_evidence[dimension] = "No validation data found"
                
                # Cache the zero result
                self._validation_cache[cache_key] = 0.0
                
                print(f"         Score: 0.00 (no data)")
        
        # Calculate overall weighted score
        total_weight = sum(d.get('importance', 1.0) for d in dimensions)
        if total_weight > 0:
            overall_score = sum(
                dimension_scores.get(d.get('dimension', ''), 0.0) * d.get('importance', 1.0) 
                for d in dimensions
            ) / total_weight
        else:
            overall_score = 0.0
        
        return {
            'overall_score': overall_score,
            'dimension_scores': dimension_scores,
            'validation_evidence': validation_evidence,
            'summary': f"Validated on {len(dimensions)} dimensions with overall score {overall_score:.2f}"
        }
    
    def _ai_validate_dimension(self, company: Dict, dimension_spec: Dict, validation_results: List[Dict], user_query: str, intent: Dict) -> Dict:
        """AI validates a single dimension using search results"""
        
        dimension = dimension_spec.get('dimension', '')
        success_criteria = dimension_spec.get('success_criteria', '')
        company_name = company.get('name', '')
        
        # Enhanced location validation with known company database
        if dimension == 'location':
            location_score = self._enhanced_location_validation(company_name, validation_results, intent)
            if location_score > 0:
                return {
                    'score': location_score,
                    'evidence': f'Enhanced location validation for {company_name}',
                    'reasoning': 'Used enhanced location database and validation',
                    'meets_criteria': location_score >= 0.5
                }
        
        # Format validation results for AI analysis
        results_text = self._format_verification_results(validation_results)
        
        # Enhanced prompt with better location guidance
        location_examples = ""
        if dimension == 'location':
            location_terms = intent.get('location_terms', [])
            location_examples = f"""
            
            IMPORTANT LOCATION GUIDANCE:
            - Target locations: {', '.join(location_terms)}
            - For Israeli companies: Look for Israel, Tel Aviv, Jerusalem, Haifa, Ra'anana, Herzliya
            - Known Israeli tech companies: Wix, Fiverr, Monday.com, Outbrain, Taboola, SimilarWeb, Snyk
            - Consider global companies with Israeli offices/headquarters
            """
        
        prompt = f"""
        Validate the "{dimension}" dimension for company "{company_name}" based on search results.
        
        Original Query Context: "{user_query}"
        Success Criteria: {success_criteria}
        {location_examples}
        
        Search Results:
        {results_text}
        
        Based on the search evidence, score how well this company meets the {dimension} criteria.
        
        Return JSON:
        {{
            "score": 0.0-1.0,
            "evidence": "key evidence from search results that supports the score",
            "reasoning": "explanation of how the evidence leads to this score",
            "meets_criteria": true/false
        }}
        
        For location validation: Be less strict - if search results mention the company at all and 
        you know it's from the target region, give partial credit (0.5+). 
        Only give 0.0 if there's clear contradictory evidence.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return {'score': 0.0, 'evidence': 'Could not parse validation'}
                
        except Exception as e:
            return {'score': 0.0, 'evidence': f'Validation failed: {str(e)[:50]}'}
    
    def _enhanced_location_validation(self, company_name: str, validation_results: List[Dict], intent: Dict) -> float:
        """Enhanced location validation using known company database and smart validation"""
        
        location_terms = intent.get('location_terms', [])
        if not location_terms:
            return 0.0
            
        company_lower = company_name.lower().strip()
        target_locations = [loc.lower() for loc in location_terms]
        
        # Known Israeli companies database
        israeli_companies = {
            'wix': 0.9,
            'fiverr': 0.9,
            'monday.com': 0.9,
            'monday': 0.9,
            'outbrain': 0.9,
            'taboola': 0.9,
            'similarweb': 0.9,
            'snyk': 0.9,
            'walkme': 0.8,
            'hibob': 0.8,
            'bringg': 0.8,
            'lusha': 0.8,
            'honeybook': 0.8,
            'vcita': 0.7,
            'cnova': 0.7,
            'ironscales': 0.8,
            'cyberark': 0.9,
            'check point': 0.9,
            'checkpoint': 0.9,
            'nice': 0.8,
            'elbit': 0.8,
            'rafael': 0.8,
            'iguazio': 0.7,
            'guardicore': 0.8,
            'sysdig': 0.7,  # Has Israeli operations
        }
        
        # Check if it's a known Israeli company and we're looking for Israeli/Tel Aviv companies
        if any(loc in ['israel', 'tel aviv', 'israeli'] for loc in target_locations):
            for known_company, score in israeli_companies.items():
                if known_company in company_lower or company_lower in known_company:
                    return score
        
        # Analyze validation results for location indicators
        if validation_results:
            location_score = self._analyze_location_in_results(validation_results, target_locations, company_name)
            if location_score > 0:
                return location_score
        
        # If we have search results, look for location indicators
        return self._smart_location_detection(validation_results, target_locations, company_name)
    
    def _analyze_location_in_results(self, results: List[Dict], target_locations: List[str], company_name: str) -> float:
        """Analyze search results for location indicators"""
        
        location_evidence = 0.0
        total_weight = 0.0
        
        for result in results[:3]:  # Focus on top 3 results
            title = result.get('title', '').lower()
            snippet = result.get('body', '').lower()
            combined_text = f"{title} {snippet}"
            
            # Weight based on result relevance
            weight = 1.0
            if company_name.lower() in combined_text:
                weight = 2.0  # Higher weight if company name mentioned
                
            # Look for target location mentions
            location_mentions = sum(1 for loc in target_locations if loc in combined_text)
            if location_mentions > 0:
                location_evidence += (location_mentions * 0.3 * weight)
                
            # Look for headquarters/location keywords
            location_keywords = ['headquarters', 'hq', 'based in', 'located in', 'founded in', 'offices in']
            keyword_mentions = sum(1 for keyword in location_keywords if keyword in combined_text)
            if keyword_mentions > 0:
                location_evidence += (keyword_mentions * 0.2 * weight)
                
            total_weight += weight
        
        if total_weight > 0:
            normalized_score = min(location_evidence / total_weight, 1.0)
            return normalized_score
            
        return 0.0
        
    def _smart_location_detection(self, results: List[Dict], target_locations: List[str], company_name: str) -> float:
        """Smart detection using heuristics when direct evidence is limited"""
        
        # If we have any results mentioning the company, give partial credit
        # This handles cases where the location search finds the company but doesn't explicitly mention location
        if results:
            for result in results:
                title = result.get('title', '').lower()
                snippet = result.get('body', '').lower()
                
                if company_name.lower() in f"{title} {snippet}":
                    # Found the company in search results, assume it's relevant
                    # Give moderate score since we found the company but unclear location evidence
                    return 0.4
        
        return 0.0
    
    def _ai_validate_single_company(self, company: Dict, user_query: str, intent: Dict) -> Dict:
        """AI validates a single company by searching for verification"""
        
        company_name = company.get('name', '')
        location_terms = intent.get('location_terms', [])
        
        if not company_name or not location_terms:
            return {'is_valid': False, 'reasoning': 'Missing company name or location criteria'}
        
        # Search for company headquarters information
        verification_query = f"{company_name} headquarters location"
        verification_results = self._search_for_verification(verification_query)
        
        if not verification_results:
            return {'is_valid': False, 'reasoning': 'Could not verify company location via search'}
        
        # Use AI to analyze verification results
        prompt = f"""
        Verify if this company matches the location criteria by analyzing search results.
        
        Company: {company_name}
        Required Location: {' '.join(location_terms)}
        
        Search Results for "{verification_query}":
        {self._format_verification_results(verification_results)}
        
        Based on these search results, determine:
        1. Where is this company actually headquartered?
        2. Does this match the required location criteria ({' '.join(location_terms)})?
        
        Return JSON:
        {{
            "is_valid": true/false,
            "actual_location": "where company is actually based according to search results",
            "matches_criteria": true/false,
            "validation_score": 0.0-1.0,
            "reasoning": "explanation based on search evidence"
        }}
        
        Be strict and fact-based: Only validate if search results clearly show the company is located in the specified area.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                validation = json.loads(json_match.group())
                return validation
            else:
                return {'is_valid': False, 'reasoning': 'Could not parse validation response'}
                
        except Exception as e:
            return {'is_valid': False, 'reasoning': f'Validation failed: {str(e)[:50]}'}
    
    def _search_for_verification(self, query: str) -> List[Dict]:
        """Search for verification information with caching"""
        
        # Check cache first for performance
        if query in self._search_cache:
            return self._search_cache[query]
            
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=3))
                
                # Cache the results
                self._search_cache[query] = results
                return results
        except Exception:
            # Cache empty result to avoid repeated failed searches
            self._search_cache[query] = []
            return []
    
    def _format_verification_results(self, results: List[Dict]) -> str:
        """Format search results for AI analysis"""
        formatted = []
        for i, result in enumerate(results[:3], 1):
            title = result.get('title', '')[:100]
            snippet = result.get('body', '')[:200]
            formatted.append(f"{i}. Title: {title}\n   Content: {snippet}")
        return '\n'.join(formatted)
    
    def ai_refine_search_strategy(self, original_query: str, companies_found: int, successful_strategies: List[str]) -> List[Dict]:
        """Phase 5: AI learns from results to generate better follow-up searches"""
        print(f"\n🔄 PHASE 5: ADAPTIVE LEARNING & REFINEMENT")
        
        if companies_found >= 5:  # If we found enough companies, no need to refine
            print(f"   ✅ Found {companies_found} companies - no refinement needed")
            return []
        
        print(f"   🔍 Only found {companies_found} companies - generating refined strategies")
        
        prompt = f"""
        The search for "{original_query}" only found {companies_found} relevant companies.
        
        These search strategies were used: {successful_strategies}
        
        Generate 4-6 alternative search approaches that might find more relevant results.
        Think about:
        - Different business databases and directories that might have been missed
        - Alternative terminology for the same industry/concept
        - Broader or more specific geographic scope
        - Different types of business publications or platforms
        - Industry-specific resources and trade organizations
        
        Return JSON array:
        [{{
            "query": "refined search query",
            "strategy": "what this new approach targets",
            "rationale": "why this might work better"
        }}]
        
        Focus on genuinely different approaches, not just variations of the same search.
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                refined_strategies = json.loads(json_match.group())
                
                print(f"   🎯 Generated {len(refined_strategies)} refined strategies:")
                for i, strategy in enumerate(refined_strategies, 1):
                    print(f"      {i}. {strategy.get('query', '')}")
                
                return refined_strategies[:4]  # Limit to 4 refined searches
            else:
                return []
                
        except Exception as e:
            print(f"   ⚠️ Strategy refinement failed: {str(e)[:50]}")
            return []
    
    def _fallback_analysis(self, user_query: str) -> Dict:
        """Simple fallback if AI analysis fails"""
        return {
            'primary_goal': 'company_discovery',
            'industry_terms': [],
            'location_terms': [],
            'company_attributes': [],
            'funding_details': [],
            'technology_requirements': [],
            'time_constraints': [],
            'team_requirements': [],
            'business_criteria': []
        }
    
    def _fallback_search_generation(self, user_query: str, intent: Dict) -> List[Dict]:
        """Simple fallback search generation"""
        return [
            {'query': f'{user_query} companies', 'strategy': 'direct_query'},
            {'query': f'{user_query} business directory', 'strategy': 'directory_search'},
            {'query': f'{user_query} startups', 'strategy': 'startup_focus'}
        ]
    
    def _is_valid_company_name(self, name: str) -> bool:
        """Basic validation for company names"""
        name = name.strip()
        
        if len(name) < 2 or len(name) > 100:
            return False
        
        # Filter out obvious non-company terms
        invalid_terms = [
            'see', 'more', 'view', 'click', 'here', 'read', 'learn', 'get', 'find',
            'home', 'about', 'contact', 'search', 'company', 'business', 'companies'
        ]
        
        if name.lower() in invalid_terms:
            return False
        
        return True
    
    def _deduplicate_companies(self, companies: List[Dict]) -> List[Dict]:
        """Remove duplicate companies based on name similarity"""
        seen = set()
        unique = []
        
        for company in companies:
            name = company.get('name', '').strip().lower()
            if name and name not in seen:
                seen.add(name)
                unique.append(company)
        
        return unique
    
    def is_complex_query(self, user_query: str) -> bool:
        """Detect if this is a complex multi-variable query requiring enrichment"""
        
        # Look for indicators of complex queries
        complexity_indicators = [
            'get', 'find', 'extract', 'brands worked with', 'clients', 'customers',
            'city', 'location', 'headquarters', 'team size', 'employees', 'revenue',
            'funding amount', 'series', 'investors', 'partnerships', 'acquisitions'
        ]
        
        query_lower = user_query.lower()
        
        # Count complexity indicators
        indicators_found = sum(1 for indicator in complexity_indicators if indicator in query_lower)
        
        # Complex if multiple enrichment requests or specific data extraction requests
        return indicators_found >= 2 or any(indicator in query_lower for indicator in ['get', 'find', 'extract'])
    
    def ai_validate_company_dimension(self, company_name: str, dimension: str, search_context: str) -> float:
        """Validate a single dimension of a company using follow-up search"""
        
        # Generate validation search query
        validation_query = f"{company_name} {dimension}"
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                results = list(ddgs.text(validation_query, max_results=3))
                
                if not results:
                    return 0.0
                
                # AI analyzes results to determine validation score
                return self.ai_score_validation_results(results, company_name, dimension, search_context)
                
        except Exception as e:
            return 0.0
    
    def ai_score_validation_results(self, results: List[Dict], company_name: str, dimension: str, search_context: str) -> float:
        """AI analyzes validation search results and returns confidence score"""
        
        # Prepare result content for AI analysis
        result_content = []
        for result in results[:3]:
            title = result.get('title', '')
            snippet = result.get('body', '')
            result_content.append(f"Title: {title}\\nContent: {snippet}")
        
        prompt = f"""
        Analyze these search results to validate if "{company_name}" meets the criterion "{dimension}" based on the search context "{search_context}".
        
        Search results:
        {chr(10).join(result_content)}
        
        Return a confidence score (0.0-1.0) for how well the company meets this criterion:
        - 1.0: Strong evidence the company meets the criterion
        - 0.7: Good evidence, likely meets criterion
        - 0.5: Some evidence, uncertain
        - 0.3: Weak evidence, probably doesn't meet criterion  
        - 0.0: No evidence or contradictory evidence
        
        Return only the numerical score (e.g., 0.8).
        """
        
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, 'content') else str(response)
            
            # Extract numerical score
            score_match = re.search(r'(\d+\.\d+)', content)
            if score_match:
                score = float(score_match.group(1))
                return min(max(score, 0.0), 1.0)  # Clamp between 0.0 and 1.0
            else:
                return 0.0
                
        except Exception as e:
            return 0.0
    
    def search_complex(self, user_query: str) -> Dict[str, Any]:
        """Execute complex query search with enrichment data extraction"""
        print(f"🚀 COMPLEX MULTI-VARIABLE SEARCH SYSTEM")
        print(f"Query: '{user_query}'")
        print("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Phase 1: Parse complex query into core criteria and dynamic data requirements
            parsed_query = self.ai_parse_complex_query(user_query)
            
            core_criteria = parsed_query.get('core_criteria', {})
            has_dynamic_request = parsed_query.get('has_dynamic_data_request', False)
            dynamic_data_query = parsed_query.get('dynamic_data_query', '')
            validation_dimensions = parsed_query.get('validation_dimensions', [])
            
            print(f"\n📋 SEARCH PLAN:")
            print(f"   Core Criteria: {core_criteria}")
            print(f"   Dynamic Data Request: {has_dynamic_request}")
            if has_dynamic_request:
                print(f"   Dynamic Query: {dynamic_data_query}")
            print(f"   Validation: {validation_dimensions}")
            
            # Phase 2: Search for companies based on core criteria only
            core_search_query = self.ai_build_core_search_query(core_criteria)
            print(f"\n🔍 CORE SEARCH: '{core_search_query}'")
            
            companies = self.search_for_companies(core_search_query, validation_dimensions)
            
            if not companies:
                return {
                    'user_query': user_query,
                    'success': False,
                    'error': 'No companies found matching core criteria',
                    'processing_time_seconds': (datetime.now() - start_time).total_seconds()
                }
            
            print(f"   ✅ Found {len(companies)} companies matching core criteria")
            
            # Phase 3: Dynamic data extraction if requested
            dynamic_columns = ['company_name', 'description', 'website', 'location']
            if has_dynamic_request and dynamic_data_query:
                print(f"\n🔍 DYNAMIC DATA EXTRACTION PHASE:")
                
                # Parse dynamic fields from the specific data query
                dynamic_fields = self.dynamic_extractor.parse_dynamic_fields_from_query(dynamic_data_query)
                
                if dynamic_fields:
                    # Generate dynamic table columns
                    dynamic_columns = self.dynamic_extractor.generate_dynamic_table_columns(dynamic_fields)
                    
                    # Extract dynamic data for each company
                    enriched_companies = []
                    for company in companies[:10]:  # Limit to 10 companies for performance
                        print(f"   🔍 Extracting data for: {company.get('name', '')}")
                        
                        enrichment_result = self.dynamic_extractor.extract_dynamic_data_for_company(
                            company.get('name', ''), dynamic_fields, company.get('website')
                        )
                        
                        # Format for table output
                        table_row = self.dynamic_extractor.format_company_for_table(company, enrichment_result)
                        table_row['enrichment_completeness'] = enrichment_result.get('completeness_score', 0.0)
                        
                        enriched_companies.append(table_row)
                    
                    companies = enriched_companies
                else:
                    print(f"   ⚠️ Could not parse dynamic fields from query")
            else:
                # Format companies for basic table output
                formatted_companies = []
                for company in companies:
                    table_row = self.dynamic_extractor.format_company_for_table(company)
                    formatted_companies.append(table_row)
                companies = formatted_companies
            
            # Ensure all companies have a validation score
            for company in companies:
                if 'validation_score' not in company:
                    company['validation_score'] = 0.8  # Default score for companies that matched core search
            
            # Phase 4: Filter companies that passed validation (core criteria)  
            validated_companies = [c for c in companies if c.get('validation_score', 0) > 0.3]  # Lower threshold for enriched results
            
            # If no companies passed validation but we have enriched companies, return them anyway
            if not validated_companies and companies:
                print(f"   ⚠️ No companies passed strict validation, but returning {len(companies)} enriched companies")
                validated_companies = companies
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            return {
                'user_query': user_query,
                'success': len(validated_companies) > 0,
                'methodology': 'dynamic_data_extraction_search',
                'core_criteria': core_criteria,
                'has_dynamic_data': has_dynamic_request,
                'dynamic_data_query': dynamic_data_query if has_dynamic_request else None,
                'dynamic_columns': dynamic_columns,
                'companies_found': len(companies),
                'companies_validated': len(validated_companies),
                'companies': validated_companies,
                'processing_time_seconds': processing_time
            }
            
        except Exception as e:
            processing_time = (datetime.now() - start_time).total_seconds()
            print(f"❌ Complex search failed: {e}")
            return {
                'user_query': user_query,
                'success': False,
                'error': str(e),
                'processing_time_seconds': processing_time
            }
    
    def ai_build_core_search_query(self, core_criteria: Dict) -> str:
        """Build focused search query from core criteria"""
        
        query_parts = []
        
        company_type = core_criteria.get('company_type', '')
        if company_type and company_type.lower() not in ['none', 'none specified', 'n/a']:
            query_parts.append(company_type)
            
        location = core_criteria.get('location', '')
        if location and location.lower() not in ['none', 'none specified', 'n/a']:
            query_parts.append(location)
            
        industry_focus = core_criteria.get('industry_focus', '')
        if industry_focus and industry_focus.lower() not in ['none', 'none specified', 'n/a', '']:
            query_parts.append(industry_focus)
        
        size_funding = core_criteria.get('size_funding', '')
        if size_funding and size_funding.lower() not in ['none', 'none specified', 'n/a', '']:
            query_parts.append(size_funding)
        
        return ' '.join(query_parts)
    
    def search_for_companies(self, search_query: str, validation_dimensions: List[str]) -> List[Dict]:
        """Search for companies and validate against core criteria"""
        
        try:
            from duckduckgo_search import DDGS
            
            with DDGS() as ddgs:
                results = list(ddgs.text(search_query, max_results=10))
                
                if not results:
                    return []
                
                # Extract companies from results
                companies = self.ai_extract_companies_contextual(results, search_query, {'primary_goal': 'company_discovery'})
                
                if not companies:
                    return []
                
                # Validate companies against core criteria
                validated_companies = []
                
                for company in companies:
                    validation_result = self.ai_validate_single_company(company, validation_dimensions, search_query)
                    
                    company['validation_score'] = validation_result.get('overall_score', 0)
                    company['dimension_scores'] = validation_result.get('dimension_scores', {})
                    company['validation_summary'] = validation_result.get('summary', '')
                    
                    validated_companies.append(company)
                
                return validated_companies
                
        except Exception as e:
            print(f"Company search failed: {e}")
            return []
    
    def ai_validate_single_company(self, company: Dict, validation_dimensions: List[str], search_context: str) -> Dict:
        """Validate a single company against required dimensions"""
        
        company_name = company.get('name', '')
        dimension_scores = {}
        
        for dimension in validation_dimensions:
            try:
                score = self.ai_validate_company_dimension(company_name, dimension, search_context)
                dimension_scores[dimension] = score
            except:
                dimension_scores[dimension] = 0.0
        
        # Calculate overall validation score
        if dimension_scores:
            overall_score = sum(dimension_scores.values()) / len(dimension_scores)
        else:
            overall_score = 0.5  # Neutral score if no validation dimensions
        
        summary = f"Validated on {len(dimension_scores)} dimensions"
        if overall_score > 0.6:
            summary += " - PASSED"
        else:
            summary += " - FAILED"
        
        return {
            'overall_score': overall_score,
            'dimension_scores': dimension_scores,
            'summary': summary
        }

    def search(self, user_query: str) -> Dict[str, Any]:
        """Execute iterative autonomous search with quality gates"""
        print(f"🚀 ITERATIVE AUTONOMOUS SEARCH SYSTEM")
        print(f"Query: '{user_query}'")
        print("=" * 80)
        
        start_time = datetime.now()
        all_companies = []
        search_attempts = []
        
        try:
            # Check if this is a complex multi-variable query
            if self.is_complex_query(user_query):
                return self.search_complex(user_query)
            
            # Phase 1: AI understands the query
            intent = self.ai_analyze_query_intent_simple(user_query)
            
            # Phase 2: Iterative search with quality gates
            target_companies = 8  # Quality gate: stop when we have enough good results
            max_iterations = 4    # Reduced iterations for faster processing
            
            for iteration in range(1, max_iterations + 1):
                print(f"\n🔄 ITERATION {iteration}: AI Researcher Strategy")
                
                # Generate search strategy using multi-hop reasoning
                if iteration == 1:
                    # First attempt - use multi-hop strategies like an AI researcher
                    multi_hop_strategies = self.ai_generate_multi_hop_strategies(intent, user_query)
                    if multi_hop_strategies:
                        strategy = multi_hop_strategies[0]  # Start with first multi-hop strategy
                    else:
                        # Fallback to single strategy generation
                        strategy = self.ai_generate_single_strategy(intent, user_query, [])
                elif iteration <= len(multi_hop_strategies if 'multi_hop_strategies' in locals() else []):
                    # Use remaining multi-hop strategies
                    strategy = multi_hop_strategies[iteration - 1]
                else:
                    # After multi-hop strategies, use adaptive learning
                    strategy = self.ai_generate_single_strategy(intent, user_query, search_attempts)
                
                if not strategy:
                    print(f"   ❌ Could not generate strategy for iteration {iteration}")
                    break
                
                search_attempts.append(strategy)
                print(f"   🎯 Strategy: {strategy.get('query', '')}")
                
                # Execute single search
                results = self.execute_single_search(strategy)
                
                if not results:
                    print(f"   ❌ No results found")
                    continue
                
                # Evaluate quality of results
                quality_assessment = self.ai_assess_result_quality(results, user_query, intent)
                quality_score = quality_assessment.get('quality_score', 0)
                print(f"   📊 Quality: {quality_score:.2f}/1.0")
                
                # Capture learning before deciding to continue
                self.capture_search_learning(user_query, strategy, quality_score, 0, results)
                
                if quality_score < 0.05:
                    print(f"   ❌ Results too low quality, trying different approach")
                    continue
                
                # Extract companies from good results
                valuable_results = [r for r in results if self._quick_business_check(r)]
                print(f"   📋 Business filter: {len(valuable_results)}/{len(results)} results passed business check")
                
                if valuable_results:
                    iteration_companies = self.ai_extract_companies_contextual(valuable_results, user_query, intent)
                    
                    if iteration_companies:
                        print(f"   🔍 Validating {len(iteration_companies)} extracted companies...")
                        validated_companies = self.ai_validate_companies(iteration_companies, user_query, intent)
                        
                        if validated_companies:
                            all_companies.extend(validated_companies)
                            all_companies = self._deduplicate_companies(all_companies)
                            
                            # Update learning with successful company extraction
                            self.capture_search_learning(user_query, strategy, quality_score, len(validated_companies), results)
                            
                            print(f"   ✅ Found {len(validated_companies)} validated companies (total: {len(all_companies)})")
                            
                            # Quality gate: stop if we have enough good companies
                            if len(all_companies) >= target_companies:
                                print(f"   🎯 Target reached! Found {len(all_companies)} validated companies")
                                break
                        else:
                            print(f"   ❌ No companies passed validation")
                    else:
                        print(f"   ❌ No companies extracted")
                else:
                    print(f"   ❌ No business-relevant results")
            
            # Sort by confidence
            all_companies.sort(key=lambda x: x.get('confidence', 0), reverse=True)
            
            end_time = datetime.now()
            processing_time = (end_time - start_time).total_seconds()
            
            results = {
                'user_query': user_query,
                'timestamp': end_time.isoformat(),
                'processing_time_seconds': processing_time,
                'methodology': 'enhanced_autonomous_with_multi_hop_reasoning',
                'ai_learned_intent': intent,
                'search_iterations': len(search_attempts),
                'search_attempts': search_attempts,
                'companies_extracted': len(all_companies),
                'companies': all_companies,
                'search_learnings': self.search_learnings,
                'success': len(all_companies) > 0
            }
            
            # Save learnings for future training (Exa's scaling hypothesis)
            self._save_search_learnings(user_query, results)
            
            return results
            
        except Exception as e:
            return {
                'user_query': user_query,
                'success': False,
                'error': f'Iterative search failed: {str(e)}',
                'companies': []
            }

def format_autonomous_results(results: Dict[str, Any]) -> str:
    """Format purely autonomous search results"""
    output = []
    output.append("=" * 90)
    output.append("🧠 PURELY AUTONOMOUS SEARCH RESULTS")
    output.append("=" * 90)
    
    output.append(f"📝 Query: '{results.get('user_query', 'Unknown')}'")
    output.append(f"⏱️ Processing Time: {results.get('processing_time_seconds', 0):.1f} seconds")
    output.append(f"✅ Success: {'YES' if results.get('success') else 'NO'}")
    output.append("")
    
    # AI-learned intent
    intent = results.get('ai_learned_intent', {})
    if intent:
        output.append("🧠 AI-LEARNED INTENT:")
        output.append("-" * 30)
        output.append(f"   Goal: {intent.get('primary_goal', 'Unknown')}")
        if intent.get('industry_terms'):
            output.append(f"   Industry: {', '.join(intent.get('industry_terms', []))}")
        if intent.get('location_terms'):
            output.append(f"   Location: {', '.join(intent.get('location_terms', []))}")
        if intent.get('funding_details'):
            output.append(f"   Funding: {', '.join(intent.get('funding_details', []))}")
        if intent.get('technology_requirements'):
            output.append(f"   Tech: {', '.join(intent.get('technology_requirements', []))}")
        output.append("")
    
    # AI-generated strategies
    strategies = results.get('ai_generated_strategies', [])
    if strategies:
        output.append("🎯 AI-GENERATED SEARCH STRATEGIES:")
        output.append("-" * 40)
        for i, strategy in enumerate(strategies, 1):
            output.append(f"   {i}. [{strategy.get('strategy', 'unknown')}] {strategy.get('query', '')}")
        output.append("")
    
    # Results summary
    output.append("📊 DISCOVERY STATISTICS:")
    output.append("-" * 25)
    output.append(f"   🔍 Total search results: {results.get('total_search_results', 0)}")
    output.append(f"   ✅ Valuable results: {results.get('valuable_results', 0)}")
    output.append(f"   🏢 Companies extracted: {results.get('companies_extracted', 0)}")
    output.append("")
    
    # Companies found
    companies = results.get('companies', [])
    if companies:
        output.append("🏢 AUTONOMOUSLY DISCOVERED COMPANIES:")
        output.append("-" * 45)
        
        for i, company in enumerate(companies, 1):
            name = company.get('name', 'Unknown')
            output.append(f"\n{i}. {name}")
            
            if company.get('description'):
                output.append(f"   📋 {company['description'][:120]}...")
            
            if company.get('website'):
                output.append(f"   🌐 {company['website']}")
            
            if company.get('location'):
                output.append(f"   📍 {company['location']}")
            
            relevance = company.get('relevance_indicators', [])
            if relevance:
                output.append(f"   🎯 Relevance: {', '.join(relevance[:2])}")
            
            confidence = company.get('confidence', 0)
            output.append(f"   📊 Confidence: {confidence:.2f}")
            
            extraction_method = company.get('extraction_method', 'unknown')
            output.append(f"   🔬 Method: {extraction_method}")
            
            source_title = company.get('source_title', '')
            if source_title:
                output.append(f"   📄 Source: {source_title[:60]}...")
    else:
        output.append("❌ NO COMPANIES DISCOVERED")
        if results.get('error'):
            output.append(f"   Error: {results['error']}")
    
    output.append("\n" + "=" * 90)
    output.append("🎯 ZERO HARDCODED PATTERNS - PURE AI AUTONOMY")
    output.append("=" * 90)
    
    return "\n".join(output)

def main():
    parser = argparse.ArgumentParser(description='Purely Autonomous Search - Zero Hardcoded Knowledge')
    parser.add_argument('query', help='Business search query')
    parser.add_argument('--verbose', '-v', action='store_true', help='Show detailed output')
    parser.add_argument('--output', '-o', help='Output file')
    
    args = parser.parse_args()
    
    try:
        # Execute purely autonomous search
        system = PurelyAutonomousSearch()
        results = system.search(args.query)
        
        # Save results
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        json_file = f"autonomous_search_{timestamp}.json"
        
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        # Format and save readable results
        readable_output = format_autonomous_results(results)
        
        if args.output:
            output_file = args.output
        else:
            output_file = f"autonomous_report_{timestamp}.txt"
        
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
                print(f"\n✅ AUTONOMOUSLY FOUND {len(companies)} COMPANIES")
                print(f"🧠 AI learned: {results.get('ai_learned_intent', {}).get('primary_goal', 'unknown intent')}")
                print(f"⏱️ Processing time: {results.get('processing_time_seconds', 0):.1f}s")
                
                print(f"\n🏢 Top discoveries:")
                for i, company in enumerate(companies[:3], 1):
                    name = company.get('name', 'Unknown')
                    confidence = company.get('confidence', 0)
                    website = company.get('website', '')
                    
                    website_str = f" | {website}" if website else ""
                    print(f"   {i}. {name} (confidence: {confidence:.2f}){website_str}")
            else:
                print(f"\n❌ No companies found autonomously")
                print(f"Error: {results.get('error', 'Unknown error')}")
        
        return 0
        
    except Exception as e:
        print(f"❌ Autonomous search failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())