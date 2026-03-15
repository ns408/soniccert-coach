"""
Base agent class for all agents in the system
Uses validated AWS Bedrock Converse API patterns
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import boto3
from src.config import config


class Agent(ABC):
    """Base class for all agents"""
    
    def __init__(self, model_id: str, bedrock_client: Optional[boto3.client] = None):
        """
        Initialize agent with model ID and Bedrock client
        
        Args:
            model_id: Amazon Bedrock model ID (e.g., "us.amazon.nova-pro-v1:0")
            bedrock_client: boto3 Bedrock Runtime client (optional, will create if not provided)
        """
        self.model_id = model_id
        self.bedrock = bedrock_client or self._create_bedrock_client()
    
    def _create_bedrock_client(self):
        """Create Bedrock Runtime client"""
        return boto3.client('bedrock-runtime', region_name=config.aws_region)
    
    @abstractmethod
    def invoke(self, task: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Invoke the agent with a task
        
        Args:
            task: Task specification with required parameters
            context: Optional context information
            
        Returns:
            Result dictionary with agent's response
        """
        pass
    
    def _call_bedrock(self, system_prompt: str, user_message: str, 
                      temperature: float = 0.7, max_tokens: int = 1000) -> str:
        """
        Call Bedrock Converse API using validated pattern
        
        Pattern validated from:
        - Existing working code (archive/full-history:src/main.py)
        - Official AWS Nova documentation
        - .hackathon/API_VALIDATION.md
        
        Args:
            system_prompt: System instructions for the model
            user_message: User's message/query
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens to generate
            
        Returns:
            Model's response text
        """
        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{
                "role": "user",
                "content": [{"text": user_message}]
            }],
            system=[{"text": system_prompt}],
            inferenceConfig={
                "temperature": temperature,
                "maxTokens": max_tokens
            }
        )
        
        # Parse response using validated pattern
        return response['output']['message']['content'][0]['text']
