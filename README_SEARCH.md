# 🔍 Autonomous Search System - Quick Start Guide

## 🚀 One-Line Usage

```bash
# Basic search - auto-detects query type
python search.py "your search query here"

# Biotech funding search
python search.py "san diego biotech companies with funding" --type biotech

# Verbose output (shows full execution)
python search.py "sustainable packaging Netherlands" --verbose

# Custom output file
python search.py "defense tech startups California" --output my_results.txt
```

## 📁 Output Files Generated

Each search creates **2 files automatically**:

1. **📄 Readable Report** (`search_report_QUERY_TIMESTAMP.txt`)
   - Formatted, human-readable summary
   - Shows search strategies used, companies found, confidence scores
   - Perfect for quick review

2. **📋 Detailed JSON** (`search_results_QUERY_TIMESTAMP.json`)
   - Complete raw data with all metadata
   - Includes full search results, extraction methods, source URLs
   - For detailed analysis or API integration

## 🎯 Example Usage & Output

### Test Run:
```bash
python search.py "sustainable packaging companies Netherlands"
```

### Expected Console Output:
```
🚀 AUTONOMOUS SEARCH SYSTEM
Query: 'sustainable packaging companies Netherlands'
============================================================
🔍 Loading General Autonomous Search System
📋 STEP 1: GENERATING DIVERSE SEARCH STRATEGIES
Generated 4 search strategies:
   1. [direct_business] packaging netherlands business
   2. [supplier_search] packaging suppliers netherlands
   ...
✅ SUCCESS: Found 5 companies
📋 Top 3 discoveries:
   1. Holland Packaging (confidence: 1.00)
   2. JOOP VOET (confidence: 1.00)
   3. Berlin Packaging EMEA (confidence: 1.00)

📁 Detailed results saved: search_results_sustainable_packaging_20250826_134500.json
📄 Readable report saved: search_report_sustainable_packaging_20250826_134500.txt
🎯 Search completed successfully!
```

### Generated Report File Contents:
```
================================================================================
🎯 AUTONOMOUS SEARCH RESULTS
================================================================================
📝 Query: 'sustainable packaging companies Netherlands'
🕒 Timestamp: 2025-08-26T13:45:00.123456
🔬 Method: improved_autonomous_search
✅ Success: YES

📋 SEARCH STRATEGIES USED:
----------------------------------------
   1. [direct_business] packaging netherlands business
   2. [supplier_search] packaging suppliers netherlands
   3. [manufacturing_focus] netherlands packaging manufacturing
   4. [manufacturing_search] packaging manufacturing companies

📊 SEARCH STATISTICS:
----------------------------------------
   🔍 Total search results: 20
   🏢 Companies extracted: 5
   ✅ Final qualifying companies: 5

🏢 COMPANIES DISCOVERED:
----------------------------------------

1. Holland Packaging
   Confidence: 1.00
   Method: pattern_matching
   Website: https://hollandpackaging.nl/en/
   Source: Home - Holland Packaging...

2. JOOP VOET
   Confidence: 1.00
   Method: pattern_matching
   Source: Packaging Netherlands | B2B companies and suppliers...
   ...
```

## 🧬 Biotech Search Example

```bash
python search.py "san diego biotech companies with more than 30 million funding" --type biotech
```

This automatically uses the specialized biotech system and shows:
- Companies found with funding amounts
- Whether they meet the $30M threshold
- Sources from biotech directories

## ⚙️ Command Options

| Option | Description | Example |
|--------|-------------|---------|
| `--type biotech` | Force biotech search system | `python search.py "query" --type biotech` |
| `--verbose` | Show full execution logs | `python search.py "query" --verbose` |
| `--output FILE` | Custom readable output file | `python search.py "query" --output results.txt` |
| `--json-only` | Skip readable output, JSON only | `python search.py "query" --json-only` |

## 🎯 What You Get

✅ **Zero Setup** - Just run the command  
✅ **Auto-Detection** - Chooses best search strategy  
✅ **Complete Transparency** - See all search terms used  
✅ **Structured Data** - Both human and machine readable  
✅ **Source Attribution** - Know where each company was found  
✅ **Confidence Scoring** - Reliability indicator for each result  

## 📊 Perfect for Testing

This is ideal for testing the autonomous search system because:

1. **One Command** - No setup or configuration needed
2. **Complete Visibility** - See exactly what the system searched and found  
3. **Multiple Formats** - Get both readable reports and structured data
4. **Automatic File Naming** - Results are timestamped and organized
5. **Error Handling** - Clear error messages if something goes wrong

Try it with any business discovery query to see the autonomous search in action!