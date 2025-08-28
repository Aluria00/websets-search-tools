import re
import requests
from typing import Dict, List, Optional, Any
from bs4 import BeautifulSoup
import json
from urllib.parse import urlparse, urljoin
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnrichmentTools:
    @staticmethod
    def extract_emails(text: str) -> List[str]:
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        
        filtered_emails = []
        for email in emails:
            if not any(x in email.lower() for x in ['example.com', 'test.com', 'noreply', 'no-reply']):
                filtered_emails.append(email.lower())
        
        return list(set(filtered_emails))
    
    @staticmethod
    def extract_phone_numbers(text: str) -> List[str]:
        phone_patterns = [
            r'\+?1?\s*\(?[0-9]{3}\)?[\s.-]?[0-9]{3}[\s.-]?[0-9]{4}',
            r'\+[0-9]{1,3}\s?[0-9]{1,4}\s?[0-9]{1,4}\s?[0-9]{1,4}',
            r'\([0-9]{3}\)\s?[0-9]{3}-[0-9]{4}'
        ]
        
        phones = []
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            phones.extend(matches)
        
        cleaned_phones = []
        for phone in phones:
            cleaned = re.sub(r'[^\d+]', '', phone)
            if len(cleaned) >= 10:
                cleaned_phones.append(phone)
        
        return list(set(cleaned_phones))
    
    @staticmethod
    def extract_social_media(url: str, html: str = None) -> Dict[str, str]:
        social_links = {}
        patterns = {
            'twitter': r'(?:https?://)?(?:www\.)?twitter\.com/([A-Za-z0-9_]+)',
            'linkedin': r'(?:https?://)?(?:www\.)?linkedin\.com/(?:company|in)/([A-Za-z0-9-]+)',
            'facebook': r'(?:https?://)?(?:www\.)?facebook\.com/([A-Za-z0-9.]+)',
            'github': r'(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9-]+)',
            'instagram': r'(?:https?://)?(?:www\.)?instagram\.com/([A-Za-z0-9_.]+)'
        }
        
        text = html if html else ""
        
        for platform, pattern in patterns.items():
            matches = re.findall(pattern, text)
            if matches:
                social_links[platform] = matches[0]
        
        return social_links
    
    @staticmethod
    def detect_tech_stack(html: str) -> List[str]:
        tech_stack = []
        
        tech_patterns = {
            'React': [r'react', r'_react', r'React\.', r'jsx'],
            'Vue': [r'vue', r'Vue\.', r'v-if', r'v-for'],
            'Angular': [r'angular', r'ng-', r'Angular'],
            'jQuery': [r'jquery', r'jQuery', r'\$\('],
            'Bootstrap': [r'bootstrap', r'btn-primary', r'col-md-'],
            'Tailwind': [r'tailwind', r'tw-', r'flex items-center'],
            'Node.js': [r'node', r'express', r'npm'],
            'Django': [r'django', r'csrftoken'],
            'Rails': [r'rails', r'ruby', r'_rails'],
            'WordPress': [r'wp-content', r'wordpress'],
            'Shopify': [r'shopify', r'myshopify'],
            'AWS': [r'amazonaws', r'aws', r's3\.amazonaws'],
            'Google Cloud': [r'googleapis', r'gstatic', r'google-cloud'],
            'Cloudflare': [r'cloudflare', r'cf-ray'],
            'Next.js': [r'_next', r'nextjs', r'next\.js'],
            'Gatsby': [r'gatsby', r'___gatsby'],
            'GraphQL': [r'graphql', r'__typename'],
            'MongoDB': [r'mongodb', r'mongoose'],
            'PostgreSQL': [r'postgres', r'psql'],
            'MySQL': [r'mysql'],
            'Redis': [r'redis'],
            'Docker': [r'docker', r'container'],
            'Kubernetes': [r'kubernetes', r'k8s'],
        }
        
        html_lower = html.lower() if html else ""
        
        for tech, patterns in tech_patterns.items():
            for pattern in patterns:
                if re.search(pattern, html_lower):
                    tech_stack.append(tech)
                    break
        
        return list(set(tech_stack))
    
    @staticmethod
    def extract_company_info(text: str) -> Dict[str, Any]:
        info = {
            'company_size': None,
            'founded': None,
            'industry': None,
            'funding': None
        }
        
        size_patterns = [
            (r'(\d+)[+-]?\s*employees', 'employees'),
            (r'team of\s*(\d+)', 'employees'),
            (r'(\d+)\s*people', 'employees')
        ]
        
        for pattern, unit in size_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                info['company_size'] = f"{match.group(1)} {unit}"
                break
        
        year_pattern = r'(?:founded|established|started)\s*(?:in\s*)?(\d{4})'
        year_match = re.search(year_pattern, text, re.IGNORECASE)
        if year_match:
            info['founded'] = year_match.group(1)
        
        funding_patterns = [
            r'\$(\d+(?:\.\d+)?)\s*(M|million|B|billion)',
            r'raised\s*\$(\d+(?:\.\d+)?)\s*(M|million|B|billion)',
            r'funding.*?\$(\d+(?:\.\d+)?)\s*(M|million|B|billion)'
        ]
        
        for pattern in funding_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount = match.group(1)
                unit = match.group(2).upper()[0] if match.group(2) else ''
                info['funding'] = f"${amount}{unit}"
                break
        
        industries = [
            'Technology', 'Healthcare', 'Finance', 'E-commerce', 'Education',
            'SaaS', 'AI/ML', 'Biotech', 'Fintech', 'Marketing', 'Real Estate',
            'Transportation', 'Energy', 'Entertainment', 'Food & Beverage'
        ]
        
        text_lower = text.lower()
        for industry in industries:
            if industry.lower() in text_lower:
                info['industry'] = industry
                break
        
        return info
    
    @staticmethod
    def fetch_page_content(url: str, timeout: int = 10) -> Optional[str]:
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response.text
        except Exception as e:
            logger.error(f"Failed to fetch {url}: {e}")
            return None
    
    @staticmethod
    def extract_structured_data(html: str) -> Dict[str, Any]:
        soup = BeautifulSoup(html, 'lxml')
        structured_data = {}
        
        json_ld_scripts = soup.find_all('script', type='application/ld+json')
        for script in json_ld_scripts:
            try:
                data = json.loads(script.string)
                if isinstance(data, dict):
                    if '@type' in data:
                        structured_data[data['@type']] = data
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and '@type' in item:
                            structured_data[item['@type']] = item
            except json.JSONDecodeError:
                continue
        
        meta_tags = {}
        for tag in soup.find_all('meta'):
            if tag.get('property'):
                meta_tags[tag['property']] = tag.get('content', '')
            elif tag.get('name'):
                meta_tags[tag['name']] = tag.get('content', '')
        
        structured_data['meta'] = meta_tags
        
        return structured_data
    
    @staticmethod
    def extract_location(text: str) -> Optional[str]:
        location_patterns = [
            r'(?:located in|based in|headquarters in)\s+([A-Z][a-zA-Z\s,]+)',
            r'([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*),?\s*(?:CA|NY|TX|FL|WA|MA|IL|PA|OH|GA)',
            r'(?:San Francisco|New York|Los Angeles|Chicago|Boston|Seattle|Austin|Denver|Miami|Portland)'
        ]
        
        for pattern in location_patterns:
            match = re.search(pattern, text)
            if match:
                location = match.group(1) if match.groups() else match.group(0)
                return location.strip().rstrip(',')
        
        return None
    
    @staticmethod
    def validate_url(url: str) -> bool:
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False
    
    @staticmethod
    def clean_url(url: str, base_url: str = None) -> str:
        if not url:
            return ""
        
        url = url.strip()
        
        if url.startswith('//'):
            url = 'https:' + url
        elif not url.startswith(('http://', 'https://')):
            if base_url:
                url = urljoin(base_url, url)
            else:
                url = 'https://' + url
        
        parsed = urlparse(url)
        if parsed.fragment:
            url = url.split('#')[0]
        
        if url.endswith('/'):
            url = url[:-1]
        
        return url