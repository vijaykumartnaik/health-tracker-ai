# ASCII Wireframes - Local Health Advisor

## 1. UNIFIED HEALTH DASHBOARD (Home)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 🏠 Local Health Advisor                    🌙 🔔[3] ⚙️  John Smith ▼       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────┐  ┌─── FOCUS METRICS (Today) ──────────────────────┐  │
│  │   HEALTH SCORE    │  │  Steps    HR Avg   Sleep    Active Min         │  │
│  │                   │  │  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐             │  │
│  │       78          │  │  │8.5K │  │ 68  │  │ 7.2 │  │ 45  │             │  │
│  │    ████████░░     │  │  │ ↗️ +5│  │ ↘️ -2│  │ ↗️ +8│  │ ↗️ +12│         │  │
│  │                   │  │  │10K  │  │BPM  │  │ hrs │  │ min │             │  │
│  │  Good Progress    │  │  └─────┘  └─────┘  └─────┘  └─────┘             │  │
│  │  ■ Fitness: 85    │  └────────────────────────────────────────────────┘  │
│  │  ■ Sleep: 72      │                                                      │
│  │  ■ Labs: 68       │  ┌─── AT-A-GLANCE GRID ────────────────────────────┐  │
│  │  ■ Nutrition: 80  │  │ Calories   Weight    BP       Cholesterol        │  │
│  └───────────────────┘  │ 2,240 kcal  78.2kg  118/76   LDL: 142 ⚠️        │  │
│                         │                                                   │  │
│  ┌─── AI HEALTH ALERTS ─────────────────┐  Distance   RHR      HRV      │  │
│  │ ⚠️  LDL cholesterol trending up      │  │ 6.8 km     62 BPM   45 ms    │  │
│  │     Consider dietary changes         │  └────────────────────────────────┘  │
│  │                                      │                                     │
│  │ 💡 Sleep quality improved 8% this    │  ┌─── RECENT ACTIVITIES ──────────┐  │
│  │    week. Keep up bedtime routine!    │  │ Today    Morning Run    🏃       │  │
│  │                                      │  │          5.2km • 28:45 • HR:156 │  │
│  │ 📈 Activity streak: 12 days          │  │                                 │  │
│  └──────────────────────────────────────┘  │ Yesterday Cycling      🚴       │  │
│                                             │          12.4km • 35:20        │  │
│                                             │                                 │  │
│                                             │ 2 days ago Strength     💪      │  │
│                                             │           45min • Upper Body   │  │
│                                             └─────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 2. AI INSIGHTS & ANALYSIS

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 🤖 AI Health Insights                                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─── CHAT WITH HEALTH ADVISOR ─────────────────────────────────────────────┐ │
│  │ 💬 Ask me about your health data...                            [Send] │ │
│  │ ┌─────────────────────────────────────────────────────────────────────┐ │ │
│  │ │ You: How has my sleep affected my blood pressure?            │ │
│  │ │                                                               │ │ │
│  │ │ 🤖 AI: Based on your last 30 days of data, I notice an       │ │ │
│  │ │ interesting correlation. Your blood pressure tends to be     │ │ │
│  │ │ 5-8 points higher on days following poor sleep (<6hrs).      │ │ │
│  │ │                                                               │ │ │
│  │ │ [Sleep vs BP Chart] [Correlation: r=0.65] [Confidence: 84%]  │ │ │
│  │ │                                                               │ │ │
│  │ │ Recommendations:                                              │ │ │
│  │ │ • Target 7-8 hours sleep on weeknights                       │ │ │
│  │ │ • Consider sleep hygiene improvements                         │ │ │
│  │ │ • Monitor BP on days after poor sleep                        │ │ │
│  │ └─────────────────────────────────────────────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── TODAY'S INSIGHTS ──────────────┐ ┌─── CORRELATION HEATMAP ──────────┐ │
│  │                                   │ │        Steps  HR  Sleep  BP     │ │
│  │ 🎯 GOAL PROGRESS                  │ │ Steps    1.0  0.3  0.4   -0.1   │ │
│  │ Daily steps: 8,500/10,000 (85%)   │ │ HR       0.3  1.0 -0.2    0.6   │ │
│  │ On track for weekly goal!         │ │ Sleep    0.4 -0.2  1.0   -0.5   │ │
│  │                                   │ │ BP      -0.1  0.6 -0.5    1.0   │ │
│  │ 📈 TREND ANALYSIS                 │ │                                  │ │
│  │ Resting HR decreasing (-2.3%)     │ │ 🔴 Strong  🟡 Moderate  ⚪ Weak │ │
│  │ Indicates improving fitness       │ └──────────────────────────────────┘ │
│  │                                   │                                     │
│  │ ⚠️  RISK ASSESSMENT               │ ┌─── PREDICTIVE TRENDS ────────────┐ │
│  │ Cholesterol trend concerning      │ │                                   │ │
│  │ Consider lab recheck in 3 months  │ │    LDL Cholesterol Forecast       │ │
│  │                                   │ │ 160 ┃                             │ │
│  │ 💡 PERSONALIZED TIPS              │ │ 150 ┃    ╱╲                      │ │
│  │ • Best workout time: 7-9 AM       │ │ 140 ┃  ╱    ╲ ┅┅┅┅┅┅┅ Predicted  │ │
│  │ • Sleep quality peaks after yoga  │ │ 130 ┃╱        ╲                 │ │
│  │ • Heart rate recovery improving   │ │     ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ │ │
│  └───────────────────────────────────┘ │     Jan  Feb  Mar  Apr  May Jun  │ │
│                                        │ 68% confidence • Decreasing trend │ │
│                                        └───────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 3. ACTIVITY & FITNESS TRACKING

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 🏃 Activity & Fitness                               📊 Weekly  📈 Trends   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─── TODAY'S ACTIVITY ─────────────────────────────────────────────────────┐ │
│  │ 🏃 Morning Run - COMPLETED                                   [Details] │ │
│  │ ┌─────────────┬─────────────┬─────────────┬─────────────┬─────────────┐ │ │
│  │ │    TIME     │   DISTANCE  │  AVG PACE   │   AVG HR    │   CALORIES  │ │ │
│  │ │   28:45     │    5.2 km   │   5:32/km   │   156 BPM   │    312 kcal │ │ │
│  │ └─────────────┴─────────────┴─────────────┴─────────────┴─────────────┘ │ │
│  │                                                                         │ │
│  │ HR ZONES: Zone1: 2min  Zone2: 8min  Zone3: 15min  Zone4: 3min         │ │
│  │ ████▓▓▓▓░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── ROUTE MAP ─────────────────────┐ ┌─── PERFORMANCE METRICS ──────────┐ │
│  │                                   │ │                                   │ │
│  │     🗺️ Interactive Route Map       │ │  Pace Analysis                   │ │
│  │                                   │ │  ┌─────────────────────────────┐  │ │
│  │      • ─ ─ ─ • ─ ─ ─ •           │ │  │ 6:00                        │  │ │
│  │     ╱           ╲                 │ │  │ 5:30  ┃    ╱╲               │  │ │
│  │    ╱             ╲                │ │  │ 5:00  ┃ ╱╱    ╲╲             │  │ │
│  │   •       🏃       •              │ │  │ 4:30  ╱╱        ╲╲           │  │ │
│  │    ╲             ╱                │ │  │       ┗━━━━━━━━━━━━━━━━━━━━━  │  │ │
│  │     ╲           ╱                 │ │  │       0   1   2   3   4   5  │  │ │
│  │      • ─ ─ ─ •  START/FINISH      │ │  │                   km        │  │ │
│  │                                   │ │  └─────────────────────────────┘  │ │
│  │ Elevation: ↗️ 45m gain             │ │                                   │ │
│  │ Surface: 60% asphalt, 40% trail   │ │  Heart Rate Zones                │ │
│  └───────────────────────────────────┘ │  🔵 Zone 1 (7%)   🟢 Zone 2 (28%) │ │
│                                        │  🟡 Zone 3 (52%)  🔴 Zone 4 (13%) │ │
│                                        └───────────────────────────────────┘ │
│                                                                             │
│  ┌─── RECENT ACTIVITIES ─────────────────────────────────────────────────────┐ │
│  │ Date       Type        Duration    Distance    Avg HR    Calories      │ │
│  │ ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ │ │
│  │ Today      🏃 Running    28:45      5.2 km      156       312         │ │
│  │ Yesterday  🚴 Cycling    35:20     12.4 km      142       425         │ │
│  │ Jan 13     💪 Strength   45:00        -         128       280         │ │
│  │ Jan 12     🏃 Running    32:15      5.8 km      159       340         │ │
│  │ Jan 11     🧘 Yoga       25:00        -         105       150         │ │
│  │                                                                         │ │
│  │ ← Previous Week                                          Next Week →  │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── WEEKLY SUMMARY ─────────────────────────────────────────────────────────┐ │
│  │ Activities: 6  │  Total Time: 4h 20m  │  Distance: 38.2 km  │  Cal: 1,840 │ │
│  │ Goal Progress: ████████░░ 78% of weekly goal (5 hours)                   │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 4. HEALTH RECORDS & LAB RESULTS

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 🔬 Health Records & Lab Results                        📤 Upload  📊 Trends │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─── QUICK UPLOAD ────────────────────────────────────────────────────────┐  │
│  │ 📄 Drag & drop lab reports or  [Browse Files]  [📷 Take Photo]         │  │
│  │ Supported: PDF, JPG, PNG • Auto-extraction of biomarkers               │  │
│  └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌─── BIOMARKER TIMELINE ─────────────────────────────────────────────────────┐ │
│  │ Cholesterol Panel ▼                              Last update: Jan 15    │ │
│  │                                                                         │ │
│  │  Total Cholesterol                          LDL Cholesterol             │ │
│  │  220 ┃                                      145 ┃                       │ │
│  │  200 ┃     ●                                130 ┃     ●                 │ │
│  │  180 ┃ ●─────● ← Target                     110 ┃ ●─────● ← Target      │ │
│  │  160 ┃                                      90  ┃                       │ │
│  │      ┗━━━━━━━━━━━━━━━━━━━━━━━                      ┗━━━━━━━━━━━━━━━━━━━━━━  │ │
│  │      Oct  Nov  Dec  Jan                         Oct  Nov  Dec  Jan     │ │
│  │                                                                         │ │
│  │  HDL Cholesterol                            Triglycerides               │ │
│  │  50  ┃                                      200 ┃                       │ │
│  │  45  ┃     ●───● ← Good!                    150 ┃   ●                   │ │
│  │  40  ┃ ●                                    100 ┃     ●─── ● ← Target   │ │
│  │  35  ┃                                      50  ┃                       │ │
│  │      ┗━━━━━━━━━━━━━━━━━━━━━━━                      ┗━━━━━━━━━━━━━━━━━━━━━━  │ │
│  │      Oct  Nov  Dec  Jan                         Oct  Nov  Dec  Jan     │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── RECENT RESULTS ──────────────────┐ ┌─── ALERTS & RECOMMENDATIONS ───┐ │
│  │ 📋 Comprehensive Metabolic Panel    │ │                                  │ │
│  │ Date: Jan 15, 2024                  │ │ ⚠️  LDL Cholesterol: 145 mg/dL   │ │
│  │ Source: Quest Diagnostics           │ │    Above target (<100)           │ │
│  │                                     │ │                                  │ │
│  │ Glucose:      95 mg/dL  ✅ Normal   │ │ 💡 Consider:                     │ │
│  │ HbA1c:       5.4%       ✅ Good     │ │    • Increase fiber intake       │ │
│  │ Creatinine:  1.0 mg/dL  ✅ Normal   │ │    • Reduce saturated fats       │ │
│  │ BUN:         18 mg/dL   ✅ Normal   │ │    • Add cardio exercise         │ │
│  │ TSH:         2.1 mIU/L  ✅ Normal   │ │                                  │ │
│  │                                     │ │ 📅 Next recommended test:        │ │
│  │ 🔍 [View Full Report]               │ │    Lipid panel in 3 months      │ │
│  └─────────────────────────────────────┘ └──────────────────────────────────┘ │
│                                                                             │
│  ┌─── BIOMARKER LIBRARY ──────────────────────────────────────────────────────┐ │
│  │ Search biomarkers...  🔍                                    [+ Add New] │ │
│  │                                                                         │ │
│  │ Name                 Latest Value        Reference Range    Trend       │ │
│  │ ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ │ │
│  │ Total Cholesterol    220 mg/dL           <200                ↗️         │ │
│  │ LDL Cholesterol      145 mg/dL           <100                ↗️         │ │
│  │ HDL Cholesterol      45 mg/dL            >40                 →         │ │
│  │ Triglycerides        132 mg/dL           <150                ↘️         │ │
│  │ Glucose (Fasting)    95 mg/dL            70-100              →         │ │
│  │ HbA1c               5.4%                 <5.7                →         │ │
│  │ TSH                 2.1 mIU/L            0.4-4.0             →         │ │
│  │                                                                         │ │
│  │ Showing 7 of 23 biomarkers                              [View All →]   │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 5. PROFILE & SETTINGS

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ ⚙️  Profile & Settings                                    👤 John Smith     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─── PERSONAL INFORMATION ───────────────────────────────────────────────────┐ │
│  │ Full Name:     [John Smith                              ]               │ │
│  │ Email:         [john.smith@email.com                    ]               │ │
│  │ Date of Birth: [01/15/1988                              ] Age: 35       │ │
│  │ Gender:        [Male ▼]                                                 │ │
│  │ Height:        [180        ] cm    Weight: [78.2       ] kg             │ │
│  │ Activity Level: [Moderately Active ▼]                                   │ │
│  │                                                                         │ │
│  │ Medical Conditions: [+ Add]                                             │ │
│  │ • High cholesterol (diagnosed 2023)                              [×]   │ │
│  │                                                                         │ │
│  │ Current Medications: [+ Add]                                            │ │
│  │ • Multivitamin (daily)                                           [×]   │ │
│  │                                                                         │ │
│  │                                            [Save Changes]              │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── HEALTH GOALS ────────────────────────────────────────────────────────────┐ │
│  │ Primary Goals:                                           [+ Add Goal]   │ │
│  │                                                                         │ │
│  │ 🎯 Daily Steps                        [Edit] [Pause] [Delete]          │ │
│  │    Target: 10,000 steps/day                                            │ │
│  │    Progress: ████████░░ 8,500 (85%)                                    │ │
│  │    Started: Dec 1, 2023 • Status: On Track                             │ │
│  │                                                                         │ │
│  │ 🎯 Cholesterol Reduction              [Edit] [Pause] [Delete]          │ │
│  │    Target: <200 mg/dL total cholesterol                                │ │
│  │    Current: 220 mg/dL (Target by June 2024)                            │ │
│  │    Started: Jan 1, 2024 • Status: Needs Attention                      │ │
│  │                                                                         │ │
│  │ 🎯 Weekly Exercise Hours              [Edit] [Pause] [Delete]          │ │
│  │    Target: 5 hours/week                                                │ │
│  │    Progress: ████████░░ 4.3 hours (86%)                                │ │
│  │    Started: Jan 1, 2024 • Status: On Track                             │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── DEVICE SYNC & DATA ─────────────────────────────────────────────────────┐ │
│  │ Garmin Connect Integration                              ✅ Connected    │ │
│  │ Last Sync: 2 hours ago                                 [Sync Now]      │ │
│  │ • Activities: 847 records                                               │ │
│  │ • Sleep: 365 records                                                    │ │
│  │ • Health Metrics: 1,203 records                                        │ │
│  │                                                                         │ │
│  │ ⚙️ Sync Settings:                                                       │ │
│  │ ☑️ Auto-sync every 4 hours           ☑️ Sync in background              │ │
│  │ ☑️ Include detailed activity data    ☐ Sync historical data (>1 year) │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── PRIVACY & SECURITY ─────────────────────────────────────────────────────┐ │
│  │ Data Processing:                                                        │ │
│  │ ● Local-only (Default)              ○ Allow external API calls         │ │
│  │                                                                         │ │
│  │ AI Processing:                                                          │ │
│  │ Model: llama3.2:3b-instruct-q4_K_M                     [Change]        │ │
│  │ Confidence Threshold: [▓▓▓▓▓░░░░░] 70%                                 │ │
│  │                                                                         │ │
│  │ Data Retention:                                                         │ │
│  │ Keep data for: [3 years ▼]          Auto-delete old records: ☐        │ │
│  │                                                                         │ │
│  │ Export Data: [Export JSON] [Export CSV] [Generate Report]              │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌─── DISPLAY PREFERENCES ─────────────────────────────────────────────────────┐ │
│  │ Theme: ● Dark  ○ Light  ○ Auto                                          │ │
│  │ Units: ● Metric  ○ Imperial                                             │ │
│  │ Date Format: [MM/DD/YYYY ▼]                                             │ │
│  │ Language: [English ▼]                                                   │ │
│  │                                                                         │ │
│  │ Notifications:                                                          │ │
│  │ ☑️ Goal reminders        ☑️ Health alerts      ☐ Daily summaries       │ │
│  │ ☑️ Sync notifications    ☐ Weekly reports      ☐ Achievement badges    │ │
│  └─────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Navigation Flow Between Screens

```
Home Dashboard ←→ AI Insights ←→ Activity Tracking ←→ Health Records ←→ Settings
      ↑                                                                    ↓
      └─────────────── Quick access from all screens ─────────────────────┘

Global UI Elements:
• Sidebar navigation (collapsible)
• Search bar (health data, insights, activities)
• Notification bell (sync status, alerts, reminders)
• User profile dropdown
• Theme toggle (dark/light)
• Sync status indicator
```