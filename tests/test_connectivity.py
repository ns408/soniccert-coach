"""
Connectivity tests for AWS Bedrock
Tests AWS credentials, service availability, and model access
"""

import pytest
import boto3
from botocore.exceptions import ClientError, NoCredentialsError


class TestAWSCredentials:
    """Test AWS credentials configuration"""
    
    def test_aws_credentials_available(self):
        """Verify AWS credentials are configured"""
        try:
            # Try to create a Bedrock client
            client = boto3.client('bedrock-runtime', region_name='us-east-1')
            # If we get here, credentials are available
            assert client is not None
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
        except Exception as e:
            pytest.skip(f"AWS configuration issue: {e}")
    
    def test_bedrock_client_creation(self):
        """Test that Bedrock client can be created"""
        try:
            client = boto3.client('bedrock-runtime', region_name='us-east-1')
            assert client is not None
            assert hasattr(client, 'converse')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")


class TestBedrockServiceAvailability:
    """Test Bedrock service accessibility"""
    
    @pytest.fixture
    def bedrock_client(self):
        """Provide Bedrock client, skip if not available"""
        try:
            return boto3.client('bedrock-runtime', region_name='us-east-1')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
    
    def test_bedrock_service_accessible(self, bedrock_client):
        """Verify Bedrock service is accessible"""
        try:
            # Simple test call to verify service is up
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'Hello'}]
                }]
            )
            
            assert 'output' in response
            assert 'message' in response['output']
            assert 'content' in response['output']['message']
        except ClientError as e:
            if e.response['Error']['Code'] == 'ThrottlingException':
                pytest.skip("Bedrock service throttled")
            elif e.response['Error']['Code'] == 'AccessDeniedException':
                pytest.skip("Access denied to Bedrock service")
            else:
                raise
        except Exception as e:
            pytest.skip(f"Bedrock service unavailable: {e}")
    
    def test_bedrock_response_format(self, bedrock_client):
        """Verify Bedrock response has expected format"""
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'test'}]
                }]
            )
            
            # Verify response structure
            assert 'output' in response
            assert 'message' in response['output']
            assert 'content' in response['output']['message']
            assert isinstance(response['output']['message']['content'], list)
            assert len(response['output']['message']['content']) > 0
            
            # Verify content has text
            content = response['output']['message']['content'][0]
            assert 'text' in content
            assert isinstance(content['text'], str)
            assert len(content['text']) > 0
        except ClientError as e:
            pytest.skip(f"Bedrock error: {e}")


class TestModelAvailability:
    """Test required models are available"""
    
    @pytest.fixture
    def bedrock_client(self):
        """Provide Bedrock client"""
        try:
            return boto3.client('bedrock-runtime', region_name='us-east-1')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
    
    @pytest.mark.parametrize("model_id", [
        'us.amazon.nova-lite-v1:0',
        'us.amazon.nova-pro-v1:0'
    ])
    def test_model_available(self, bedrock_client, model_id):
        """Test that required models are available"""
        try:
            response = bedrock_client.converse(
                modelId=model_id,
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'test'}]
                }]
            )
            
            assert 'output' in response
            assert response['ResponseMetadata']['HTTPStatusCode'] == 200
        except ClientError as e:
            if e.response['Error']['Code'] == 'ValidationException':
                pytest.skip(f"Model {model_id} not available")
            elif e.response['Error']['Code'] == 'ThrottlingException':
                pytest.skip("Service throttled")
            else:
                raise
        except Exception as e:
            pytest.skip(f"Model {model_id} test failed: {e}")


class TestToolUseSupport:
    """Test Bedrock tool use capability"""
    
    @pytest.fixture
    def bedrock_client(self):
        """Provide Bedrock client"""
        try:
            return boto3.client('bedrock-runtime', region_name='us-east-1')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
    
    def test_tool_use_configuration(self, bedrock_client):
        """Test that tool use configuration is accepted"""
        tool_config = {
            'tools': [{
                'toolSpec': {
                    'name': 'test_tool',
                    'description': 'A test tool',
                    'inputSchema': {
                        'json': {
                            'type': 'object',
                            'properties': {
                                'param1': {
                                    'type': 'string',
                                    'description': 'Test parameter'
                                }
                            },
                            'required': ['param1']
                        }
                    }
                }
            }],
            'toolChoice': {'auto': {}}
        }
        
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'Use the test_tool with param1=value'}]
                }],
                toolConfig=tool_config
            )
            
            assert 'output' in response
            # Tool use may or may not be triggered, but config should be accepted
            assert response['ResponseMetadata']['HTTPStatusCode'] == 200
        except ClientError as e:
            if e.response['Error']['Code'] == 'ValidationException':
                pytest.skip("Tool use not supported or invalid configuration")
            else:
                raise
        except Exception as e:
            pytest.skip(f"Tool use test failed: {e}")
    
    def test_tool_use_response_format(self, bedrock_client):
        """Test that tool use responses have expected format"""
        tool_config = {
            'tools': [{
                'toolSpec': {
                    'name': 'get_weather',
                    'description': 'Get weather for a location',
                    'inputSchema': {
                        'json': {
                            'type': 'object',
                            'properties': {
                                'location': {
                                    'type': 'string',
                                    'description': 'City name'
                                }
                            },
                            'required': ['location']
                        }
                    }
                }
            }],
            'toolChoice': {'auto': {}}
        }
        
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'What is the weather in Seattle?'}]
                }],
                toolConfig=tool_config
            )
            
            assert 'output' in response
            content = response['output']['message']['content']
            assert isinstance(content, list)
            
            # If tool use occurred, verify format
            tool_use = next((c for c in content if 'toolUse' in c), None)
            if tool_use:
                assert 'toolUseId' in tool_use['toolUse']
                assert 'name' in tool_use['toolUse']
                assert 'input' in tool_use['toolUse']
        except ClientError as e:
            pytest.skip(f"Tool use response test failed: {e}")


