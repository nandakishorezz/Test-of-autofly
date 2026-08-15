import re
import math
import logging
from typing import Dict, Any, Tuple, Optional
from models.intent import IntentDefinition
from services.behavior_registry import _registry
from services.parameter_validator import validate_parameters, ParameterValidationError

logger = logging.getLogger(__name__)

class IntentClassifierService:
    def __init__(self):
        self.model = None
        self.available = False
        self.initialization_error = None
        self.vocabulary: Dict[str, str] = {} # mapping example text to Intent ID
        self.embeddings_cache = {}
        self.CONFIDENCE_THRESHOLD = 0.80
        self.MIN_MARGIN = 0.05
        
        self._initialize_vocabulary()
        
    def _initialize_vocabulary(self):
        """Build the semantic vocabulary from the P2-1 Behavior Registry."""
        for intent_id, intent_def in _registry.items():
            for example in intent_def.examples:
                self.vocabulary[example.lower()] = intent_id

    def load_model(self):
        """Lazily load the sentence-transformers model."""
        if self.model is not None or self.available:
            return
            
        try:
            from sentence_transformers import SentenceTransformer, util
            self.util = util # store reference to util for cosine_sim
            self.model = SentenceTransformer("all-MiniLM-L6-v2")
            
            # Precompute embeddings for the vocabulary
            texts = list(self.vocabulary.keys())
            if texts:
                self.vocab_embeddings = self.model.encode(texts, convert_to_tensor=True)
                self.vocab_texts = texts
                
            self.available = True
            logger.info("Local intent classifier loaded successfully.")
        except ImportError as e:
            self.available = False
            self.initialization_error = f"sentence-transformers not installed: {e}"
            logger.warning(self.initialization_error)
        except Exception as e:
            self.available = False
            self.initialization_error = f"Failed to load sentence-transformers model: {e}"
            logger.error(self.initialization_error)

    def extract_parameters(self, text: str, intent_def: IntentDefinition) -> Dict[str, Any]:
        """Deterministic Regex-based parameter extraction based on Intent Definition."""
        params = {}
        text_lower = text.lower()
        
        for param_def in intent_def.parameters:
            if param_def.name == "hold_time_s":
                # Look for patterns like "5 seconds", "5.5 secs", "2 s"
                match = re.search(r'(\d+(?:\.\d+)?)\s*(?:seconds?|secs?|s)\b', text_lower)
                if match:
                    try:
                        params["hold_time_s"] = float(match.group(1))
                    except ValueError:
                        pass
                        
        return params

    def classify(self, text: str) -> Tuple[str, str, float, float, Dict[str, Any], str]:
        """
        Classifies intent and extracts parameters.
        Returns:
            status (str): MATCHED, AMBIGUOUS_INTENT, INTENT_UNRECOGNIZED, INVALID_PARAMETER, CLASSIFIER_UNAVAILABLE
            intent_id (str): The ID of the best matching intent
            confidence (float): Top score
            margin (float): Difference between top two scores
            parameters (dict): Validated parameters
            matched_description (str): Human readable description of matched intent
        """
        self.load_model()
        
        if not self.available:
            return "CLASSIFIER_UNAVAILABLE", "", 0.0, 0.0, {}, "Classifier dependency unavailable."
            
        if not text or not text.strip():
            return "INTENT_UNRECOGNIZED", "", 0.0, 0.0, {}, "Empty input text."
            
        if not self.vocabulary:
            return "CLASSIFIER_UNAVAILABLE", "", 0.0, 0.0, {}, "No intent vocabulary registered."

        text_lower = text.lower().strip()
        
        # Calculate embeddings
        query_embedding = self.model.encode(text_lower, convert_to_tensor=True)
        
        # Calculate cosine similarity
        cos_scores = self.util.cos_sim(query_embedding, self.vocab_embeddings)[0]
        
        # Sort scores
        top_results = [(score.item(), self.vocab_texts[idx]) for idx, score in enumerate(cos_scores)]
        top_results.sort(key=lambda x: x[0], reverse=True)
        
        best_score, best_example = top_results[0]
        second_score = top_results[1][0] if len(top_results) > 1 else 0.0
        margin = best_score - second_score
        
        best_intent_id = self.vocabulary[best_example]
        intent_def = _registry[best_intent_id]
        
        # 1. Threshold check
        if best_score < self.CONFIDENCE_THRESHOLD:
            return "INTENT_UNRECOGNIZED", "", best_score, margin, {}, "Score below threshold."
            
        # 2. Ambiguity check
        if margin < self.MIN_MARGIN:
            # Check if both top results map to the same intent ID. If so, it's not actually ambiguous!
            second_example = top_results[1][1]
            if self.vocabulary[second_example] != best_intent_id:
                return "AMBIGUOUS_INTENT", "", best_score, margin, {}, "Ambiguous match detected."
                
        # 3. Parameter extraction
        extracted_params = self.extract_parameters(text_lower, intent_def)
        
        # 4. Parameter validation (using P2-1 validator)
        try:
            validated_params = validate_parameters(intent_def, extracted_params)
        except ParameterValidationError as e:
            return "INVALID_PARAMETER", best_intent_id, best_score, margin, {}, str(e)
            
        return "MATCHED", best_intent_id, best_score, margin, validated_params, intent_def.description

# Singleton service instance
intent_classifier = IntentClassifierService()
