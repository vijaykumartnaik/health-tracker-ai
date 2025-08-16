"""
LLM Service for Health Insights using Ollama
Provides comprehensive health analysis based on real user data
"""

import json
import sqlite3
import requests
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path

class HealthLLMService:
    def __init__(self, ollama_url: str = "http://localhost:11434", model: str = "llama3.2:3b-instruct-q4_K_M"):
        self.ollama_url = ollama_url
        self.model = model
        self.db_path = "data/health_advisor.db"
    
    async def get_comprehensive_health_data(self) -> Dict[str, Any]:
        """Get all available health data for analysis"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get activities data
            activities = []
            cursor = conn.execute("""
                SELECT date, type, duration_s, distance_m, calories, avg_hr, max_hr, steps, elevation_gain_m, raw_data
                FROM activities 
                ORDER BY date DESC 
                LIMIT 50
            """)
            for row in cursor.fetchall():
                activities.append({
                    "date": row[0],
                    "type": row[1],
                    "duration_minutes": round(row[2] / 60, 1) if row[2] else 0,
                    "distance_km": round(row[3] / 1000, 2) if row[3] else 0,
                    "calories": row[4],
                    "avg_hr": row[5],
                    "max_hr": row[6],
                    "steps": row[7],
                    "elevation_gain_m": row[8]
                })
            
            # Get sleep data
            sleep_records = []
            cursor = conn.execute("""
                SELECT date, duration_s, deep_sleep_s, light_sleep_s, rem_sleep_s, awake_s, sleep_score, efficiency_percent
                FROM sleep_records 
                ORDER BY date DESC 
                LIMIT 30
            """)
            for row in cursor.fetchall():
                sleep_records.append({
                    "date": row[0],
                    "total_hours": round(row[1] / 3600, 1) if row[1] else 0,
                    "deep_hours": round(row[2] / 3600, 1) if row[2] else 0,
                    "light_hours": round(row[3] / 3600, 1) if row[3] else 0,
                    "rem_hours": round(row[4] / 3600, 1) if row[4] else 0,
                    "awake_hours": round(row[5] / 3600, 1) if row[5] else 0,
                    "sleep_score": row[6],
                    "efficiency_percent": row[7]
                })
            
            # Get biomarkers
            biomarkers = []
            cursor = conn.execute("""
                SELECT name, value, unit, date, source
                FROM biomarkers 
                ORDER BY date DESC
            """)
            for row in cursor.fetchall():
                biomarkers.append({
                    "name": row[0],
                    "value": row[1],
                    "unit": row[2],
                    "date": row[3],
                    "source": row[4]
                })
            
            # Get important Garmin data
            garmin_insights = {}
            
            # Daily steps
            cursor = conn.execute("""
                SELECT date, value_numeric 
                FROM garmin_data 
                WHERE data_type = 'daily_steps' 
                ORDER BY date DESC 
                LIMIT 30
            """)
            garmin_insights["daily_steps"] = [{"date": row[0], "steps": row[1]} for row in cursor.fetchall()]
            
            # Stats and body metrics
            cursor = conn.execute("""
                SELECT date, raw_data 
                FROM garmin_data 
                WHERE data_type = 'stats_and_body' 
                ORDER BY date DESC 
                LIMIT 30
            """)
            body_stats = []
            for row in cursor.fetchall():
                try:
                    data = json.loads(row[1])
                    body_stats.append({
                        "date": row[0],
                        "data": data
                    })
                except:
                    pass
            garmin_insights["body_stats"] = body_stats
            
            conn.close()
            
            return {
                "activities": activities,
                "sleep_records": sleep_records,
                "biomarkers": biomarkers,
                "garmin_insights": garmin_insights,
                "data_summary": {
                    "activities_count": len(activities),
                    "sleep_records_count": len(sleep_records),
                    "biomarkers_count": len(biomarkers),
                    "date_range": f"{activities[-1]['date'] if activities else 'N/A'} to {activities[0]['date'] if activities else 'N/A'}"
                }
            }
            
        except Exception as e:
            print(f"Error getting health data: {e}")
            return {}
    
    async def generate_health_insights(self, question: str = None) -> Dict[str, Any]:
        """Generate comprehensive health insights using Ollama"""
        try:
            # Get all health data
            health_data = await self.get_comprehensive_health_data()
            
            if not health_data or not any([health_data.get("activities"), health_data.get("biomarkers"), health_data.get("sleep_records")]):
                return {
                    "response": "No health data available for analysis. Please sync your Garmin data and upload health reports first.",
                    "insights": [],
                    "recommendations": []
                }
            
            # Create comprehensive analysis prompt
            data_summary = self.create_data_summary(health_data)
            
            if question:
                prompt = f"""
