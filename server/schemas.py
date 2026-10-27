from typing import Dict, Any, List, Optional
from pydantic import BaseModel

class GenerationRequest(BaseModel):
    parameters: Dict[str, Any]
    connection_id: str
    api_keys: Optional[Dict[str, str]] = None
    operation_id: Optional[str] = None

class PromptInstantiationRequest(BaseModel):
    parameters: Dict[str, Any]
    api_keys: Optional[Dict[str, str]] = None

class PromptInstantiationResponse(BaseModel):
    prompts: Optional[List[Dict[str, Any]]] = None

class PromptOptimizationRequest(BaseModel):
    parameters: Dict[str, Any]
    connection_id: str
    api_keys: Optional[Dict[str, str]] = None
    operation_id: Optional[str] = None
