# Frontend Component Architecture

## Technology Stack
- **Framework**: React 18 + Vite
- **State Management**: Zustand (lightweight, simple stores)
- **Styling**: Tailwind CSS + Headless UI
- **Charts**: Recharts (lightweight, responsive)
- **Icons**: Heroicons
- **HTTP Client**: Axios with interceptors
- **Routing**: React Router v6

## Component Tree Structure

```
App
├── Layout
│   ├── Sidebar
│   │   ├── NavigationMenu
│   │   ├── UserProfile
│   │   └── SyncStatus
│   ├── Header
│   │   ├── ThemeToggle
│   │   ├── NotificationBell
│   │   └── SettingsDropdown
│   └── MainContent
│       └── [Route Components]
├── Pages
│   ├── Dashboard (/)
│   │   ├── HealthScoreRing
│   │   ├── FocusMetricsGrid
│   │   ├── AtGlanceGrid
│   │   ├── AlertsPanel
│   │   └── RecentActivitiesTimeline
│   ├── AIInsights (/insights)
│   │   ├── ChatInterface
│   │   ├── InsightsGrid
│   │   ├── CorrelationHeatmap
│   │   └── PredictiveTrends
│   ├── ActivityTracking (/activity)
│   │   ├── ActivityList
│   │   ├── ActivityDetail
│   │   ├── LiveWorkout
│   │   └── PerformanceCharts
│   ├── HealthRecords (/records)
│   │   ├── PDFUpload
│   │   ├── BiomarkerTimeline
│   │   ├── LabResultsList
│   │   └── FamilyProfiles
│   └── ProfileSettings (/profile)
│       ├── PersonalInfo
│       ├── GoalsSetting
│       ├── DeviceSync
│       └── PrivacyControls
├── Shared Components
│   ├── UI Kit
│   │   ├── Button
│   │   ├── Input
│   │   ├── Card
│   │   ├── Modal
│   │   ├── Toast
│   │   ├── LoadingSpinner
│   │   └── ProgressBar
│   ├── Charts
│   │   ├── HealthScoreRing
│   │   ├── TrendLine
│   │   ├── BarChart
│   │   ├── HeatmapChart
│   │   └── SparklineChart
│   ├── Data Widgets
│   │   ├── MetricCard
│   │   ├── GoalProgress
│   │   ├── HealthAlert
│   │   └── ActivitySummary
│   └── Forms
│       ├── BiomarkerForm
│       ├── GoalForm
│       ├── ProfileForm
│       └── UploadForm
└── Utilities
    ├── API Client
    ├── Date/Time Utils
    ├── Unit Conversions
    ├── Health Calculations
    └── Chart Helpers
```

## State Management Architecture

### Store Structure (Zustand)
```typescript
// stores/index.ts
export interface AppState {
  // User & Profile
  user: UserProfile | null
  settings: AppSettings
  
  // Health Data
  dashboard: DashboardData
  activities: Activity[]
  biomarkers: Biomarker[]
  insights: Insight[]
  goals: Goal[]
  
  // UI State
  theme: 'light' | 'dark'
  sidebarOpen: boolean
  notifications: Notification[]
  loading: { [key: string]: boolean }
  
  // Actions
  actions: {
    // Data fetching
    fetchDashboard: () => Promise<void>
    fetchActivities: (filters?) => Promise<void>
    syncGarminData: (mode: 'full' | 'incremental') => Promise<void>
    
    // User interactions
    setTheme: (theme: string) => void
    addGoal: (goal: Goal) => Promise<void>
    uploadPDF: (file: File) => Promise<void>
    
    // UI actions
    showNotification: (message: string, type: string) => void
    setLoading: (key: string, loading: boolean) => void
  }
}
```

## Component Design Patterns

### 1. Container/Presentation Pattern
```typescript
// Container handles data fetching and state
const DashboardContainer: React.FC = () => {
  const { dashboard, fetchDashboard, loading } = useStore()
  
  useEffect(() => {
    fetchDashboard()
  }, [])
  
  if (loading.dashboard) return <LoadingSpinner />
  
  return <DashboardView data={dashboard} />
}

// Presentation component handles UI rendering
const DashboardView: React.FC<{data: DashboardData}> = ({ data }) => {
  return (
    <div className="grid grid-cols-12 gap-6">
      <HealthScoreRing score={data.healthScore} />
      <FocusMetricsGrid metrics={data.focusMetrics} />
      {/* ... */}
    </div>
  )
}
```

### 2. Compound Components for Complex UI
```typescript
// Usage
<MetricCard>
  <MetricCard.Header>
    <MetricCard.Title>Heart Rate</MetricCard.Title>
    <MetricCard.Action>View Details</MetricCard.Action>
  </MetricCard.Header>
  <MetricCard.Body>
    <MetricCard.Value>72 BPM</MetricCard.Value>
    <MetricCard.Trend direction="up" value={2.3} />
  </MetricCard.Body>
  <MetricCard.Footer>
    <MetricCard.LastUpdated>2 hours ago</MetricCard.LastUpdated>
  </MetricCard.Footer>
</MetricCard>
```

