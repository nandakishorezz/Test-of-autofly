import { useState, useEffect } from 'react'
import { Upload, Loader2, Download, CheckCircle2, AlertTriangle, ListFilter, Images, Clock } from 'lucide-react'
import { uploadAnalysis, fetchAnalysisStatus, fetchAnalysisResult, getAnalysisDownloadUrl } from '@/services/analysis-service'

export function MissionAnalysisPage() {
  const [jobId, setJobId] = useState<string | null>(null)
  const [status, setStatus] = useState<any>(null)
  const [result, setResult] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'summary' | 'timeline' | 'verification'>('summary')

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return
    const file = e.target.files[0]
    
    const formData = new FormData()
    formData.append('file', file)
    
    setError(null)
    setStatus(null)
    setResult(null)
    setJobId(null)
    setActiveTab('summary')
    
    try {
      const data = await uploadAnalysis(file)
      setJobId(data.job_id)
    } catch (err: any) {
      setError(err.message)
    }
  }

  useEffect(() => {
    if (!jobId) return
    
    const interval = setInterval(async () => {
      try {
        const data = await fetchAnalysisStatus(jobId)
        setStatus(data)
        
        if (data.stage === 'COMPLETED' || data.stage === 'FAILED') {
          clearInterval(interval)
          if (data.stage === 'COMPLETED') {
            const resultData = await fetchAnalysisResult(jobId)
            setResult(resultData)
          } else {
            setError(data.error || 'Analysis failed')
          }
        }
      } catch (e: any) {
        // Stop polling if the agent goes offline, or let it retry. We'll just log.
        console.error(e)
      }
    }, 1000)
    
    return () => clearInterval(interval)
  }, [jobId])

  return (
    <div className="flex h-full flex-col overflow-y-auto p-8">
      <div className="mx-auto w-full max-w-5xl space-y-8">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-text-primary">Mission Analysis Engine</h1>
          <p className="mt-2 text-sm text-text-secondary">
            Upload a Mission Package (.zip) to automatically run AI vegetation analysis, spatial clustering, and revisit mission planning.
          </p>
        </div>

        {!jobId && !error && (
          <div className="relative rounded-xl border-2 border-dashed border-border p-12 text-center hover:bg-surface-2 transition-colors">
            <input 
              type="file" 
              accept=".zip"
              className="absolute inset-0 cursor-pointer opacity-0"
              onChange={handleFileUpload}
            />
            <div className="flex flex-col items-center gap-3">
              <Upload className="h-10 w-10 text-accent-400" />
              <div className="text-base font-medium text-text-primary">Click or drag Mission Package ZIP here</div>
              <p className="text-sm text-text-secondary">Contains images and metadata.json</p>
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-red-500/20 bg-red-500/10 p-6 text-red-500">
            <div className="flex items-center gap-3 font-semibold mb-2">
              <AlertTriangle className="h-5 w-5" />
              Analysis Error
            </div>
            {error}
            <button 
              className="mt-4 rounded bg-red-500/20 px-4 py-2 text-sm font-medium hover:bg-red-500/30"
              onClick={() => { setError(null); setJobId(null); }}
            >
              Try Again
            </button>
          </div>
        )}

        {status && status.stage !== 'COMPLETED' && status.stage !== 'FAILED' && (
          <div className="rounded-xl border border-border bg-surface p-6 shadow-sm">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-3 font-semibold text-text-primary">
                <Loader2 className="h-5 w-5 animate-spin text-accent-400" />
                Processing: {status.stage}
              </div>
              <div className="text-sm text-text-secondary font-mono">{status.percent}%</div>
            </div>
            
            <div className="h-2 w-full overflow-hidden rounded-full bg-surface-2">
              <div 
                className="h-full bg-accent-500 transition-all duration-300"
                style={{ width: `${status.percent}%` }}
              />
            </div>
            
            <div className="mt-4 flex justify-between text-sm text-text-secondary">
              <span>Images: {status.images_processed} / {status.total_images || '?'}</span>
              <span>Elapsed: {status.elapsed ? status.elapsed.toFixed(1) : 0}s</span>
            </div>
          </div>
        )}

        {result && (
          <div className="space-y-6">
            <div className="flex gap-2 border-b border-border pb-px">
              <button
                onClick={() => setActiveTab('summary')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'summary' ? 'border-accent-400 text-accent-400' : 'border-transparent text-text-secondary hover:text-text-primary'}`}
              >
                Project Summary
              </button>
              <button
                onClick={() => setActiveTab('timeline')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'timeline' ? 'border-accent-400 text-accent-400' : 'border-transparent text-text-secondary hover:text-text-primary'}`}
              >
                Detection Timeline
              </button>
              <button
                onClick={() => setActiveTab('verification')}
                className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${activeTab === 'verification' ? 'border-accent-400 text-accent-400' : 'border-transparent text-text-secondary hover:text-text-primary'}`}
              >
                Visual Verification
              </button>
            </div>

            {activeTab === 'summary' && (
              <div className="rounded-xl border border-border bg-surface p-6 shadow-sm">
                <div className="flex items-center justify-between mb-6">
                  <div className="flex items-center gap-3 font-semibold text-text-primary">
                    <CheckCircle2 className="h-6 w-6 text-green-500" />
                    Analysis Complete
                  </div>
                  <div className="text-sm text-text-secondary flex items-center gap-2">
                    <Clock className="h-4 w-4" />
                    Total Time: {result.total_processing_time_s?.toFixed(1)}s
                  </div>
                </div>
                
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                  <div className="rounded-lg bg-surface-2 p-4">
                    <div className="text-xs text-text-secondary">Images Processed</div>
                    <div className="text-2xl font-semibold text-text-primary">{result.images_processed} / {result.total_images}</div>
                  </div>
                  <div className="rounded-lg bg-surface-2 p-4">
                    <div className="text-xs text-text-secondary">Veg Occupancy</div>
                    <div className="text-2xl font-semibold text-text-primary">{result.vegetation_occupancy_percent?.toFixed(1)}%</div>
                  </div>
                  <div className="rounded-lg bg-surface-2 p-4">
                    <div className="text-xs text-text-secondary">Inspection Targets</div>
                    <div className="text-2xl font-semibold text-accent-400">{result.clustered_targets}</div>
                  </div>
                  <div className="rounded-lg bg-surface-2 p-4">
                    <div className="text-xs text-text-secondary">Avg Processing Time</div>
                    <div className="text-2xl font-semibold text-text-primary">{result.average_processing_time_ms?.toFixed(0)}ms</div>
                  </div>
                </div>

                {!result.gps_valid && (
                  <div className="mb-6 rounded-lg bg-yellow-500/10 p-4 text-sm text-yellow-600 border border-yellow-500/20">
                    <AlertTriangle className="h-4 w-4 inline mr-2" />
                    {result.gps_message || 'Telemetry appears static. Spatial clustering used image-space coordinates.'}
                  </div>
                )}
                
                <div className="flex gap-4">
                  <a 
                    href={jobId ? getAnalysisDownloadUrl(jobId) : '#'}
                    className="flex flex-1 items-center justify-center gap-2 rounded-[var(--radius-button)] bg-accent-500 px-4 py-3 text-sm font-medium text-white shadow hover:bg-accent-600 transition-colors"
                  >
                    <Download className="h-4 w-4" />
                    Download Analysis_Result.zip
                  </a>
                  <button 
                    onClick={() => { setJobId(null); setResult(null); setStatus(null); }}
                    className="flex items-center justify-center gap-2 rounded-[var(--radius-button)] bg-surface-2 px-4 py-3 text-sm font-medium text-text-primary hover:bg-surface-3 transition-colors"
                  >
                    Analyze Another
                  </button>
                </div>
              </div>
            )}

            {activeTab === 'timeline' && (
              <div className="rounded-xl border border-border bg-surface p-6 shadow-sm">
                <h3 className="font-semibold text-text-primary mb-4 flex items-center gap-2">
                  <ListFilter className="h-4 w-4" /> Detection Timeline
                </h3>
                <div className="space-y-2 max-h-96 overflow-y-auto pr-2 custom-scrollbar">
                  {result.detection_timeline?.map((item: any, idx: number) => (
                    <div key={idx} className="flex items-center justify-between p-3 rounded-lg bg-surface-2">
                      <span className="text-sm font-medium text-text-primary">{item.image}</span>
                      <span className={`text-sm font-semibold px-3 py-1 rounded-full ${item.regions > 0 ? 'bg-red-500/10 text-red-500' : 'bg-surface-3 text-text-secondary'}`}>
                        {item.regions} {item.regions === 1 ? 'Region' : 'Regions'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTab === 'verification' && (
              <div className="rounded-xl border border-border bg-surface p-6 shadow-sm">
                <h3 className="font-semibold text-text-primary mb-4 flex items-center gap-2">
                  <Images className="h-4 w-4" /> Visual Verification
                </h3>
                <p className="text-sm text-text-secondary mb-6">
                  Review the intermediate pipeline outputs to verify FastSCNN segmentation, VARI mapping, and Threshold parameters.
                </p>
                <div className="rounded-lg border border-border bg-surface-2 p-8 text-center text-text-secondary">
                  <p>In a fully integrated environment, you would fetch and display the composite images from <code>verification/verify_IMG_XXX.jpg</code> here.</p>
                  <p className="text-xs mt-2">The backend is currently generating these into the output zip.</p>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
