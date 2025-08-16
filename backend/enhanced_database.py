"""
Enhanced Database Schema for Comprehensive Health Tracking
Supports biomarkers, activities, nutrition, user biometrics, and more
"""

import sqlite3
import json
import os
from datetime import datetime
from pathlib import Path

class EnhancedHealthDatabase:
    def __init__(self, db_path: str = "data/health_advisor.db"):
        self.db_path = db_path
        os.makedirs("data", exist_ok=True)
        self.init_enhanced_schema()
    
    def init_enhanced_schema(self):
        """Initialize enhanced database schema for comprehensive health tracking"""
        conn = sqlite3.connect(self.db_path)
        
        # Check if enhanced tables exist
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
        existing_tables = [row[0] for row in cursor.fetchall()]
        
        # Enhanced biomarkers table with reference ranges
        if "biomarkers_enhanced" not in existing_tables:
            conn.execute("""
                CREATE TABLE biomarkers_enhanced (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    value REAL NOT NULL,
                    unit TEXT,
                    date TEXT NOT NULL,
                    source TEXT,
                    report_id TEXT,
                    normal_range_min REAL,
                    normal_range_max REAL,
                    critical_low REAL,
                    critical_high REAL,
                    category TEXT,  -- e.g., 'lipid_panel', 'diabetes', 'thyroid'
                    notes TEXT,
                    raw_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        # User biometrics and profile
        if "user_biometrics" not in existing_tables:
            conn.execute("""
                CREATE TABLE user_biometrics (
                    id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    height_cm REAL,
                    weight_kg REAL,
                    body_fat_percentage REAL,
                    muscle_mass_kg REAL,
                    bone_mass_kg REAL,
                    visceral_fat_level INTEGER,
                    bmr_calories INTEGER,
                    age INTEGER,
                    gender TEXT,
                    activity_level TEXT,  -- sedentary, lightly_active, moderately_active, very_active
                    source TEXT,  -- manual, scale, garmin
                    raw_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        # Enhanced activities with heart rate zones
        if "activities_enhanced" not in existing_tables:
            conn.execute("""
                CREATE TABLE activities_enhanced (
                    id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    start_time TEXT,
                    end_time TEXT,
                    activity_type TEXT NOT NULL,
                    activity_name TEXT,
                    duration_s INTEGER,
                    distance_m REAL,
                    calories_burned INTEGER,
                    avg_hr INTEGER,
                    max_hr INTEGER,
                    min_hr INTEGER,
                    hr_zone_1_time INTEGER,  -- seconds in each zone
                    hr_zone_2_time INTEGER,
                    hr_zone_3_time INTEGER,
                    hr_zone_4_time INTEGER,
                    hr_zone_5_time INTEGER,
                    avg_pace_per_km REAL,
                    max_pace_per_km REAL,
                    elevation_gain_m REAL,
                    elevation_loss_m REAL,
                    avg_power_watts INTEGER,
                    max_power_watts INTEGER,
                    training_effect_aerobic REAL,
                    training_effect_anaerobic REAL,
                    steps INTEGER,
                    cadence_avg INTEGER,
                    temperature_avg REAL,
                    stress_score INTEGER,
                    perceived_exertion INTEGER,  -- 1-10 scale
                    notes TEXT,
                    weather_conditions TEXT,
                    equipment_used TEXT,
                    raw_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        # Nutrition and food logging
        if "nutrition_foods" not in existing_tables:
            conn.execute("""
                CREATE TABLE nutrition_foods (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    brand TEXT,
                    serving_size REAL,
                    serving_unit TEXT,
                    calories_per_serving REAL,
                    protein_g REAL,
                    carbs_g REAL,
                    fat_g REAL,
                    fiber_g REAL,
                    sugar_g REAL,
                    sodium_mg REAL,
                    cholesterol_mg REAL,
                    vitamin_c_mg REAL,
                    calcium_mg REAL,
                    iron_mg REAL,
                    barcode TEXT,
                    category TEXT,
                    source TEXT,  -- manual, api, database
                    api_id TEXT,
                    raw_nutrition_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        if "food_logs" not in existing_tables:
            conn.execute("""
                CREATE TABLE food_logs (
                    id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    meal_type TEXT NOT NULL,  -- breakfast, lunch, dinner, snack
                    food_id TEXT,
                    food_name TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    unit TEXT,
                    calories REAL,
                    protein_g REAL,
                    carbs_g REAL,
                    fat_g REAL,
                    fiber_g REAL,
                    notes TEXT,
                    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (food_id) REFERENCES nutrition_foods (id)
                )
            """)
        
        # Daily nutrition summary
        if "daily_nutrition_summary" not in existing_tables:
            conn.execute("""
                CREATE TABLE daily_nutrition_summary (
                    id TEXT PRIMARY KEY,
                    date TEXT NOT NULL UNIQUE,
                    total_calories REAL,
                    total_protein_g REAL,
                    total_carbs_g REAL,
                    total_fat_g REAL,
                    total_fiber_g REAL,
                    calories_burned_activities INTEGER,
                    bmr_calories INTEGER,
                    tdee_calories INTEGER,
                    net_calories INTEGER,  -- calories_in - calories_out
                    water_intake_ml INTEGER,
                    meal_count INTEGER,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        # Sleep and recovery metrics
        if "sleep_enhanced" not in existing_tables:
            conn.execute("""
                CREATE TABLE sleep_enhanced (
                    id TEXT PRIMARY KEY,
                    date TEXT NOT NULL,
                    bedtime TEXT,
                    wake_time TEXT,
                    sleep_duration_s INTEGER,
                    deep_sleep_s INTEGER,
                    light_sleep_s INTEGER,
                    rem_sleep_s INTEGER,
                    awake_time_s INTEGER,
                    sleep_efficiency_percent REAL,
                    sleep_score INTEGER,
                    restlessness_level INTEGER,
                    stress_during_sleep INTEGER,
                    hrv_during_sleep REAL,
                    resting_hr INTEGER,
                    body_battery_level INTEGER,
                    recovery_score INTEGER,
                    sleep_quality_rating INTEGER,  -- 1-5 user rating
                    notes TEXT,
                    raw_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        # Health goals and targets
        if "health_goals" not in existing_tables:
            conn.execute("""
                CREATE TABLE health_goals (
                    id TEXT PRIMARY KEY,
                    goal_type TEXT NOT NULL,  -- weight_loss, fitness, biomarker, nutrition
                    target_metric TEXT NOT NULL,  -- e.g., 'weight_kg', 'cholesterol_total', 'daily_steps'
                    current_value REAL,
                    target_value REAL,
                    target_date TEXT,
                    start_date TEXT,
                    status TEXT,  -- active, achieved, paused, cancelled
                    priority INTEGER,  -- 1-5
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        # Reference ranges for biomarkers
        self._insert_biomarker_references(conn)
        
        conn.commit()
        conn.close()
        print("Enhanced database schema initialized successfully")
    
    def _insert_biomarker_references(self, conn):
        """Insert standard reference ranges for common biomarkers"""
        reference_ranges = [
            # Lipid Panel
            ("Total Cholesterol", "mg/dL", 0, 200, 200, 300, "lipid_panel"),
            ("LDL Cholesterol", "mg/dL", 0, 100, 160, 250, "lipid_panel"),
            ("HDL Cholesterol", "mg/dL", 40, 999, 0, 35, "lipid_panel"),
            ("Triglycerides", "mg/dL", 0, 150, 200, 500, "lipid_panel"),
            
            # Diabetes Panel
            ("HbA1c", "%", 4.0, 5.7, 6.5, 15.0, "diabetes"),
            ("Glucose (Fasting)", "mg/dL", 70, 100, 126, 400, "diabetes"),
            ("Glucose (Random)", "mg/dL", 70, 140, 200, 600, "diabetes"),
            
            # Thyroid Panel
            ("TSH", "mIU/L", 0.4, 4.0, 10.0, 50.0, "thyroid"),
            ("T3", "ng/dL", 80, 200, 250, 500, "thyroid"),
            ("T4", "mcg/dL", 5.0, 12.0, 15.0, 25.0, "thyroid"),
            
            # Liver Function
            ("ALT", "U/L", 7, 45, 55, 200, "liver"),
            ("AST", "U/L", 8, 40, 50, 200, "liver"),
            ("Bilirubin (Total)", "mg/dL", 0.2, 1.2, 3.0, 10.0, "liver"),
            
            # Kidney Function
            ("Creatinine", "mg/dL", 0.6, 1.2, 2.0, 10.0, "kidney"),
            ("BUN", "mg/dL", 7, 20, 30, 100, "kidney"),
            ("eGFR", "mL/min/1.73m²", 60, 999, 30, 59, "kidney"),
            
            # Complete Blood Count
            ("Hemoglobin", "g/dL", 12.0, 16.0, 8.0, 20.0, "blood"),
            ("Hematocrit", "%", 36, 46, 20, 60, "blood"),
            ("WBC", "K/uL", 4.0, 11.0, 15.0, 50.0, "blood"),
            ("Platelets", "K/uL", 150, 450, 100, 1000, "blood"),
            
            # Vitamins and Minerals
            ("Vitamin D", "ng/mL", 30, 100, 20, 150, "vitamins"),
            ("Vitamin B12", "pg/mL", 200, 900, 100, 2000, "vitamins"),
            ("Iron", "mcg/dL", 60, 170, 200, 500, "minerals"),
            ("Ferritin", "ng/mL", 15, 200, 300, 1000, "minerals")
        ]
        
        # Check if reference ranges already exist
        existing = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='biomarker_references'").fetchone()[0]
        if existing == 0:
            conn.execute("""
                CREATE TABLE biomarker_references (
                    biomarker_name TEXT PRIMARY KEY,
                    unit TEXT,
                    normal_min REAL,
                    normal_max REAL,
                    warning_high REAL,
                    critical_high REAL,
                    category TEXT
                )
            """)
            
            for name, unit, n_min, n_max, w_high, c_high, category in reference_ranges:
                conn.execute("""
                    INSERT OR REPLACE INTO biomarker_references 
                    (biomarker_name, unit, normal_min, normal_max, warning_high, critical_high, category)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (name, unit, n_min, n_max, w_high, c_high, category))

# Global instance
enhanced_db = EnhancedHealthDatabase()