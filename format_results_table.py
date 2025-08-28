#!/usr/bin/env python3
"""
Format search results into a tabular JSON format similar to LinkedIn export
"""

import json
import sys
from datetime import datetime
from typing import Dict, List, Any

def format_to_table_json(results: Dict[str, Any]) -> Dict[str, Any]:
    """Convert search results to tabular JSON format with dynamic columns"""
    
    # Extract companies from results
    companies = results.get('companies', [])
    
    # Get dynamic columns if available
    dynamic_columns = results.get('dynamic_columns', ['company_name', 'description', 'website', 'location'])
    has_dynamic_data = results.get('has_dynamic_data', False)
    
    # Build table rows
    table_rows = []
    
    for idx, company in enumerate(companies, 1):
        # Start with basic row structure
        row = {"id": idx}
        
        # Handle companies that are already formatted for tables (from dynamic extraction)
        if 'company_name' in company and 'enrichment_completeness' in company:
            # This is a pre-formatted table row from dynamic extraction
            row.update(company)
            row["id"] = idx
            
            # Add status based on enrichment completeness
            completeness = company.get('enrichment_completeness', 0)
            if completeness >= 0.7:
                row["status"] = "High Completeness"
            elif completeness >= 0.4:
                row["status"] = "Partial Data"
            else:
                row["status"] = "Low Data"
        else:
            # This is a traditional company format - convert to table format
            name = company.get('name', '')
            description = company.get('description', '')
            website = company.get('website', '')
            location = company.get('location', '')
            
            # Extract validation scores
            validation_score = company.get('validation_score', 0)
            dimension_scores = company.get('dimension_scores', {})
            
            # Extract enrichment data if available
            enrichment_data = company.get('enrichment_data', {})
            
            # Build table row
            row.update({
                "company_name": name,
                "description": description[:100] + "..." if len(description) > 100 else description,
                "location": location,
                "website": website,
                "validation_score": round(validation_score, 2),
                "location_match": dimension_scores.get('location', 0) > 0.6,
                "industry_match": dimension_scores.get('industry', 0) > 0.6,
                "status": "Match" if validation_score > 0.6 else "No Match"
            })
            
            # Add enrichment data if available
            if enrichment_data:
                for key, value in enrichment_data.items():
                    # Clean field names for table columns
                    clean_key = key.lower().replace(' ', '_').replace('-', '_')
                    row[clean_key] = value if value is not None else "N/A"
        
        table_rows.append(row)
    
    # Generate dynamic columns based on actual data
    columns = [{"key": "id", "label": "#", "type": "number"}]
    
    # Get all unique keys from table rows to determine columns
    if table_rows:
        all_keys = set()
        for row in table_rows:
            all_keys.update(row.keys())
        all_keys.discard('id')  # Already added
        
        # Define column metadata
        column_metadata = {
            'company_name': {"label": "Company Name", "type": "text"},
            'description': {"label": "Description", "type": "text"},
            'location': {"label": "Location", "type": "text"},
            'website': {"label": "Website", "type": "url"},
            'validation_score': {"label": "Score", "type": "number"},
            'enrichment_completeness': {"label": "Data Completeness", "type": "number"},
            'location_match': {"label": "Location Match", "type": "boolean"},
            'industry_match': {"label": "Industry Match", "type": "boolean"},
            'status': {"label": "Status", "type": "status"},
            'ceo_name': {"label": "CEO Name", "type": "text"},
            'revenue': {"label": "Revenue", "type": "text"},
            'employee_count': {"label": "Employee Count", "type": "text"},
            'founded_year': {"label": "Founded Year", "type": "text"},
            'funding': {"label": "Funding", "type": "text"},
            'clients': {"label": "Key Clients", "type": "text"},
        }
        
        # Add columns in preferred order
        preferred_order = ['company_name', 'description', 'location', 'website']
        
        # Add core columns first
        for key in preferred_order:
            if key in all_keys:
                meta = column_metadata.get(key, {"label": key.replace('_', ' ').title(), "type": "text"})
                columns.append({"key": key, **meta})
                all_keys.remove(key)
        
        # Add dynamic data columns
        dynamic_keys = [k for k in all_keys if k not in ['validation_score', 'location_match', 'industry_match', 'status', 'enrichment_completeness']]
        for key in sorted(dynamic_keys):
            meta = column_metadata.get(key, {"label": key.replace('_', ' ').title(), "type": "text"})
            columns.append({"key": key, **meta})
        
        # Add status and score columns last
        for key in ['enrichment_completeness', 'validation_score', 'status']:
            if key in all_keys:
                meta = column_metadata.get(key, {"label": key.replace('_', ' ').title(), "type": "text"})
                columns.append({"key": key, **meta})
    
    # Build final table format
    table_format = {
        "query": results.get('user_query', ''),
        "timestamp": datetime.now().isoformat(),
        "total_results": len(table_rows),
        "processing_time": results.get('processing_time_seconds', 0),
        "has_dynamic_data": has_dynamic_data,
        "dynamic_data_query": results.get('dynamic_data_query'),
        "columns": columns,
        "rows": table_rows,
        "summary": {
            "total_companies": len(companies),
            "methodology": results.get('methodology', 'unknown'),
            "dynamic_extraction": has_dynamic_data
        }
    }
    
    return table_format

def save_table_json(results: Dict[str, Any], output_file: str = None):
    """Save results in table JSON format"""
    
    table_data = format_to_table_json(results)
    
    if output_file:
        filename = output_file
    else:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"table_results_{timestamp}.json"
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(table_data, f, indent=2, ensure_ascii=False)
    
    print(f"\n📊 TABLE FORMAT SAVED: {filename}")
    print(f"   Total Rows: {table_data['total_results']}")
    print(f"   Validated: {table_data['validated_results']}")
    
    return filename

def display_table_preview(table_data: Dict[str, Any], max_rows: int = 5):
    """Display a preview of the table data"""
    
    print("\n📋 TABLE PREVIEW:")
    print("=" * 80)
    
    # Print headers
    headers = ["#", "Company", "Location", "Score", "Status"]
    header_line = " | ".join(f"{h:15}" for h in headers)
    print(header_line)
    print("-" * 80)
    
    # Print rows
    for row in table_data['rows'][:max_rows]:
        row_line = f"{row['id']:3} | {row['company_name'][:30]:30} | {row['location'][:15]:15} | {row['validation_score']:5.2f} | {row['status']:10}"
        print(row_line)
    
    if len(table_data['rows']) > max_rows:
        print(f"... and {len(table_data['rows']) - max_rows} more rows")
    
    print("=" * 80)

if __name__ == "__main__":
    # Test with a sample results file
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
        
        try:
            with open(input_file, 'r') as f:
                results = json.load(f)
            
            table_data = format_to_table_json(results)
            display_table_preview(table_data)
            
            output_file = save_table_json(results)
            
            print(f"\n✅ Table format generated successfully!")
            print(f"   Input: {input_file}")
            print(f"   Output: {output_file}")
            
        except Exception as e:
            print(f"❌ Error processing file: {e}")
    else:
        print("Usage: python format_results_table.py <results.json>")
        print("\nThis will convert search results to a tabular JSON format")