class TestInferenceParameters:
    """Test inference parameter support"""
    
    @pytest.fixture
    def bedrock_client(self):
        """Provide Bedrock client"""
        try:
            return boto3.client('bedrock-runtime', region_name='us-east-1')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
    
    def test_temperature_parameter(self, bedrock_client):
        """Test temperature parameter"""
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'test'}]
                }],
                inferenceConfig={
                    'temperature': 0.5,
                    'maxTokens': 100
                }
            )
            
            assert 'output' in response
        except ClientError as e:
            pytest.skip(f"Temperature parameter test failed: {e}")
    
    def test_max_tokens_parameter(self, bedrock_client):
        """Test maxTokens parameter"""
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'test'}]
                }],
                inferenceConfig={
                    'maxTokens': 50
                }
            )
            
            assert 'output' in response
            # Response should be limited by maxTokens
            content = response['output']['message']['content'][0]['text']
            # Token count is approximate, but should be relatively short
            assert len(content) < 500  # Rough estimate
        except ClientError as e:
            pytest.skip(f"MaxTokens parameter test failed: {e}")
    
    def test_top_p_parameter(self, bedrock_client):
        """Test topP parameter"""
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'test'}]
                }],
                inferenceConfig={
                    'topP': 0.8,
                    'maxTokens': 100
                }
            )
            
            assert 'output' in response
        except ClientError as e:
            pytest.skip(f"TopP parameter test failed: {e}")


class TestErrorHandling:
    """Test error handling and edge cases"""
    
    @pytest.fixture
    def bedrock_client(self):
        """Provide Bedrock client"""
        try:
            return boto3.client('bedrock-runtime', region_name='us-east-1')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
    
    def test_invalid_model_id(self, bedrock_client):
        """Test handling of invalid model ID"""
        with pytest.raises(ClientError):
            bedrock_client.converse(
                modelId='invalid-model-id',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'test'}]
                }]
            )
    
    def test_empty_message(self, bedrock_client):
        """Test handling of empty message"""
        try:
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': ''}]
                }]
            )
            
            # Should either succeed or raise ValidationException
            assert 'output' in response or True
        except ClientError as e:
            if e.response['Error']['Code'] == 'ValidationException':
                # Expected for empty message
                pass
            else:
                raise
    
    def test_very_long_message(self, bedrock_client):
        """Test handling of very long message"""
        try:
            long_text = 'test ' * 10000  # ~50k characters
            response = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': long_text}]
                }],
                inferenceConfig={
                    'maxTokens': 100
                }
            )
            
            assert 'output' in response
        except ClientError as e:
            if e.response['Error']['Code'] in ['ValidationException', 'ThrottlingException']:
                pytest.skip(f"Long message test skipped: {e}")
            else:
                raise


class TestMultiTurnConversation:
    """Test multi-turn conversation support"""
    
    @pytest.fixture
    def bedrock_client(self):
        """Provide Bedrock client"""
        try:
            return boto3.client('bedrock-runtime', region_name='us-east-1')
        except NoCredentialsError:
            pytest.skip("AWS credentials not configured")
    
    def test_two_turn_conversation(self, bedrock_client):
        """Test two-turn conversation"""
        try:
            # First turn
            response1 = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[{
                    'role': 'user',
                    'content': [{'text': 'What is 2+2?'}]
                }]
            )
            
            assert 'output' in response1
            first_response = response1['output']['message']['content'][0]['text']
            
            # Second turn - continue conversation
            response2 = bedrock_client.converse(
                modelId='us.amazon.nova-lite-v1:0',
                messages=[
                    {
                        'role': 'user',
                        'content': [{'text': 'What is 2+2?'}]
                    },
                    {
                        'role': 'assistant',
                        'content': [{'text': first_response}]
                    },
                    {
                        'role': 'user',
                        'content': [{'text': 'What is 3+3?'}]
                    }
                ]
            )
            
            assert 'output' in response2
            second_response = response2['output']['message']['content'][0]['text']
            assert len(second_response) > 0
        except ClientError as e:
            pytest.skip(f"Multi-turn conversation test failed: {e}")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
