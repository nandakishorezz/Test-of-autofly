export type IntentStatus = 
  | 'MATCHED'
  | 'AMBIGUOUS_INTENT'
  | 'INTENT_UNRECOGNIZED'
  | 'INVALID_PARAMETER'
  | 'CLASSIFIER_UNAVAILABLE'

export interface IntentClassificationResult {
  status: IntentStatus
  intent_id: string | null
  confidence: number
  parameters: Record<string, unknown>
  message: string
}

export interface IntentClassifyRequest {
  text: string
}
