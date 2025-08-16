"""
Enhanced Biomarker Service
Provides trend analysis, reference range checking, and AI insights
"""

import sqlite3
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import statistics

class BiomarkerService:
    def __init__(self, db_path: str = "data/health_advisor.db"):
        self.db_path = db_path
    
    def extract_biomarkers_from_text(self, text: str, report_date: str = None) -> List[Dict[str, Any]]:
        """Enhanced biomarker extraction with pattern matching"""
        if not report_date:
            report_date = datetime.now().strftime("%Y-%m-%d")
        
        biomarkers = []
        
        # Enhanced patterns for biomarker extraction
        patterns = [
            # Standard format: "Name: Value Unit" or "Name Value Unit"
            r'([A-Za-z][A-Za-z\s\(\)]+?)(?:[:=]\s*)?(\d+\.?\d*)\s*(mg/dL|mg/dl|mmol/L|g/dL|mIU/L|ng/mL|pg/mL|U/L|%|K/uL|mcg/dL|mL/min/1\.73m²)',
            # Format with range: "Name: Value (Normal: Low-High)"
            r'([A-Za-z][A-Za-z\s\(\)]+?)[:=]\s*(\d+\.?\d*)\s*(mg/dL|mg/dl|mmol/L|g/dL|mIU/L|ng/mL|pg/mL|U/L|%|K/uL|mcg/dL|mL/min/1\.73m²)\s*\(Normal[:\s]*(\d+\.?\d*)\s*[-–]\s*(\d+\.?\d*)\)',
            # Table format: rows with multiple values
            r'([A-Za-z][A-Za-z\s\(\)]+?)\s+(\d+\.?\d*)\s+(mg/dL|mg/dl|mmol/L|g/dL|mIU/L|ng/mL|pg/mL|U/L|%|K/uL|mcg/dL|mL/min/1\.73m²)',
        ]
        
        # Common biomarker name mappings
        name_mappings = {
            "total cholesterol": "Total Cholesterol",
            "cholesterol total": "Total Cholesterol",
            "ldl cholesterol": "LDL Cholesterol",
            "ldl": "LDL Cholesterol",
            "hdl cholesterol": "HDL Cholesterol", 
            "hdl": "HDL Cholesterol",
            "triglycerides": "Triglycerides",
            "glucose": "Glucose (Fasting)",
            "blood glucose": "Glucose (Fasting)",
            "fasting glucose": "Glucose (Fasting)",
            "hba1c": "HbA1c",
            "hemoglobin a1c": "HbA1c",
            "tsh": "TSH",
            "t3": "T3",
            "t4": "T4",
            "alt": "ALT",
            "ast": "AST",
            "creatinine": "Creatinine",
            "bun": "BUN",
            "hemoglobin": "Hemoglobin",
            "hematocrit": "Hematocrit",
            "wbc": "WBC",
            "white blood cells": "WBC",
            "platelets": "Platelets",
            "vitamin d": "Vitamin D",
            "vitamin b12": "Vitamin B12",
            "b12": "Vitamin B12",
            "iron": "Iron",
            "ferritin": "Ferritin"
        }
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                name = match.group(1).strip()
                value = float(match.group(2))
                unit = match.group(3)
                
                # Normalize biomarker name
                normalized_name = name_mappings.get(name.lower(), name.title())
                
                # Get reference ranges
                ref_ranges = self.get_reference_ranges(normalized_name, unit)
                
                biomarker = {
                    "name": normalized_name,
                    "value": value,
                    "unit": unit,
                    "date": report_date,
                    "normal_range_min": ref_ranges.get("normal_min"),
                    "normal_range_max": ref_ranges.get("normal_max"),
                    "category": ref_ranges.get("category", "general"),
                    "status": self.assess_biomarker_status(value, ref_ranges)
                }
                
                biomarkers.append(biomarker)
        
        return biomarkers
    
    def get_reference_ranges(self, biomarker_name: str, unit: str = None) -> Dict[str, Any]:
        """Get reference ranges for a biomarker"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.execute("""
                SELECT normal_min, normal_max, warning_high, critical_high, category
                FROM biomarker_references 
                WHERE biomarker_name = ? OR biomarker_name LIKE ?
            """, (biomarker_name, f"%{biomarker_name}%"))
            
            result = cursor.fetchone()
            conn.close()
            
            if result:
                return {
                    "normal_min": result[0],
                    "normal_max": result[1],
                    "warning_high": result[2],
                    "critical_high": result[3],
                    "category": result[4]
                }
        except:
            pass
        
        return {}
    
    def assess_biomarker_status(self, value: float, ref_ranges: Dict[str, Any]) -> str:
        """Assess if biomarker value is normal, high, or low"""
        if not ref_ranges:
            return "unknown"
        
        normal_min = ref_ranges.get("normal_min", 0)
        normal_max = ref_ranges.get("normal_max", float('inf'))
        warning_high = ref_ranges.get("warning_high", float('inf'))
        critical_high = ref_ranges.get("critical_high", float('inf'))
        
        if value < normal_min:
            return "low"
        elif value <= normal_max:
            return "normal"
        elif value <= warning_high:
            return "high"
        else:
            return "critical"
    
    def store_biomarkers(self, biomarkers: List[Dict[str, Any]], source: str = "pdf_upload") -> int:
        """Store biomarkers in enhanced database"""
        try:
            conn = sqlite3.connect(self.db_path)
            stored_count = 0
            
            for biomarker in biomarkers:
                biomarker_id = f"bio_{biomarker['name'].lower().replace(' ', '_')}_{biomarker['date']}_{hash(str(biomarker['value']))}"
                
                conn.execute("""
                    INSERT OR REPLACE INTO biomarkers_enhanced
                    (id, name, value, unit, date, source, normal_range_min, normal_range_max, category, raw_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    biomarker_id,
                    biomarker["name"],
                    biomarker["value"],
                    biomarker["unit"],
                    biomarker["date"],
                    source,
                    biomarker.get("normal_range_min"),
                    biomarker.get("normal_range_max"),
                    biomarker.get("category", "general"),
                    json.dumps(biomarker)
                ))
                stored_count += 1
            
            conn.commit()
            conn.close()
            return stored_count
            
        except Exception as e:
            print(f"Error storing biomarkers: {e}")
            return 0
    
    def get_biomarker_trends(self, biomarker_name: str = None, 
                           timeframe: str = "12_months",
                           start_date: str = None, 
                           end_date: str = None) -> Dict[str, Any]:
        """Get biomarker trends with analysis"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Calculate date range
            if timeframe and not (start_date and end_date):
                end_date = datetime.now().strftime("%Y-%m-%d")
                if timeframe == "3_months":
                    start_date = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
                elif timeframe == "6_months":
                    start_date = (datetime.now() - timedelta(days=180)).strftime("%Y-%m-%d")
                elif timeframe == "12_months":
                    start_date = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
            
            # Build query
            if biomarker_name:
                query = """
                    SELECT name, value, unit, date, normal_range_min, normal_range_max, category
                    FROM biomarkers_enhanced 
                    WHERE name = ? AND date BETWEEN ? AND ?
                    ORDER BY date ASC
                """
                params = (biomarker_name, start_date, end_date)
            else:
                query = """
                    SELECT name, value, unit, date, normal_range_min, normal_range_max, category
                    FROM biomarkers_enhanced 
                    WHERE date BETWEEN ? AND ?
                    ORDER BY name, date ASC
                """
                params = (start_date, end_date)
            
            cursor = conn.execute(query, params)
            results = cursor.fetchall()
            conn.close()
            
            # Group by biomarker name
            biomarker_data = {}
            for row in results:
                name, value, unit, date, norm_min, norm_max, category = row
                if name not in biomarker_data:
                    biomarker_data[name] = {
                        "name": name,
                        "unit": unit,
                        "category": category,
                        "normal_range": {"min": norm_min, "max": norm_max},
                        "values": [],
                        "dates": [],
                        "trend_analysis": {}
                    }
                
                biomarker_data[name]["values"].append(value)
                biomarker_data[name]["dates"].append(date)
            
            # Calculate trends for each biomarker
            for name, data in biomarker_data.items():
                data["trend_analysis"] = self.calculate_trend_analysis(data["values"], data["dates"])
            
            return {
                "timeframe": timeframe,
                "start_date": start_date,
                "end_date": end_date,
                "biomarkers": biomarker_data
            }
            
        except Exception as e:
            print(f"Error getting biomarker trends: {e}")
            return {}
    
    def calculate_trend_analysis(self, values: List[float], dates: List[str]) -> Dict[str, Any]:
        """Calculate comprehensive trend analysis"""
        if len(values) < 2:
            return {"trend": "insufficient_data"}
        
        # Basic statistics
        latest_value = values[-1]
        oldest_value = values[0]
        percent_change = ((latest_value - oldest_value) / oldest_value) * 100
        
        # Trend direction
        if abs(percent_change) < 5:
            trend_direction = "stable"
        elif percent_change > 0:
            trend_direction = "increasing"
        else:
            trend_direction = "decreasing"
        
        # Calculate moving average if enough data points
        moving_avg = None
        if len(values) >= 3:
            moving_avg = statistics.mean(values[-3:])
        
        # Volatility (standard deviation)
        volatility = statistics.stdev(values) if len(values) > 1 else 0
        
        return {
            "trend": trend_direction,
            "percent_change": round(percent_change, 1),
            "latest_value": latest_value,
            "oldest_value": oldest_value,
            "average_value": round(statistics.mean(values), 2),
            "min_value": min(values),
            "max_value": max(values),
            "volatility": round(volatility, 2),
            "moving_average": round(moving_avg, 2) if moving_avg else None,
            "data_points": len(values),
            "date_range": f"{dates[0]} to {dates[-1]}"
        }
    
    def get_biomarker_categories(self) -> List[Dict[str, Any]]:
        """Get all biomarker categories with counts"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.execute("""
                SELECT category, COUNT(*) as count, 
                       GROUP_CONCAT(DISTINCT name) as biomarkers
                FROM biomarkers_enhanced 
                GROUP BY category
                ORDER BY count DESC
            """)
            
            categories = []
            for row in cursor.fetchall():
                categories.append({
                    "category": row[0],
                    "count": row[1],
                    "biomarkers": row[2].split(",") if row[2] else []
                })
            
            conn.close()
            return categories
            
        except Exception as e:
            print(f"Error getting biomarker categories: {e}")
            return []
    
    def generate_biomarker_insights(self, biomarker_name: str = None, timeframe: str = "6_months") -> str:
        """Generate AI-powered insights for biomarker trends"""
        trends_data = self.get_biomarker_trends(biomarker_name, timeframe)
        
        if not trends_data.get("biomarkers"):
            return "No biomarker data available for analysis."
        
        insights = []
        
        for name, data in trends_data["biomarkers"].items():
            trend = data["trend_analysis"]
            normal_range = data["normal_range"]
            
            if trend.get("trend") == "insufficient_data":
                continue
            
            # Generate specific insights
            insight = f"**{name}**: "
            
            # Trend analysis
            if trend["trend"] == "increasing":
                insight += f"increased by {abs(trend['percent_change'])}% over {timeframe.replace('_', ' ')}"
            elif trend["trend"] == "decreasing":
                insight += f"decreased by {abs(trend['percent_change'])}% over {timeframe.replace('_', ' ')}"
            else:
                insight += f"remained stable over {timeframe.replace('_', ' ')}"
            
            # Reference range analysis
            latest = trend["latest_value"]
            if normal_range.get("min") and normal_range.get("max"):
                if latest < normal_range["min"]:
                    insight += f" (currently below normal range: {normal_range['min']}-{normal_range['max']} {data['unit']})"
                elif latest > normal_range["max"]:
                    insight += f" (currently above normal range: {normal_range['min']}-{normal_range['max']} {data['unit']})"
                else:
                    insight += f" (within normal range: {normal_range['min']}-{normal_range['max']} {data['unit']})"
            
            insights.append(insight)
        
        return "\n\n".join(insights) if insights else "No significant trends detected in the selected timeframe."

# Global instance
biomarker_service = BiomarkerService()