You are a health and wellness advisor analyzing comprehensive health data. Here is the user's question: "{question}"

{data_summary}

Please provide a detailed, personalized analysis addressing their question, including:
1. Direct answer to their question
2. Relevant insights from their data
3. Specific recommendations
4. Any concerning patterns or positive trends

Be specific and reference actual data points.
"""
            else:
                prompt = f"""
You are a health and wellness advisor analyzing comprehensive health data. Please provide a detailed health assessment.

{data_summary}

Please provide:
1. Overall health assessment
2. Key insights from the data
3. Specific recommendations for improvement
4. Any concerning patterns or positive trends
5. Actionable next steps

Be specific and reference actual data points from the user's data.
"""
            
            # Call Ollama API
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "top_p": 0.9,
                        "max_tokens": 1000
                    }
                },
                timeout=60
            )
            
            if response.status_code == 200:
                llm_response = response.json().get("response", "")
                
                # Extract insights and recommendations
                insights, recommendations = self.extract_insights_and_recommendations(llm_response, health_data)
                
                return {
                    "response": llm_response,
                    "insights": insights,
                    "recommendations": recommendations,
                    "data_analyzed": health_data["data_summary"]
                }
            else:
                return {
                    "response": "LLM service temporarily unavailable. Here's a basic analysis based on your data.",
                    "insights": self.generate_basic_insights(health_data),
                    "recommendations": self.generate_basic_recommendations(health_data)
                }
                
        except Exception as e:
            print(f"Error generating insights: {e}")
            return {
                "response": f"Analysis temporarily unavailable. Error: {str(e)}",
                "insights": [],
                "recommendations": []
            }
    
    def create_data_summary(self, health_data: Dict[str, Any]) -> str:
        """Create a comprehensive data summary for LLM analysis"""
        summary_parts = []
        
        # Activities summary
        activities = health_data.get("activities", [])
        if activities:
            total_activities = len(activities)
            activity_types = {}
            total_calories = 0
            total_duration = 0
            avg_hr_values = []
            
            for activity in activities:
                activity_type = activity.get("type", "unknown")
                if isinstance(activity_type, dict):
                    activity_type = activity_type.get("typeKey", "unknown")
                
                activity_types[activity_type] = activity_types.get(activity_type, 0) + 1
                total_calories += activity.get("calories", 0)
                total_duration += activity.get("duration_minutes", 0)
                if activity.get("avg_hr"):
                    avg_hr_values.append(activity["avg_hr"])
            
            avg_hr = round(sum(avg_hr_values) / len(avg_hr_values)) if avg_hr_values else 0
            
            summary_parts.append(f"""
ACTIVITY DATA ({total_activities} activities):
- Most common activity: {max(activity_types.items(), key=lambda x: x[1])[0]} ({max(activity_types.values())} sessions)
- Total calories burned: {total_calories:,}
- Total exercise time: {total_duration:.1f} minutes
- Average heart rate: {avg_hr} bpm
- Recent activities: {', '.join([f"{a['type']['typeKey'] if isinstance(a['type'], dict) else str(a['type'])[:10]} ({a['date']})" for a in activities[:5]])}
""")
        
        # Biomarkers summary
        biomarkers = health_data.get("biomarkers", [])
        if biomarkers:
            summary_parts.append(f"""
LABORATORY RESULTS ({len(biomarkers)} biomarkers from {biomarkers[0]['date']}):
""")
            for biomarker in biomarkers:
                summary_parts.append(f"- {biomarker['name']}: {biomarker['value']} {biomarker['unit']}")
        
        # Sleep summary
        sleep_records = health_data.get("sleep_records", [])
        if sleep_records:
            avg_sleep = sum(s["total_hours"] for s in sleep_records) / len(sleep_records)
            avg_score = sum(s["sleep_score"] for s in sleep_records if s["sleep_score"]) / len([s for s in sleep_records if s["sleep_score"]])
            
            summary_parts.append(f"""
