"""
Analytics service for health data correlation and trend analysis
"""

import numpy as np
import pandas as pd
from scipy import stats
from scipy.stats import pearsonr, spearmanr
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime, timedelta

from core.database import get_db_session, get_analytics_db
from models.schemas import CorrelationResult, TrendAnalysis, Activity, Biomarker

logger = logging.getLogger(__name__)

class HealthAnalyticsService:
    """Service for advanced health data analytics"""
    
    def __init__(self):
        self.analytics_db = get_analytics_db()
    
    async def calculate_correlations(
        self,
        user_id: str = "default",
        metric1: Optional[str] = None,
        metric2: Optional[str] = None,
        period: str = "90d",
        min_correlation: float = 0.3
    ) -> List[CorrelationResult]:
        """
        Calculate correlations between health metrics
        
        Args:
            user_id: User identifier
            metric1: Primary metric name (if None, finds top correlations)
            metric2: Secondary metric name (if None, correlates with all metrics)
            period: Analysis period (30d, 90d, 180d, 1y)
            min_correlation: Minimum correlation threshold
            
        Returns:
            List of correlation results
        """
        
        try:
            # Get data for analysis
            data_df = await self._get_correlation_data(user_id, period)
            
            if data_df.empty:
                logger.warning("No data available for correlation analysis")
                return []
            
            correlations = []
            
            if metric1 and metric2:
                # Calculate specific correlation
                correlation = await self._calculate_pair_correlation(
                    data_df, metric1, metric2, period
                )
                if correlation:
                    correlations.append(correlation)
            
            elif metric1:
                # Find all correlations with metric1
                correlations = await self._find_correlations_for_metric(
                    data_df, metric1, period, min_correlation
                )
            
            else:
                # Find top correlations across all metrics
                correlations = await self._find_top_correlations(
                    data_df, period, min_correlation
                )
            
            logger.info(f"Found {len(correlations)} significant correlations")
            return correlations
            
        except Exception as e:
            logger.error(f"Correlation analysis failed: {e}")
            return []
    
    async def analyze_trends(
        self,
        user_id: str = "default",
        metrics: List[str] = None,
        period: str = "90d"
    ) -> List[TrendAnalysis]:
        """
        Analyze trends for specified metrics
        
        Args:
            user_id: User identifier  
            metrics: List of metrics to analyze (if None, analyzes all)
            period: Analysis period
            
        Returns:
            List of trend analyses
        """
        
        try:
            # Get time series data
            data_df = await self._get_trend_data(user_id, period)
            
            if data_df.empty:
                logger.warning("No data available for trend analysis")
                return []
            
            if not metrics:
                # Analyze all available metrics
                metrics = [col for col in data_df.columns if col != 'date']
            
            trends = []
            
            for metric in metrics:
                if metric in data_df.columns:
                    trend = await self._analyze_metric_trend(
                        data_df, metric, period
                    )
                    if trend:
                        trends.append(trend)
            
            logger.info(f"Analyzed trends for {len(trends)} metrics")
            return trends
            
        except Exception as e:
            logger.error(f"Trend analysis failed: {e}")
            return []
    
    async def generate_correlation_heatmap_data(
        self,
        user_id: str = "default", 
        period: str = "90d"
    ) -> Dict[str, Any]:
        """
        Generate data for correlation heatmap visualization
        
        Returns:
            Dictionary with heatmap data and metadata
        """
        
        try:
            data_df = await self._get_correlation_data(user_id, period)
            
            if data_df.empty:
                return {"error": "No data available"}
            
            # Calculate correlation matrix
            numeric_cols = data_df.select_dtypes(include=[np.number]).columns
            correlation_matrix = data_df[numeric_cols].corr()
            
            # Convert to format for frontend
            heatmap_data = {
                "metrics": correlation_matrix.columns.tolist(),
                "correlations": correlation_matrix.values.tolist(),
                "sample_size": len(data_df),
                "period": period,
                "generated_at": datetime.utcnow().isoformat()
            }
            
            return heatmap_data
            
        except Exception as e:
            logger.error(f"Heatmap generation failed: {e}")
            return {"error": str(e)}
    
    async def predict_metric_trend(
        self,
        user_id: str,
        metric: str,
        forecast_days: int = 7
    ) -> Dict[str, Any]:
        """
        Predict future trend for a specific metric using simple linear regression
        
        Args:
            user_id: User identifier
            metric: Metric to predict
            forecast_days: Number of days to forecast
            
        Returns:
            Dictionary with prediction data
        """
        
        try:
            # Get historical data (last 90 days)
            data_df = await self._get_trend_data(user_id, "90d")
            
            if data_df.empty or metric not in data_df.columns:
                return {"error": f"No data available for {metric}"}
            
            # Prepare data for prediction
            metric_data = data_df[[metric]].dropna()
            
            if len(metric_data) < 7:
                return {"error": "Insufficient data for prediction"}
            
            # Create features (days from start)
            X = np.arange(len(metric_data)).reshape(-1, 1)
            y = metric_data[metric].values
            
            # Fit linear regression
            model = LinearRegression()
            model.fit(X, y)
            
            # Generate predictions
            future_X = np.arange(len(metric_data), len(metric_data) + forecast_days).reshape(-1, 1)
            predictions = model.predict(future_X)
            
            # Calculate confidence intervals (simple approach)
            residuals = y - model.predict(X)
            mse = np.mean(residuals ** 2)
            std_error = np.sqrt(mse)
            
            confidence_upper = predictions + 1.96 * std_error
            confidence_lower = predictions - 1.96 * std_error
            
            # Calculate R-squared
            r_squared = model.score(X, y)
            
            # Determine trend direction
            slope = model.coef_[0]
            trend_direction = "increasing" if slope > 0.01 else "decreasing" if slope < -0.01 else "stable"
            
            return {
                "metric": metric,
                "forecast_days": forecast_days,
                "predictions": predictions.tolist(),
                "confidence_upper": confidence_upper.tolist(),
                "confidence_lower": confidence_lower.tolist(),
                "slope": float(slope),
                "r_squared": float(r_squared),
                "trend_direction": trend_direction,
                "forecast_dates": [
                    (datetime.now() + timedelta(days=i+1)).strftime("%Y-%m-%d")
                    for i in range(forecast_days)
                ]
            }
            
        except Exception as e:
            logger.error(f"Prediction failed for {metric}: {e}")
            return {"error": str(e)}
    
    async def _get_correlation_data(self, user_id: str, period: str) -> pd.DataFrame:
        """Get data for correlation analysis from DuckDB"""
        
        days = self._period_to_days(period)
        
        query = f"""
        WITH daily_metrics AS (
            SELECT 
                date,
                total_steps,
                total_distance_m / 1000.0 as distance_km,
                total_calories,
                active_minutes,
                avg_hr,
                workout_count
            FROM activity_metrics_daily 
            WHERE date >= CURRENT_DATE - INTERVAL {days} DAYS
            AND user_id = ?
        ),
        biomarker_data AS (
            SELECT 
                DATE_TRUNC('day', collection_time_utc) as date,
                AVG(CASE WHEN name = 'Total Cholesterol' THEN normalized_value END) as cholesterol_total,
                AVG(CASE WHEN name = 'LDL Cholesterol' THEN normalized_value END) as cholesterol_ldl,
                AVG(CASE WHEN name = 'HDL Cholesterol' THEN normalized_value END) as cholesterol_hdl,
                AVG(CASE WHEN name = 'Triglycerides' THEN normalized_value END) as triglycerides,
                AVG(CASE WHEN name = 'Glucose' THEN normalized_value END) as glucose
            FROM biomarkers
            WHERE collection_time_utc >= CURRENT_DATE - INTERVAL {days} DAYS
            GROUP BY DATE_TRUNC('day', collection_time_utc)
        )
        SELECT 
            COALESCE(dm.date, bd.date) as date,
            dm.total_steps,
            dm.distance_km,
            dm.total_calories,
            dm.active_minutes,
            dm.avg_hr,
            dm.workout_count,
            bd.cholesterol_total,
            bd.cholesterol_ldl,
            bd.cholesterol_hdl,
            bd.triglycerides,
            bd.glucose
        FROM daily_metrics dm
        FULL OUTER JOIN biomarker_data bd ON dm.date = bd.date
        ORDER BY date
        """
        
        try:
            result = self.analytics_db.execute(query, (user_id,)).fetchall()
            
            if not result:
                return pd.DataFrame()
            
            # Get column names
            columns = [desc[0] for desc in self.analytics_db.description]
            
            # Create DataFrame
            df = pd.DataFrame(result, columns=columns)
            df['date'] = pd.to_datetime(df['date'])
            
            return df
            
        except Exception as e:
            logger.error(f"Failed to get correlation data: {e}")
            return pd.DataFrame()
    
    async def _get_trend_data(self, user_id: str, period: str) -> pd.DataFrame:
        """Get time series data for trend analysis"""
        
        # Similar to _get_correlation_data but focused on time series
        return await self._get_correlation_data(user_id, period)
    
    async def _calculate_pair_correlation(
        self,
        data_df: pd.DataFrame,
        metric1: str,
        metric2: str,
        period: str
    ) -> Optional[CorrelationResult]:
        """Calculate correlation between two specific metrics"""
        
        if metric1 not in data_df.columns or metric2 not in data_df.columns:
            return None
        
        # Get data for both metrics, removing NaN values
        paired_data = data_df[[metric1, metric2]].dropna()
        
        if len(paired_data) < 3:
            return None
        
        try:
            # Calculate Pearson correlation
            corr_coef, p_value = pearsonr(paired_data[metric1], paired_data[metric2])
            
            # Also calculate Spearman (rank) correlation for robustness
            spearman_corr, _ = spearmanr(paired_data[metric1], paired_data[metric2])
            
            return CorrelationResult(
                metric1=metric1,
                metric2=metric2,
                correlation_coefficient=float(corr_coef),
                p_value=float(p_value),
                sample_size=len(paired_data),
                time_range=period,
                confidence_interval=self._calculate_confidence_interval(corr_coef, len(paired_data)),
                interpretation=self._interpret_correlation(corr_coef, p_value)
            )
            
        except Exception as e:
            logger.error(f"Failed to calculate correlation between {metric1} and {metric2}: {e}")
            return None
    
    async def _find_correlations_for_metric(
        self,
        data_df: pd.DataFrame,
        target_metric: str,
        period: str,
        min_correlation: float
    ) -> List[CorrelationResult]:
        """Find all significant correlations for a target metric"""
        
        if target_metric not in data_df.columns:
            return []
        
        correlations = []
        numeric_cols = data_df.select_dtypes(include=[np.number]).columns
        
        for metric in numeric_cols:
            if metric != target_metric:
                correlation = await self._calculate_pair_correlation(
                    data_df, target_metric, metric, period
                )
                
                if (correlation and 
                    abs(correlation.correlation_coefficient) >= min_correlation and
                    correlation.p_value < 0.05):
                    correlations.append(correlation)
        
        # Sort by correlation strength
        correlations.sort(key=lambda x: abs(x.correlation_coefficient), reverse=True)
        
        return correlations[:10]  # Return top 10
    
    async def _find_top_correlations(
        self,
        data_df: pd.DataFrame,
        period: str,
        min_correlation: float
    ) -> List[CorrelationResult]:
        """Find top correlations across all metric pairs"""
        
        correlations = []
        numeric_cols = data_df.select_dtypes(include=[np.number]).columns
        
        # Calculate all pairwise correlations
        for i, metric1 in enumerate(numeric_cols):
            for metric2 in numeric_cols[i+1:]:
                correlation = await self._calculate_pair_correlation(
                    data_df, metric1, metric2, period
                )
                
                if (correlation and 
                    abs(correlation.correlation_coefficient) >= min_correlation and
                    correlation.p_value < 0.05):
                    correlations.append(correlation)
        
        # Sort by correlation strength and return top results
        correlations.sort(key=lambda x: abs(x.correlation_coefficient), reverse=True)
        
        return correlations[:15]  # Return top 15
    
    async def _analyze_metric_trend(
        self,
        data_df: pd.DataFrame,
        metric: str,
        period: str
    ) -> Optional[TrendAnalysis]:
        """Analyze trend for a specific metric"""
        
        if metric not in data_df.columns:
            return None
        
        # Get metric data with dates
        metric_data = data_df[['date', metric]].dropna()
        
        if len(metric_data) < 3:
            return None
        
        try:
            # Convert dates to ordinal for regression
            x = metric_data['date'].map(lambda d: d.toordinal()).values.reshape(-1, 1)
            y = metric_data[metric].values
            
            # Fit linear regression
            model = LinearRegression()
            model.fit(x, y)
            
            slope = model.coef_[0]
            r_squared = model.score(x, y)
            
            # Determine trend direction
            if slope > 0.01:
                trend_direction = "increasing"
            elif slope < -0.01:
                trend_direction = "decreasing"
            else:
                trend_direction = "stable"
            
            # Check for volatility
            residuals = y - model.predict(x)
            volatility = np.std(residuals)
            if volatility > np.std(y) * 0.5:
                trend_direction = "volatile"
            
            # Generate forecasts
            last_date_ordinal = metric_data['date'].iloc[-1].toordinal()
            forecast_7d = model.predict([[last_date_ordinal + 7]])[0]
            forecast_30d = model.predict([[last_date_ordinal + 30]])[0]
            
            # Statistical significance
            n = len(metric_data)
            t_stat = slope / (np.sqrt(np.sum(residuals**2) / (n-2)) / np.sqrt(np.sum((x - x.mean())**2)))
            significant = abs(t_stat) > 2  # Rough significance test
            
            return TrendAnalysis(
                metric=metric,
                trend_direction=trend_direction,
                slope=float(slope),
                r_squared=float(r_squared),
                forecast_7d=float(forecast_7d),
                forecast_30d=float(forecast_30d),
                significant=significant,
                interpretation=self._interpret_trend(trend_direction, slope, r_squared, significant)
            )
            
        except Exception as e:
            logger.error(f"Failed to analyze trend for {metric}: {e}")
            return None
    
    def _period_to_days(self, period: str) -> int:
        """Convert period string to number of days"""
        if period.endswith('d'):
            return int(period[:-1])
        elif period.endswith('y'):
            return int(period[:-1]) * 365
        else:
            return 90  # Default to 90 days
    
    def _calculate_confidence_interval(self, r: float, n: int) -> List[float]:
        """Calculate confidence interval for correlation coefficient"""
        
        if n < 3:
            return [r, r]
        
        # Fisher transformation
        z = 0.5 * np.log((1 + r) / (1 - r))
        se = 1 / np.sqrt(n - 3)
        
        # 95% confidence interval
        z_lower = z - 1.96 * se
        z_upper = z + 1.96 * se
        
        # Transform back
        r_lower = (np.exp(2 * z_lower) - 1) / (np.exp(2 * z_lower) + 1)
        r_upper = (np.exp(2 * z_upper) - 1) / (np.exp(2 * z_upper) + 1)
        
        return [float(r_lower), float(r_upper)]
    
    def _interpret_correlation(self, corr: float, p_value: float) -> str:
        """Provide interpretation of correlation result"""
        
        abs_corr = abs(corr)
        direction = "positive" if corr > 0 else "negative"
        
        if p_value >= 0.05:
            return f"No statistically significant correlation detected (p={p_value:.3f})"
        
        if abs_corr < 0.3:
            strength = "weak"
        elif abs_corr < 0.6:
            strength = "moderate"
        else:
            strength = "strong"
        
        return f"{strength.title()} {direction} correlation (r={corr:.3f}, p={p_value:.3f})"
    
    def _interpret_trend(self, direction: str, slope: float, r_squared: float, significant: bool) -> str:
        """Provide interpretation of trend analysis"""
        
        if not significant:
            return f"No significant trend detected (R²={r_squared:.3f})"
        
        quality = "strong" if r_squared > 0.7 else "moderate" if r_squared > 0.4 else "weak"
        
        if direction == "increasing":
            return f"{quality.title()} upward trend (slope={slope:.4f}, R²={r_squared:.3f})"
        elif direction == "decreasing":
            return f"{quality.title()} downward trend (slope={slope:.4f}, R²={r_squared:.3f})"
        elif direction == "volatile":
            return f"Volatile pattern with high variability (R²={r_squared:.3f})"
        else:
            return f"Stable pattern with minimal change (R²={r_squared:.3f})"
    
    async def update_daily_aggregations(self):
        """Update daily aggregation tables (called by background scheduler)"""
        
        try:
            logger.info("Updating daily aggregations...")
            
            # Update activity metrics
            activity_update_query = """
            INSERT INTO activity_metrics_daily 
            SELECT 
                DATE_TRUNC('day', start_time_utc) as date,
                'default' as user_id,
                SUM(steps) as total_steps,
                SUM(distance_m) as total_distance_m,
                SUM(calories_kcal) as total_calories,
                SUM(duration_s) / 60 as active_minutes,
                AVG(avg_hr_bpm) as avg_hr,
                COUNT(*) as workout_count
            FROM activities 
            WHERE start_time_utc >= CURRENT_DATE - INTERVAL 1 DAYS
            AND start_time_utc < CURRENT_DATE
            GROUP BY DATE_TRUNC('day', start_time_utc)
            ON CONFLICT (date, user_id) DO UPDATE SET
                total_steps = excluded.total_steps,
                total_distance_m = excluded.total_distance_m,
                total_calories = excluded.total_calories,
                active_minutes = excluded.active_minutes,
                avg_hr = excluded.avg_hr,
                workout_count = excluded.workout_count
            """
            
            self.analytics_db.execute(activity_update_query)
            self.analytics_db.commit()
            
            logger.info("Daily aggregations updated successfully")
            
        except Exception as e:
            logger.error(f"Failed to update daily aggregations: {e}")

# Service instance
analytics_service = HealthAnalyticsService()