### 3. Hook-based Data Management
```typescript
// Custom hooks for data operations
export const useHealthData = (timeRange: string) => {
  const { activities, biomarkers, fetchData } = useStore()
  
  const healthScore = useMemo(() => 
    calculateHealthScore(activities, biomarkers), 
    [activities, biomarkers]
  )
  
  const trends = useMemo(() => 
    calculateTrends(activities, timeRange), 
    [activities, timeRange]
  )
  
  return { healthScore, trends, refresh: fetchData }
}
```

## Responsive Design Strategy

### Breakpoint System
- **Mobile**: 0-640px (sm)
- **Tablet**: 641-1024px (md)
- **Desktop**: 1025px+ (lg/xl)

### Layout Adaptations
```typescript
// Dashboard grid adapts based on screen size
<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
  <div className="col-span-1 md:col-span-2"> {/* Health Score */}
  <div className="col-span-1"> {/* Focus Metrics */}
  <div className="col-span-1 md:col-span-2 lg:col-span-3"> {/* Activities */}
</div>
```

## Performance Optimization

### 1. Code Splitting
```typescript
// Route-based splitting
const Dashboard = lazy(() => import('./pages/Dashboard'))
const AIInsights = lazy(() => import('./pages/AIInsights'))

// Component-based splitting for heavy charts
const CorrelationHeatmap = lazy(() => import('./components/CorrelationHeatmap'))
```

### 2. Data Virtualization
```typescript
// For large lists (biomarker timeline, activity history)
import { FixedSizeList as List } from 'react-window'

const BiomarkerTimeline = ({ data }) => (
  <List
    height={600}
    itemCount={data.length}
    itemSize={80}
    itemData={data}
  >
    {BiomarkerRow}
  </List>
)
```

### 3. Optimistic Updates
```typescript
const useGoals = () => {
  const { goals, updateGoal } = useStore()
  
  const updateGoalOptimistic = async (goalId: string, updates: Partial<Goal>) => {
    // Update UI immediately
    updateGoal(goalId, updates)
    
    try {
      // Sync with backend
      await api.updateGoal(goalId, updates)
    } catch (error) {
      // Revert on error
      revertGoalUpdate(goalId)
      showErrorNotification('Failed to update goal')
    }
  }
  
  return { goals, updateGoal: updateGoalOptimistic }
}
```

## Accessibility Features

### 1. Keyboard Navigation
- Tab order management
- Skip links for main content
- Arrow key navigation in grids

### 2. Screen Reader Support
```typescript
<MetricCard>
  <div 
    role="img" 
    aria-label={`Health score: ${score} out of 100, ${interpretation}`}
  >
    <HealthScoreRing score={score} />
  </div>
  <div aria-live="polite">{alertMessage}</div>
</MetricCard>
```

### 3. Color Accessibility
```css
/* High contrast mode support */
@media (prefers-contrast: high) {
  .metric-card {
    @apply border-2 border-gray-900 bg-white text-black;
  }
}

/* Reduced motion support */
@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

## Error Handling & Loading States

### 1. Error Boundaries
```typescript
class ChartErrorBoundary extends React.Component {
  state = { hasError: false, error: null }
  
  static getDerivedStateFromError(error) {
    return { hasError: true, error }
  }
  
  render() {
    if (this.state.hasError) {
      return (
        <div className="p-4 bg-red-50 rounded-lg">
          <p>Chart failed to load. <button>Retry</button></p>
        </div>
      )
    }
    
    return this.props.children
  }
}
```

### 2. Progressive Loading
```typescript
const Dashboard = () => {
  const { dashboard, loading } = useStore()
  
  return (
    <div className="space-y-6">
      {/* Always show skeleton for consistent layout */}
      {loading.healthScore ? (
        <HealthScoreRingSkeleton />
      ) : (
        <HealthScoreRing score={dashboard.healthScore} />
      )}
      
      {/* Show partial data while other parts load */}
      <FocusMetricsGrid 
        metrics={dashboard.focusMetrics} 
        loading={loading.metrics}
      />
    </div>
  )
}
```

## Testing Strategy

### 1. Component Tests (Jest + React Testing Library)
```typescript
test('MetricCard displays trend correctly', () => {
  render(
    <MetricCard>
      <MetricCard.Trend direction="up" value={2.3} />
    </MetricCard>
  )
  
  expect(screen.getByRole('img')).toHaveAccessibleName(/trending up/i)
  expect(screen.getByText('2.3%')).toBeInTheDocument()
})
```

### 2. Integration Tests (Cypress)
```typescript
describe('Dashboard Flow', () => {
  it('loads dashboard data and shows health score', () => {
    cy.visit('/')
    cy.get('[data-cy=health-score-ring]').should('be.visible')
    cy.get('[data-cy=health-score-value]').should('contain', /\d+/)
  })
})
```