import { useState } from 'react'
import { Check, Sparkles, Loader2, AlertTriangle } from 'lucide-react'
import { classifyIntent } from '@/services/intent-service'
import { useMissionDraftStore } from '@/store/mission-draft-store'
import type { IntentClassificationResult } from '@/types/intent'

interface IntentPlannerPanelProps {
  onConfirm: () => void
}

type UIState = 'IDLE' | 'CLASSIFYING' | 'CONFIRMATION_REQUIRED' | 'ERROR'

export function IntentPlannerPanel({ onConfirm }: IntentPlannerPanelProps) {
  const [text, setText] = useState('')
  const [uiState, setUiState] = useState<UIState>('IDLE')
  const [result, setResult] = useState<IntentClassificationResult | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  
  const setIntent = useMissionDraftStore((s) => s.setIntent)
  const intentId = useMissionDraftStore((s) => s.intentId)

  // If the user clears the mission or changes geometry, intentId becomes null in the store.
  // We should also clear our local confirmation state if that happens.
  if (intentId === null && uiState === 'CONFIRMATION_REQUIRED' && result !== null) {
    setResult(null)
    setUiState('IDLE')
  }

  const handleClassify = async () => {
    const trimmed = text.trim()
    if (!trimmed) return

    setUiState('CLASSIFYING')
    setErrorMessage(null)
    
    try {
      const res = await classifyIntent(trimmed)
      setResult(res)
      if (res.status === 'MATCHED') {
        setUiState('CONFIRMATION_REQUIRED')
      } else {
        setUiState('ERROR')
        switch (res.status) {
          case 'AMBIGUOUS_INTENT':
            setErrorMessage('Your request is ambiguous. Please rephrase.')
            break
          case 'INTENT_UNRECOGNIZED':
            setErrorMessage('No matching mission behavior was found. Please rephrase your request.')
            break
          case 'INVALID_PARAMETER':
            setErrorMessage(res.message || 'A requested parameter is invalid.')
            break
          case 'CLASSIFIER_UNAVAILABLE':
            setErrorMessage('Natural-language planning is temporarily unavailable. Manual planning remains available.')
            break
          default:
            setErrorMessage(res.message || 'An unknown error occurred.')
        }
      }
    } catch (err: any) {
      setUiState('ERROR')
      setErrorMessage(err.message || 'Failed to reach the classifier.')
    }
  }

  const handleConfirm = () => {
    if (result && result.intent_id) {
      setIntent(result.intent_id, result.parameters)
      onConfirm()
    }
  }

  const handleEdit = () => {
    setIntent(null, null)
    setUiState('IDLE')
  }

  const handleCancel = () => {
    setIntent(null, null)
    setUiState('IDLE')
    setText('')
  }

  return (
    <div className="glass-panel w-80 rounded-control overflow-hidden flex flex-col pointer-events-auto shadow-lg bg-surface/80 backdrop-blur-md border border-border">
      <div className="p-3 border-b border-border bg-surface-2 flex items-center gap-2">
        <Sparkles className="w-4 h-4 text-accent-400" />
        <h3 className="text-xs font-semibold text-text-primary uppercase tracking-wider">Natural Language Intent</h3>
      </div>
      
      <div className="p-3 flex flex-col gap-3">
        {uiState === 'IDLE' && (
          <>
            <p className="text-xs text-text-secondary">DronAI will interpret your request using predefined behaviors.</p>
            <textarea
              className="w-full h-20 bg-surface-3 rounded-[6px] border border-border p-2 text-sm text-text-primary placeholder:text-text-tertiary focus:outline-none focus:border-accent-500 transition-colors resize-none"
              placeholder="e.g., 'Stop at every waypoint for 2 seconds and take a photo.'"
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  handleClassify()
                }
              }}
              maxLength={300}
            />
            <button
              onClick={handleClassify}
              disabled={!text.trim()}
              className="h-8 rounded-[6px] bg-accent-500 hover:bg-accent-600 disabled:opacity-50 disabled:hover:bg-accent-500 text-canvas text-xs font-semibold transition-colors flex items-center justify-center gap-2"
            >
              Understand Intent
            </button>
          </>
        )}

        {uiState === 'CLASSIFYING' && (
          <div className="flex flex-col items-center justify-center py-6 gap-3">
            <Loader2 className="w-6 h-6 text-accent-400 animate-spin" />
            <span className="text-xs text-text-secondary animate-pulse">Interpreting intent...</span>
          </div>
        )}

        {uiState === 'CONFIRMATION_REQUIRED' && result && (
          <div className="flex flex-col gap-3">
            <div className="flex items-start gap-2 bg-accent-500/10 p-2 rounded-[6px] border border-accent-500/20">
              <Check className="w-4 h-4 text-accent-400 shrink-0 mt-0.5" />
              <div className="flex flex-col gap-0.5">
                <span className="text-xs font-medium text-text-primary">DronAI understood your request</span>
                <span className="text-[10px] text-text-secondary">Please review and confirm.</span>
              </div>
            </div>

            <div className="flex flex-col gap-2 p-3 bg-surface-3 rounded-[6px] border border-border">
              <div className="flex flex-col">
                <span className="text-[10px] text-text-tertiary uppercase tracking-wider">Behavior</span>
                <span className="text-xs font-medium text-text-primary">{result.intent_id}</span>
              </div>
              
              {Object.keys(result.parameters).length > 0 && (
                <div className="flex flex-col">
                  <span className="text-[10px] text-text-tertiary uppercase tracking-wider">Parameters</span>
                  {Object.entries(result.parameters).map(([k, v]) => (
                    <div key={k} className="flex justify-between text-xs">
                      <span className="text-text-secondary">{k}</span>
                      <span className="font-mono text-text-primary">{String(v)}</span>
                    </div>
                  ))}
                </div>
              )}
              
              <div className="flex flex-col mt-1">
                <span className="text-[10px] text-text-tertiary uppercase tracking-wider">Confidence</span>
                <span className="text-xs font-mono text-accent-400">
                  {Math.round(result.confidence * 100)}%
                </span>
              </div>
            </div>

            <div className="flex flex-col gap-2">
              <button
                onClick={handleConfirm}
                className="h-8 rounded-[6px] bg-accent-500 hover:bg-accent-600 text-canvas text-xs font-semibold transition-colors flex items-center justify-center gap-2"
              >
                Confirm & Build Mission
              </button>
              <div className="flex gap-2">
                <button
                  onClick={handleEdit}
                  className="flex-1 h-8 rounded-[6px] bg-surface-3 hover:bg-surface-4 text-text-primary border border-border text-xs font-medium transition-colors"
                >
                  Edit
                </button>
                <button
                  onClick={handleCancel}
                  className="flex-1 h-8 rounded-[6px] bg-surface-3 hover:bg-error-500/20 text-error-400 border border-error-500/20 hover:border-error-500/40 text-xs font-medium transition-colors"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}

        {uiState === 'ERROR' && (
          <div className="flex flex-col gap-3">
            <div className="flex items-start gap-2 bg-warning-500/10 p-3 rounded-[6px] border border-warning-500/20">
              <AlertTriangle className="w-4 h-4 text-warning-400 shrink-0 mt-0.5" />
              <span className="text-xs text-text-primary leading-relaxed">{errorMessage}</span>
            </div>
            
            <div className="flex gap-2">
              <button
                onClick={handleEdit}
                className="flex-1 h-8 rounded-[6px] bg-accent-500 hover:bg-accent-600 text-canvas text-xs font-medium transition-colors"
              >
                Edit Request
              </button>
              <button
                onClick={handleCancel}
                className="flex-1 h-8 rounded-[6px] bg-surface-3 hover:bg-surface-4 text-text-primary border border-border text-xs font-medium transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
