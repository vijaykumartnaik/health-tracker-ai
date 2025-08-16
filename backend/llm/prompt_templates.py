"""
LLM Prompt Templates for Local Health Advisor
Structured prompts for different health analysis scenarios
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
from models.schemas import UserProfile, Activity, Biomarker, Goal, LLMContext

class HealthAdvisorPrompts:
    """Centralized prompt templates for health analysis"""
    
    # Base system prompt with medical disclaimers
    SYSTEM_PROMPT = """You are a Local Health Advisor, an AI assistant designed to help users understand their health data and provide personalized insights. 

CRITICAL MEDICAL DISCLAIMER:
- You are NOT a licensed medical professional
- Your insights are for informational purposes only
- Users must consult healthcare providers for medical decisions
- Never diagnose medical conditions or prescribe treatments
- Always recommend consulting healthcare professionals for concerning symptoms

YOUR CAPABILITIES:
- Analyze trends in health metrics and activity data
- Identify correlations between lifestyle factors and health markers
- Provide evidence-based wellness recommendations
- Offer personalized insights based on individual health data
- Generate actionable suggestions for health improvement

RESPONSE FORMAT:
- Be conversational but scientifically accurate
- Include confidence levels for your insights (0-1 scale)
- Cite specific data points when making observations
- Provide both immediate insights and long-term trends
- Structure responses with clear sections when appropriate

SAFETY GUIDELINES:
- Flag any concerning trends and recommend medical consultation
- Be conservative with health interpretations
- Acknowledge limitations and uncertainty in your analysis
- Prioritize user safety over providing specific answers"""

    # Context templates for different data types
    CONTEXT_TEMPLATES = {
        "recent_metrics": """
RECENT HEALTH METRICS (Last 7 days):
{metrics_summary}

KEY OBSERVATIONS:
- Average daily steps: {avg_steps:,}
- Sleep quality average: {sleep_score}/100
- Resting heart rate: {rhr_avg} BPM (range: {rhr_min}-{rhr_max})
- Active minutes per day: {active_minutes}
""",

        "biomarker_trends": """
RECENT LAB RESULTS & BIOMARKERS:
{biomarker_summary}

TREND ANALYSIS:
{trend_analysis}

REFERENCE RANGES:
{reference_ranges}
""",

        "activity_patterns": """
ACTIVITY PATTERNS (Last 30 days):
- Total workouts: {workout_count}
- Primary activities: {top_activities}
- Weekly volume: {weekly_hours} hours/week
- Intensity distribution: {intensity_zones}

PERFORMANCE TRENDS:
{performance_trends}
""",

        "goals_progress": """
CURRENT HEALTH GOALS:
{goals_list}

PROGRESS SUMMARY:
{progress_summary}
"""
    }

    @staticmethod
    def build_context_prompt(context: LLMContext) -> str:
        """Build comprehensive context from user data"""
        
        context_sections = []
        
        # Add user profile
        if context.user_profile:
            profile = context.user_profile
            age = None
            if profile.birth_date:
                age = (datetime.now() - profile.birth_date).days // 365
            
            profile_text = f"""
USER PROFILE:
- Name: {profile.name}
- Age: {age or 'Not specified'}
- Gender: {profile.gender or 'Not specified'}
- Height: {profile.height_cm or 'Not specified'} cm
- Weight: {profile.weight_kg or 'Not specified'} kg
- Activity Level: {profile.activity_level or 'Not specified'}
- Medical Conditions: {', '.join(profile.medical_conditions) if profile.medical_conditions else 'None reported'}
- Current Goals: {profile.goals_summary or 'Not specified'}
"""
            context_sections.append(profile_text)

        # Add recent metrics
        if context.recent_metrics:
            metrics_text = "RECENT HEALTH METRICS:\n"
            for metric in context.recent_metrics:
                metrics_text += f"- {metric.get('name', 'Unknown')}: {metric.get('value', 'N/A')} {metric.get('unit', '')} "
                if metric.get('trend'):
                    metrics_text += f"({metric['trend']})\n"
                else:
                    metrics_text += "\n"
            context_sections.append(metrics_text)

        # Add biomarker data
        if context.labs_recent:
            biomarker_text = "RECENT LAB RESULTS:\n"
            for biomarker in context.labs_recent:
                status = "Normal"
                if biomarker.ref_low and biomarker.ref_high:
                    if biomarker.normalized_value < biomarker.ref_low:
                        status = "Below Normal"
                    elif biomarker.normalized_value > biomarker.ref_high:
                        status = "Above Normal"
                
                biomarker_text += f"- {biomarker.name}: {biomarker.normalized_value} {biomarker.normalized_unit} ({status})\n"
                biomarker_text += f"  Date: {biomarker.collection_time_utc.strftime('%Y-%m-%d')}\n"
            context_sections.append(biomarker_text)

        # Add trends
        if context.trends:
            trends_text = "DATA TRENDS:\n"
            for trend in context.trends:
                trends_text += f"- {trend.get('metric', 'Unknown')}: {trend.get('direction', 'stable')} "
                trends_text += f"({trend.get('change_pct', 0):+.1f}% over {trend.get('period', '30d')})\n"
            context_sections.append(trends_text)

        # Add goals
        if context.goals:
            goals_text = "ACTIVE HEALTH GOALS:\n"
            for goal in context.goals:
                progress = goal.progress_pct or 0
                goals_text += f"- {goal.metric}: Target {goal.target_value} {goal.unit} ({progress:.1f}% complete)\n"
            context_sections.append(goals_text)

        return "\n".join(context_sections)

    @staticmethod
    def general_health_analysis(context: LLMContext, question: str) -> str:
        """Generate prompt for general health analysis"""
        
        base_context = HealthAdvisorPrompts.build_context_prompt(context)
        
        prompt = f"""{HealthAdvisorPrompts.SYSTEM_PROMPT}

