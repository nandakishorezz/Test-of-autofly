import { apiPost } from './api-client'
import type { IntentClassificationResult, IntentClassifyRequest } from '@/types/intent'

export async function classifyIntent(text: string): Promise<IntentClassificationResult> {
  const req: IntentClassifyRequest = { text }
  // We expect the P2-2 endpoint /intent/classify to return a 200 with the matching object
  // or a 503 if the classifier is unavailable, which apiPost will reject as an error.
  return apiPost<IntentClassificationResult>('/intent/classify', req)
}