SLEEP DATA ({len(sleep_records)} nights):
- Average sleep duration: {avg_sleep:.1f} hours
- Average sleep score: {avg_score:.0f}/100
- Recent sleep pattern: {', '.join([f"{s['total_hours']}h ({s['date']})" for s in sleep_records[:5]])}
""")
        
        # Garmin insights summary
        garmin_insights = health_data.get("garmin_insights", {})
        if garmin_insights.get("daily_steps"):
            avg_steps = sum(d["steps"] for d in garmin_insights["daily_steps"] if d["steps"]) / len([d for d in garmin_insights["daily_steps"] if d["steps"]])
            summary_parts.append(f"""
DAILY ACTIVITY:
- Average daily steps: {avg_steps:,.0f}
""")
        
        return "\n".join(summary_parts)
    
    def extract_insights_and_recommendations(self, llm_response: str, health_data: Dict[str, Any]) -> tuple:
        """Extract specific insights and recommendations from LLM response"""
        insights = []
        recommendations = []
        
        # Add data-driven insights
        activities = health_data.get("activities", [])
        biomarkers = health_data.get("biomarkers", [])
        
        if activities:
            badminton_sessions = [a for a in activities if "badminton" in str(a.get("type", "")).lower()]
            if badminton_sessions:
                avg_duration = sum(a["duration_minutes"] for a in badminton_sessions) / len(badminton_sessions)
                avg_calories = sum(a["calories"] for a in badminton_sessions) / len(badminton_sessions)
                insights.append(f"Badminton Focus: {len(badminton_sessions)} sessions averaging {avg_duration:.0f} minutes and {avg_calories:.0f} calories")
        
        if biomarkers:
            cholesterol_data = [b for b in biomarkers if "cholesterol" in b["name"].lower()]
            if cholesterol_data:
                insights.append("Latest cholesterol panel available for cardiovascular risk assessment")
        
        # Extract recommendations from LLM response
        if "recommend" in llm_response.lower():
            lines = llm_response.split('\n')
            for line in lines:
                if any(word in line.lower() for word in ["recommend", "should", "consider", "try"]):
                    recommendations.append(line.strip())
        
        return insights[:5], recommendations[:5]  # Limit to 5 each
    
    def generate_basic_insights(self, health_data: Dict[str, Any]) -> List[str]:
        """Generate basic insights when LLM is unavailable"""
        insights = []
        
        activities = health_data.get("activities", [])
        biomarkers = health_data.get("biomarkers", [])
        sleep_records = health_data.get("sleep_records", [])
        
        if activities:
            insights.append(f"Activity Analysis: {len(activities)} workouts recorded with consistent badminton training")
        
        if biomarkers:
            for biomarker in biomarkers:
                if "cholesterol" in biomarker["name"].lower():
                    insights.append(f"{biomarker['name']}: {biomarker['value']} {biomarker['unit']}")
        
        if sleep_records:
            avg_sleep = sum(s["total_hours"] for s in sleep_records) / len(sleep_records)
            insights.append(f"Sleep Pattern: Averaging {avg_sleep:.1f} hours per night")
        
        return insights
    
    def generate_basic_recommendations(self, health_data: Dict[str, Any]) -> List[str]:
        """Generate basic recommendations when LLM is unavailable"""
        recommendations = []
        
        biomarkers = health_data.get("biomarkers", [])
        activities = health_data.get("activities", [])
        
        # Cholesterol recommendations
        for biomarker in biomarkers:
            if biomarker["name"] == "LDL Cholesterol" and biomarker["value"] > 130:
                recommendations.append("Consider dietary changes to reduce LDL cholesterol")
            if biomarker["name"] == "HDL Cholesterol" and biomarker["value"] < 50:
                recommendations.append("Increase aerobic exercise to boost HDL cholesterol")
        
        # Activity recommendations
        if activities:
            total_weekly_calories = sum(a["calories"] for a in activities if a["date"] >= (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"))
            if total_weekly_calories < 2000:
                recommendations.append("Consider increasing weekly exercise intensity or frequency")
        
        return recommendations

# Global instance
health_llm_service = HealthLLMService()