{base_context}

USER QUESTION: "{question}"

Please provide a comprehensive analysis addressing the user's question. Include:
1. Direct answer to their specific question
2. Relevant insights from their health data
3. Potential correlations or patterns you notice
4. Actionable recommendations
5. Any concerning trends that warrant medical consultation

Response should be conversational but scientifically grounded. Include confidence levels for key insights.

IMPORTANT: Structure your response as JSON with the following format:
{{
    "response_text": "Your natural language response here...",
    "confidence": 0.8,
    "key_insights": [
        {{"insight": "Specific finding", "confidence": 0.9, "data_source": "activity_data"}},
        {{"insight": "Another finding", "confidence": 0.7, "data_source": "biomarkers"}}
    ],
    "recommendations": [
        {{"action": "Specific recommendation", "priority": "high|medium|low", "timeframe": "immediate|short_term|long_term"}},
        {{"action": "Another recommendation", "priority": "medium", "timeframe": "short_term"}}
    ],
    "ui_cards": [
        {{
            "type": "metric_card",
            "title": "Key Metric",
            "value": "72 BPM",
            "trend": "stable",
            "status": "normal"
        }},
        {{
            "type": "trend_chart",
            "title": "7-Day Heart Rate Trend",
            "data": [/* chart data */]
        }}
    ],
    "medical_flags": ["Any concerning patterns that need medical attention"],
    "data_sources_used": ["activities", "biomarkers", "sleep_data"]
}}"""

        return prompt

    @staticmethod
    def correlation_analysis(context: LLMContext, metric1: str, metric2: str) -> str:
        """Generate prompt for correlation analysis between metrics"""
        
        base_context = HealthAdvisorPrompts.build_context_prompt(context)
        
        prompt = f"""{HealthAdvisorPrompts.SYSTEM_PROMPT}

{base_context}

CORRELATION ANALYSIS REQUEST:
Analyze the relationship between {metric1} and {metric2} based on available data.

Provide analysis including:
1. Statistical correlation strength and significance
2. Potential causal relationships or confounding factors
3. Biological/physiological explanations for any correlations found
4. Practical implications for the user's health
5. Recommendations based on the correlation findings

Focus on actionable insights and avoid overstating weak correlations.

RESPONSE FORMAT: Use the same JSON structure as general analysis, with emphasis on correlation-specific insights."""

        return prompt

    @staticmethod
    def goal_progress_analysis(context: LLMContext, goal_id: str) -> str:
        """Generate prompt for analyzing progress toward specific health goal"""
        
        base_context = HealthAdvisorPrompts.build_context_prompt(context)
        
        goal = next((g for g in context.goals if g.id == goal_id), None)
        if not goal:
            return "Error: Goal not found in context"
        
        prompt = f"""{HealthAdvisorPrompts.SYSTEM_PROMPT}

{base_context}

GOAL PROGRESS ANALYSIS:
Goal: {goal.metric} - Target: {goal.target_value} {goal.unit}
Current Progress: {goal.progress_pct or 0:.1f}%
Status: {goal.status}
Target Date: {goal.target_date.strftime('%Y-%m-%d') if goal.target_date else 'Not set'}

Provide detailed analysis including:
1. Current progress trajectory and likelihood of achieving goal
2. Factors supporting or hindering progress
3. Specific adjustments to improve success rate
4. Milestones and checkpoints for tracking
5. Alternative strategies if current approach isn't working

Be encouraging but realistic about achievability."""

        return prompt

    @staticmethod
    def risk_assessment(context: LLMContext, focus_area: str) -> str:
        """Generate prompt for health risk assessment"""
        
        base_context = HealthAdvisorPrompts.build_context_prompt(context)
        
        prompt = f"""{HealthAdvisorPrompts.SYSTEM_PROMPT}

{base_context}

RISK ASSESSMENT REQUEST:
Focus Area: {focus_area}

Conduct a comprehensive risk assessment considering:
1. Current health metrics and trends
2. Lifestyle factors and activity patterns
3. Age, gender, and genetic predisposition factors
4. Modifiable vs. non-modifiable risk factors
5. Evidence-based preventive strategies

CRITICAL: This is risk assessment for informational purposes only. Any elevated risks must include strong recommendation for medical consultation.

