import { lazy, Suspense } from 'react'
import { Loader2 } from 'lucide-react'
import { Sidebar } from '@/components/layout/sidebar'
import { TopStatusBar } from '@/components/layout/top-status-bar'
import { StatusBanner } from '@/components/feedback/status-banner'
import { MissionPage } from '@/pages/mission-page'
import { useUiStore } from '@/store/ui-store'
import { AuthScreen } from '@/features/auth/auth-screen'
import { useAuth } from '@/hooks/use-auth'
import { useConnectionStore } from '@/store/connection-store'
import { AgentConnectionScreen } from '@/features/connection/agent-connection-screen'
import { useEffect } from 'react'

const TelemetryPage = lazy(() =>
  import('@/pages/telemetry-page').then((m) => ({ default: m.TelemetryPage })),
)
const DroneStatusPage = lazy(() =>
  import('@/pages/drone-status-page').then((m) => ({ default: m.DroneStatusPage })),
)
const CameraPage = lazy(() => import('@/pages/camera-page').then((m) => ({ default: m.CameraPage })))
const MissionLibraryPage = lazy(() =>
  import('@/pages/mission-library-page').then((m) => ({ default: m.MissionLibraryPage })),
)
const MissionFilesPage = lazy(() =>
  import('@/pages/mission-files-page').then((m) => ({ default: m.MissionFilesPage })),
)
const LogsPage = lazy(() => import('@/pages/logs-page').then((m) => ({ default: m.LogsPage })))
const SettingsPage = lazy(() =>
  import('@/pages/settings-page').then((m) => ({ default: m.SettingsPage })),
)
const DebugInspector = lazy(() =>
  import('@/pages/debug-inspector').then((m) => ({ default: m.DebugInspector })),
)
const MissionAnalysisPage = lazy(() =>
  import('@/pages/mission-analysis-page').then((m) => ({ default: m.MissionAnalysisPage })),
)

function PageFallback() {
  return (
    <div className="flex h-full items-center justify-center">
      <Loader2 className="h-6 w-6 animate-spin text-accent-400" />
    </div>
  )
}

export default function App() {
  const activeSection = useUiStore((s) => s.activeSection)
  const isMissionView = activeSection === 'mission' || activeSection === 'survey-settings'
  
  // Step 1: Connection Lifecycle
  const { lifecycle, verifyIdentity, error } = useConnectionStore()
  
  // Step 2: Authentication Session
  const { isAuthenticated, isChecking, checkAuth } = useAuth()

  useEffect(() => {
    // Initial verification
    verifyIdentity()
  }, [])

  useEffect(() => {
    if (lifecycle === 'IDENTITY_VERIFIED') {
      checkAuth()
    }
  }, [lifecycle])

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-canvas">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopStatusBar />
        <StatusBanner />
        <main className="relative min-h-0 flex-1">
          {lifecycle !== 'IDENTITY_VERIFIED' ? (
            <AgentConnectionScreen 
              onConnect={verifyIdentity} 
              isConnecting={lifecycle === 'CONNECTING'}
              error={error} 
            />
          ) : isChecking || !isAuthenticated ? (
            <AuthScreen />
          ) : (
            <>
              {/* Normal Application Use */}
              <div className={isMissionView ? 'absolute inset-0' : 'hidden'}>
                <MissionPage />
              </div>

              {!isMissionView && (
                <Suspense fallback={<PageFallback />}>
                  {activeSection === 'telemetry' && <TelemetryPage />}
                  {activeSection === 'drone-status' && <DroneStatusPage />}
                  {activeSection === 'camera' && <CameraPage />}
                  {activeSection === 'mission-library' && <MissionLibraryPage />}
                  {activeSection === 'mission-files' && <MissionFilesPage />}
                  {activeSection === 'logs' && <LogsPage />}
                  {activeSection === 'settings' && <SettingsPage />}
                  {activeSection === 'debug' && <DebugInspector />}
                  {activeSection === 'mission-analysis' && <MissionAnalysisPage />}
                </Suspense>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  )
}
