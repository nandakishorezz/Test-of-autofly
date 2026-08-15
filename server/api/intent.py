import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from api.dependencies.auth import require_role
from services.auth_service import Role
from services.intent_classifier import intent_classifier

logger = logging.getLogger(__name__)
router = APIRouter(tags=["intent"])

class ClassifyRequest(BaseModel):
    text: str = Field(..., description="The natural language mission behavior description.")

class ClassifyResponse(BaseModel):
    status: str = Field(..., description="MATCHED, AMBIGUOUS_INTENT, INTENT_UNRECOGNIZED, INVALID_PARAMETER, CLASSIFIER_UNAVAILABLE")
    intent_id: Optional[str] = Field(None, description="The identified Intent ID")
    parameters: Optional[Dict[str, Any]] = Field(None, description="Extracted and validated parameters")
    confidence: Optional[float] = Field(None, description="Cosine similarity score")
    margin: Optional[float] = Field(None, description="Difference between top two intent scores")
    matched_description: Optional[str] = Field(None, description="Human readable description of the matched intent or reason for failure")

@router.post("/intent/classify", response_model=ClassifyResponse, dependencies=[Depends(require_role(Role.MISSION_OPERATOR))])
def classify_intent(body: ClassifyRequest):
    """
    Translates a natural language command into a predefined Mission Intent.
    """
    try:
        match_status, intent_id, confidence, margin, params, description = intent_classifier.classify(body.text)
        
        # If classifier is unavailable, return 503 so the frontend knows the dependency is missing/failed
        if match_status == "CLASSIFIER_UNAVAILABLE":
            # According to requirement, this should return a safe response (perhaps a 503).
            # The prompt says: "/intent/classify must return a clear classifier-unavailable result, preferably HTTP 503 where appropriate."
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE, 
                detail="Classifier unavailable"
            )
            
        return ClassifyResponse(
            status=match_status,
            intent_id=intent_id if intent_id else None,
            parameters=params if params else None,
            confidence=confidence,
            margin=margin,
            matched_description=description
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during intent classification: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error during classification")