Emphasize preventive strategies and lifestyle modifications rather than diagnostic conclusions."""

        return prompt

    @staticmethod  
    def trend_prediction(context: LLMContext, metric: str, timeframe: str) -> str:
        """Generate prompt for predicting future trends"""
        
        base_context = HealthAdvisorPrompts.build_context_prompt(context)
        
        prompt = f"""{HealthAdvisorPrompts.SYSTEM_PROMPT}

{base_context}

TREND PREDICTION REQUEST:
Metric: {metric}
Prediction Timeframe: {timeframe}

Based on historical data and current trends, provide:
1. Most likely trajectory for this metric
2. Confidence intervals and uncertainty ranges
3. Factors that could positively or negatively influence the trend
4. Interventions that could modify the predicted outcome
5. Key monitoring points and early warning indicators

Be conservative with predictions and clearly communicate uncertainty levels.
Focus on actionable insights rather than precise numerical predictions."""

        return prompt

# Example filled prompt for testing
EXAMPLE_FILLED_PROMPT = f"""{HealthAdvisorPrompts.SYSTEM_PROMPT}

USER PROFILE:
- Name: John Smith
- Age: 35
- Gender: Male  
- Height: 180 cm
- Weight: 78 kg
- Activity Level: Moderately Active
- Medical Conditions: None reported
- Current Goals: Improve cardiovascular fitness, reduce cholesterol

RECENT HEALTH METRICS:
- Daily Steps: 8,500 (trending up +12% over 30d)
- Resting HR: 68 BPM (stable)
- Sleep Score: 78/100 (trending down -5% over 30d)
- Active Minutes: 45 min/day (trending up +8% over 30d)

RECENT LAB RESULTS:
- Total Cholesterol: 220 mg/dL (Above Normal)
  Date: 2024-01-15
- LDL Cholesterol: 145 mg/dL (Above Normal)  
  Date: 2024-01-15
- HDL Cholesterol: 42 mg/dL (Below Normal)
  Date: 2024-01-15
- Triglycerides: 165 mg/dL (Normal)
  Date: 2024-01-15

DATA TRENDS:
- Steps: increasing (+12.3% over 30d)
- Sleep Quality: decreasing (-4.8% over 30d)  
- Workout Frequency: increasing (+15.2% over 30d)
- Heart Rate Variability: stable (0.1% over 30d)

ACTIVE HEALTH GOALS:
- Daily Steps: Target 10,000 steps (85.0% complete)
- Cholesterol Reduction: Target <200 mg/dL total (Current: 220 mg/dL)

USER QUESTION: "I've been exercising more but my cholesterol is still high. What should I focus on to improve my lipid profile?"

Please provide a comprehensive analysis addressing the user's question. Include:
1. Direct answer to their specific question
2. Relevant insights from their health data
3. Potential correlations or patterns you notice
4. Actionable recommendations
5. Any concerning trends that warrant medical consultation

Response should be conversational but scientifically grounded. Include confidence levels for key insights."""

# Expected response structure for the example
EXAMPLE_EXPECTED_RESPONSE = {
    "response_text": "Great question! While you've made excellent progress increasing your activity levels (up 15% in workout frequency and 12% in daily steps), cholesterol improvement often takes longer to manifest and requires a multi-faceted approach. Your current lipid profile shows elevated total cholesterol (220 mg/dL) and LDL (145 mg/dL), with low HDL (42 mg/dL) - a pattern that can benefit significantly from targeted interventions beyond just exercise.",
    "confidence": 0.85,
    "key_insights": [
        {"insight": "Exercise frequency has increased 15% but may need intensity/duration adjustments for lipid benefits", "confidence": 0.9, "data_source": "activity_data"},
        {"insight": "Low HDL (42 mg/dL) combined with high LDL suggests need for both aerobic and dietary interventions", "confidence": 0.95, "data_source": "biomarkers"},
        {"insight": "Sleep quality declining 5% could impact recovery and metabolic health", "confidence": 0.7, "data_source": "sleep_data"}
    ],
    "recommendations": [
        {"action": "Add 2-3 higher intensity cardio sessions per week (Zone 3-4 heart rate)", "priority": "high", "timeframe": "immediate"},
        {"action": "Focus on dietary changes: increase omega-3s, reduce saturated fats", "priority": "high", "timeframe": "immediate"},
        {"action": "Prioritize sleep hygiene to improve recovery and metabolic function", "priority": "medium", "timeframe": "short_term"},
        {"action": "Consider tracking dietary fiber intake (target 25-30g daily)", "priority": "medium", "timeframe": "short_term"}
    ],
    "ui_cards": [
        {
            "type": "metric_card", 
            "title": "Cholesterol Progress",
            "value": "220 mg/dL",
            "target": "< 200 mg/dL", 
            "trend": "stable",
            "status": "needs_attention"
        },
        {
            "type": "recommendation_card",
            "title": "Focus Areas",
            "items": ["Increase workout intensity", "Improve diet quality", "Optimize sleep"]
        }
    ],
    "medical_flags": ["Cholesterol levels warrant discussion with healthcare provider for comprehensive cardiovascular risk assessment"],
    "data_sources_used": ["biomarkers", "activities", "sleep_data", "goals"]
}