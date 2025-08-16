"""
LLM Orchestrator Service for Ollama Integration
Handles context building, prompt generation, and response processing
"""

import asyncio
import json
import logging
from typing import Dict, List, Optional, Any, AsyncGenerator
import httpx
from datetime import datetime, timedelta
import numpy as np

from core.config import get_settings
from core.database import get_db_session, get_analytics_db
from models.schemas import (
    LLMContext, LLMResponse, ChatRequest, ChatResponse,
    UserProfile, Activity, Biomarker, Goal, Insight
)
from llm.prompt_templates import HealthAdvisorPrompts
from services.vector_store import VectorStoreService

logger = logging.getLogger(__name__)
settings = get_settings()

class LLMOrchestratorService:
    """Service for orchestrating LLM interactions with health data"""
    
    def __init__(self):
        self.ollama_url = settings.ollama_base_url
        self.model = settings.ollama_model
        self.embedding_model = settings.ollama_embedding_model
        self.timeout = settings.llm_timeout
        self.max_tokens = settings.llm_max_tokens
        self.temperature = settings.llm_temperature
        
        self.vector_store = VectorStoreService()
        
        # Initialize HTTP client
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5)
        )
    
    async def chat(self, request: ChatRequest, user_id: str = "default") -> ChatResponse:
        """
        Process chat request with health context
        
        Args:
            request: Chat request with question and parameters
            user_id: User identifier for context loading
            
        Returns:
            ChatResponse with LLM response and metadata
        """
        
        try:
            # Build context from user data
            context = await self._build_context(user_id, request.scope, request.question)
            
            # Generate appropriate prompt
            if request.scope == "correlation":
                prompt = HealthAdvisorPrompts.correlation_analysis(
                    context, 
                    request.question, 
                    request.question  # TODO: Parse metrics from question
                )
            elif request.scope == "risk_assessment":
                prompt = HealthAdvisorPrompts.risk_assessment(context, request.scope)
            else:
                prompt = HealthAdvisorPrompts.general_health_analysis(context, request.question)
            
            # Call LLM
            llm_response = await self._call_ollama(prompt)
            
            # Parse and validate response
            parsed_response = await self._parse_llm_response(llm_response)
            
            # Calculate confidence and add metadata
            final_response = await self._enhance_response(parsed_response, context)
            
            # Store conversation for future reference
            conversation_id = await self._store_conversation(request, final_response, user_id)
            
            return ChatResponse(
                response=final_response,
                conversation_id=conversation_id,
                context_used=context if request.include_context else None
            )
            
        except Exception as e:
            logger.error(f"Chat processing failed: {e}")
            
            # Return error response
            error_response = LLMResponse(
                text=f"I apologize, but I'm having trouble processing your request right now. Error: {str(e)}",
                confidence=0.0,
                ui_cards=[],
                recommendations=[],
                data_sources_used=[],
                uncertainty_notes="System error occurred during processing",
                medical_disclaimer=True
            )
            
            return ChatResponse(
                response=error_response,
                conversation_id="error",
                context_used=None
            )
    
    async def generate_insights(
        self, 
        user_id: str = "default",
        timeframe: str = "30d",
        focus_areas: Optional[List[str]] = None
    ) -> List[Insight]:
        """
        Generate proactive health insights for user
        
        Args:
            user_id: User identifier
            timeframe: Analysis timeframe (7d, 30d, 90d, 1y)
            focus_areas: Specific areas to focus on
            
        Returns:
            List of generated insights
        """
        
        try:
            # Build comprehensive context
            context = await self._build_context(user_id, "general", None, timeframe)
            
            # Generate insights for different areas
            insight_requests = [
                ("trend_analysis", "Analyze recent trends in my health metrics"),
                ("goal_progress", "How am I progressing toward my health goals?"), 
                ("correlation_findings", "Are there any interesting correlations in my data?"),
                ("risk_factors", "What health risks should I be aware of?")
            ]
            
            if focus_areas:
                insight_requests = [(area, f"Provide insights about {area}") for area in focus_areas]
            
            insights = []
            
            for insight_type, question in insight_requests:
                try:
                    prompt = HealthAdvisorPrompts.general_health_analysis(context, question)
                    llm_response = await self._call_ollama(prompt)
                    parsed_response = await self._parse_llm_response(llm_response)
                    
                    # Convert to Insight object
                    insight = await self._response_to_insight(parsed_response, insight_type, user_id)
                    insights.append(insight)
                    
                except Exception as e:
                    logger.warning(f"Failed to generate insight for {insight_type}: {e}")
            
            # Store insights in database
            await self._store_insights(insights)
            
            return insights
            
        except Exception as e:
            logger.error(f"Insight generation failed: {e}")
            return []
    
    async def _build_context(
        self, 
        user_id: str,
        scope: Optional[str] = None,
        question: Optional[str] = None,
        timeframe: str = "30d"
    ) -> LLMContext:
        """Build comprehensive context from user data"""
        
        context = LLMContext()
        
        async with get_db_session() as db:
            
            # Load user profile
            # TODO: Implement user profile query
            context.user_profile = None  # UserProfile query
            
            # Load recent metrics based on timeframe
            days = int(timeframe.replace('d', '').replace('y', '')) * (365 if 'y' in timeframe else 1)
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            # Load activities
            # TODO: Implement activity queries
            activities = []  # Query activities since cutoff_date
            context.recent_metrics.extend(
                self._activities_to_metrics(activities)
            )
            
            # Load biomarkers
            # TODO: Implement biomarker queries  
            biomarkers = []  # Query biomarkers since cutoff_date
            context.labs_recent = biomarkers
            
            # Load goals
            # TODO: Implement goal queries
            context.goals = []  # Query active goals
            
            # Calculate trends
            context.trends = await self._calculate_trends(user_id, timeframe)
        
        # Add relevant context from vector store if question provided
        if question:
            similar_context = await self.vector_store.search_similar(question, top_k=3)
            # TODO: Add similar context to prompt
        
        context.question = question
        context.scope = scope
        context.time_range = timeframe
        
        return context
    
    async def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API with prompt"""
        
        try:
            # Prepare request
            request_data = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                    "top_k": 40,
                    "top_p": 0.9
                }
            }
            
            # Make request
            response = await self.client.post(
                f"{self.ollama_url}/api/generate",
                json=request_data
            )
            response.raise_for_status()
            
            # Parse response
            result = response.json()
            return result.get("response", "")
            
        except httpx.TimeoutException:
            logger.error("Ollama request timed out")
            raise RuntimeError("LLM request timed out")
        except httpx.HTTPError as e:
            logger.error(f"Ollama HTTP error: {e}")
            raise RuntimeError(f"LLM service error: {e}")
        except Exception as e:
            logger.error(f"Ollama request failed: {e}")
            raise RuntimeError(f"LLM request failed: {e}")
    
    async def _parse_llm_response(self, raw_response: str) -> LLMResponse:
        """Parse and validate LLM response"""
        
        try:
            # Try to extract JSON from response
            json_start = raw_response.find('{')
            json_end = raw_response.rfind('}') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = raw_response[json_start:json_end]
                parsed_json = json.loads(json_str)
                
                # Validate required fields
                response_text = parsed_json.get("response_text", raw_response)
                confidence = float(parsed_json.get("confidence", 0.5))
                confidence = max(0.0, min(1.0, confidence))  # Clamp to 0-1
                
                return LLMResponse(
                    text=response_text,
                    confidence=confidence,
                    ui_cards=parsed_json.get("ui_cards", []),
                    recommendations=parsed_json.get("recommendations", []),
                    data_sources_used=parsed_json.get("data_sources_used", []),
                    uncertainty_notes=parsed_json.get("uncertainty_notes"),
                    medical_disclaimer=True
                )
            else:
                # Fallback: treat entire response as text
                return LLMResponse(
                    text=raw_response,
                    confidence=0.6,  # Medium confidence for unstructured response
                    ui_cards=[],
                    recommendations=[],
                    data_sources_used=[],
                    uncertainty_notes="Response format could not be parsed",
                    medical_disclaimer=True
                )
                
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM response as JSON")
            return LLMResponse(
                text=raw_response,
                confidence=0.5,
                ui_cards=[],
                recommendations=[],
                data_sources_used=[],
                uncertainty_notes="Response parsing failed",
                medical_disclaimer=True
            )
        except Exception as e:
            logger.error(f"Error parsing LLM response: {e}")
            return LLMResponse(
                text=raw_response,
                confidence=0.3,
                ui_cards=[],
                recommendations=[],
                data_sources_used=[],
                uncertainty_notes=f"Parse error: {str(e)}",
                medical_disclaimer=True
            )
    
    async def _enhance_response(self, response: LLMResponse, context: LLMContext) -> LLMResponse:
        """Enhance response with additional metadata and validation"""
        
        # Validate confidence based on data availability
        data_quality_score = self._assess_data_quality(context)
        adjusted_confidence = response.confidence * data_quality_score
        
        # Add data quality notes
        uncertainty_notes = response.uncertainty_notes or ""
        if data_quality_score < 0.8:
            uncertainty_notes += f" Data quality score: {data_quality_score:.1f}. "
        
        # Validate medical flags
        medical_flags = self._detect_medical_flags(response.text, context)
        if medical_flags:
            uncertainty_notes += "Consider consulting healthcare provider. "
        
        # Enhance UI cards with additional context
        enhanced_ui_cards = await self._enhance_ui_cards(response.ui_cards, context)
        
        return LLMResponse(
            text=response.text,
            confidence=adjusted_confidence,
            ui_cards=enhanced_ui_cards,
            recommendations=response.recommendations,
            data_sources_used=response.data_sources_used,
            uncertainty_notes=uncertainty_notes,
            medical_disclaimer=True
        )
    
    def _activities_to_metrics(self, activities: List[Activity]) -> List[Dict[str, Any]]:
        """Convert activities to metric summaries"""
        
        if not activities:
            return []
        
        # Aggregate metrics
        total_activities = len(activities)
        total_duration = sum(a.duration_s for a in activities if a.duration_s)
        total_distance = sum(a.distance_m or 0 for a in activities)
        total_calories = sum(a.calories_kcal or 0 for a in activities)
        avg_hr = np.mean([a.avg_hr_bpm for a in activities if a.avg_hr_bpm])
        
        return [
            {
                "name": "Total Activities",
                "value": total_activities,
                "unit": "count",
                "period": "recent"
            },
            {
                "name": "Total Exercise Duration", 
                "value": round(total_duration / 3600, 1),
                "unit": "hours",
                "period": "recent"
            },
            {
                "name": "Total Distance",
                "value": round(total_distance / 1000, 1),
                "unit": "km",
                "period": "recent"
            },
            {
                "name": "Average Heart Rate",
                "value": round(avg_hr) if not np.isnan(avg_hr) else None,
                "unit": "BPM",
                "period": "recent"
            }
        ]
    
    async def _calculate_trends(self, user_id: str, timeframe: str) -> List[Dict[str, Any]]:
        """Calculate trends for key metrics"""
        
        trends = []
        
        try:
            analytics_db = get_analytics_db()
            
            # Calculate activity trends
            activity_trend_query = f"""
            SELECT 
                'steps' as metric,
                AVG(total_steps) as avg_value,
                (MAX(total_steps) - MIN(total_steps)) / NULLIF(MIN(total_steps), 0) * 100 as change_pct
            FROM activity_metrics_daily 
            WHERE date >= CURRENT_DATE - INTERVAL {timeframe.replace('d', '')} DAYS
            AND user_id = ?
            """
            
            result = analytics_db.execute(activity_trend_query, (user_id,)).fetchone()
            if result and result[1]:
                trends.append({
                    "metric": result[0],
                    "direction": "increasing" if result[2] > 5 else "decreasing" if result[2] < -5 else "stable",
                    "change_pct": round(result[2], 1) if result[2] else 0,
                    "period": timeframe
                })
            
            # Add more trend calculations here...
            
        except Exception as e:
            logger.warning(f"Failed to calculate trends: {e}")
        
        return trends
    
    def _assess_data_quality(self, context: LLMContext) -> float:
        """Assess quality of available data for analysis"""
        
        score = 0.5  # Base score
        
        # User profile completeness
        if context.user_profile:
            profile_fields = [
                context.user_profile.birth_date,
                context.user_profile.height_cm,
                context.user_profile.weight_kg,
                context.user_profile.activity_level
            ]
            score += 0.1 * sum(1 for field in profile_fields if field is not None)
        
        # Recent data availability  
        if context.recent_metrics:
            score += min(0.2, len(context.recent_metrics) * 0.02)
        
        if context.labs_recent:
            score += min(0.2, len(context.labs_recent) * 0.05)
        
        return min(1.0, score)
    
    def _detect_medical_flags(self, response_text: str, context: LLMContext) -> List[str]:
        """Detect concerning patterns that warrant medical attention"""
        
        flags = []
        
        # Check for concerning biomarker values
        for biomarker in context.labs_recent:
            if (biomarker.ref_high and biomarker.normalized_value > biomarker.ref_high * 1.5) or \
               (biomarker.ref_low and biomarker.normalized_value < biomarker.ref_low * 0.5):
                flags.append(f"{biomarker.name} significantly outside normal range")
        
        # Check for concerning language in response
        concerning_phrases = [
            "significantly elevated", "critically low", "urgent", "immediate medical attention",
            "heart attack", "stroke", "emergency", "severe"
        ]
        
        for phrase in concerning_phrases:
            if phrase.lower() in response_text.lower():
                flags.append(f"Response mentions: {phrase}")
        
        return flags
    
    async def _enhance_ui_cards(
        self, 
        ui_cards: List[Dict[str, Any]], 
        context: LLMContext
    ) -> List[Dict[str, Any]]:
        """Enhance UI cards with additional data"""
        
        enhanced_cards = []
        
        for card in ui_cards:
            enhanced_card = card.copy()
            
            # Add trend data to metric cards
            if card.get("type") == "metric_card":
                metric_name = card.get("title", "").lower()
                
                # Find matching trend
                for trend in context.trends:
                    if trend["metric"].lower() in metric_name:
                        enhanced_card["trend_direction"] = trend["direction"] 
                        enhanced_card["trend_change"] = f"{trend['change_pct']:+.1f}%"
                        break
            
            enhanced_cards.append(enhanced_card)
        
        return enhanced_cards
    
    async def _response_to_insight(
        self, 
        response: LLMResponse, 
        insight_type: str,
        user_id: str
    ) -> Insight:
        """Convert LLM response to Insight object"""
        
        # Determine severity based on content
        severity = "info"
        if any(flag in response.uncertainty_notes or "" for flag in ["concerning", "elevated", "low"]):
            severity = "warning"
        if any(flag in response.uncertainty_notes or "" for flag in ["critical", "urgent", "emergency"]):
            severity = "critical"
        
        return Insight(
            id=f"insight_{insight_type}_{datetime.utcnow().isoformat()}",
            title=f"Health Insight: {insight_type.replace('_', ' ').title()}",
            body_md=response.text,
            tags=[insight_type, "ai_generated"],
            severity=severity,
            confidence=response.confidence,
            data_sources=response.data_sources_used,
            related_metrics=[],  # TODO: Extract from response
            actionable=bool(response.recommendations),
            dismissed=False
        )
    
    async def _store_conversation(
        self, 
        request: ChatRequest, 
        response: LLMResponse,
        user_id: str
    ) -> str:
        """Store conversation for future reference"""
        
        conversation_id = f"chat_{datetime.utcnow().isoformat()}"
        
        # TODO: Implement conversation storage in database
        # For now, just log
        logger.info(f"Conversation {conversation_id}: Q: {request.question[:100]}...")
        
        return conversation_id
    
    async def _store_insights(self, insights: List[Insight]):
        """Store generated insights in database"""
        
        async with get_db_session() as db:
            for insight in insights:
                # TODO: Implement insight storage
                db.add(insight)
            await db.commit()
    
    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()

# Service instance
llm_service = LLMOrchestratorService()