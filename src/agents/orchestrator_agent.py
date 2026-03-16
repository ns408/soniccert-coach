"""
Orchestrator Agent - Coordinates multi-agent system
Uses validated AWS Bedrock Converse API with tool use pattern
"""

from typing import Dict, Any, Optional, List, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
from src.agents.base import Agent
from src.circuit_breaker import CircuitBreaker
from src.config import config
from src.logger import get_logger


class OrchestratorAgent(Agent):
    """
    Orchestrator agent that coordinates other agents using tool use
    
    Implements the Bedrock Converse API tool use pattern from:
    - .hackathon/API_VALIDATION.md
    - AWS Bedrock Function Calling documentation
    
    Tools available:
    - generate_quiz: Call TutorAgent to generate quiz questions
    - grade_answer: Call GraderAgent to evaluate answers
    - get_weak_areas: Call MemoryAgent to identify weak topics
    - get_progress: Call MemoryAgent to get progress summary
    """
    
    def __init__(self, bedrock_client=None, tools: Optional[Dict[str, Callable]] = None):
        """
        Initialize orchestrator with tool definitions
        
        Args:
            bedrock_client: boto3 Bedrock Runtime client
            tools: Dictionary mapping tool names to callable functions
                   Example: {'generate_quiz': tutor_agent.generate_quiz, ...}
        """
        super().__init__(config.model_pro, bedrock_client)
        self.logger = get_logger("OrchestratorAgent")
        self.tools = tools or {}
        self.tool_config = self._build_tool_config()
        self.conversation_history = []
        self.circuit_breaker = CircuitBreaker(failure_threshold=3, timeout=60)

        self.logger.info("OrchestratorAgent initialized",
                        num_tools=len(self.tools),
                        model=config.model_pro)
    
    def _build_tool_config(self) -> Dict[str, Any]:
        """
        Build tool configuration for Bedrock Converse API
        
        Returns:
            Tool configuration dictionary with all registered tools
        """
        tools_spec = []
        
        # Define available tools
        tool_definitions = {
            'generate_quiz': {
                'description': 'Generate quiz questions on a specific topic',
                'inputSchema': {
                    'json': {
                        'type': 'object',
                        'properties': {
                            'topic': {
                                'type': 'string',
                                'description': 'Topic to generate quiz on (e.g., "Bedrock", "Lambda")'
                            },
                            'difficulty': {
                                'type': 'string',
                                'description': 'Difficulty level: Easy, Medium, or Hard',
                                'enum': ['Easy', 'Medium', 'Hard']
                            },
                            'num_questions': {
                                'type': 'integer',
                                'description': 'Number of questions to generate (1-10)',
                                'minimum': 1,
                                'maximum': 10
                            }
                        },
                        'required': ['topic']
                    }
                }
            },
            'grade_answer': {
                'description': 'Grade a user answer to a quiz question',
                'inputSchema': {
                    'json': {
                        'type': 'object',
                        'properties': {
                            'question': {
                                'type': 'string',
                                'description': 'The full quiz question text (must start with Q[number]:)'
                            },
                            'user_answer': {
                                'type': 'string',
                                'description': 'The user\'s answer (e.g. "A" or "B")'
                            },
                            'topic': {
                                'type': 'string',
                                'description': 'Topic of the question'
                            }
                        },
                        'required': ['question', 'user_answer', 'topic']
                    }
                }
            },
            'get_weak_areas': {
                'description': 'Get topics where the user has struggled most',
                'inputSchema': {
                    'json': {
                        'type': 'object',
                        'properties': {},
                        'required': []
                    }
                }
            },
            'get_progress': {
                'description': 'Get overall progress summary and statistics',
                'inputSchema': {
                    'json': {
                        'type': 'object',
                        'properties': {},
                        'required': []
                    }
                }
            },
            'explain_concept': {
                'description': 'Explain a concept in depth for the current exam',
                'inputSchema': {
                    'json': {
                        'type': 'object',
                        'properties': {
                            'concept': {
                                'type': 'string',
                                'description': 'Concept or term to explain'
                            },
                            'context': {
                                'type': 'string',
                                'description': 'Optional: related question or quiz context'
                            }
                        },
                        'required': ['concept']
                    }
                }
            },
            'get_hint': {
                'description': 'Get a hint for a quiz question without revealing the answer',
                'inputSchema': {
                    'json': {
                        'type': 'object',
                        'properties': {
                            'question': {
                                'type': 'string',
                                'description': 'The quiz question the student is stuck on'
                            },
                            'topic': {
                                'type': 'string',
                                'description': 'Topic of the question'
                            }
                        },
                        'required': ['question', 'topic']
                    }
                }
            }
        }
        
        # Build tool specs for registered tools only
        for tool_name in self.tools.keys():
            if tool_name in tool_definitions:
                tools_spec.append({
                    'toolSpec': {
                        'name': tool_name,
                        'description': tool_definitions[tool_name]['description'],
                        'inputSchema': tool_definitions[tool_name]['inputSchema']
                    }
                })
        
        return {
            'tools': tools_spec,
            'toolChoice': {'auto': {}}  # Let model decide when to use tools
        }
    
    def invoke(self, task: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Invoke orchestrator with a task
        
        Args:
            task: Task specification with 'type' and parameters
            context: Optional context information
            
        Returns:
            Result dictionary with orchestrator's response
        """
        task_type = task.get('type', 'unknown')
        self.logger.info("Invoking orchestrator task", task_type=task_type)
        
        try:
            if task['type'] == 'orchestrate_session':
                result = self._orchestrate_session(task, context)
            elif task['type'] == 'process_user_input':
                result = self._process_user_input(task, context)
            else:
                raise ValueError(f"Unknown task type: {task['type']}")
            
            self.logger.info("Task completed successfully", task_type=task_type, status="success")
            return result
        except Exception as e:
            self.logger.error("Task failed", task_type=task_type, error=str(e), status="error")
            raise
    
    def _orchestrate_session(self, task: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Orchestrate a tutoring session
        
        Args:
            task: Must contain 'user_level' and 'topic'
            context: Optional context
            
        Returns:
            Session orchestration result
        """
        user_level = task.get('user_level', 'Beginner')
        topic = task.get('topic', 'AWS Services')
        exam_name = task.get('exam_name', 'AWS Certified AI Practitioner')
        exam_code = task.get('exam_code', 'AIF-C01')
        quiz_mode = task.get('quiz_mode', 'sequential')

        self.logger.info("Orchestrating session", user_level=user_level, topic=topic,
                         quiz_mode=quiz_mode)

        quiz_mode_instruction = (
            "QUIZ MODE: one question at a time.\n"
            "- Present ONLY Q1 first. Wait for the user's answer before showing Q2.\n"
            "- After each answer, grade it, show the result (✓ or ✗), then present the next question.\n"
            "- Do not show more than one unanswered question at a time."
            if quiz_mode == 'sequential' else
            "QUIZ MODE: all questions at once.\n"
            "- Present all questions together. Wait for the user to answer all of them.\n"
            "- Then grade all answers and show results in one go."
        )

        system_prompt = f"""You are an expert tutor for the {exam_name} ({exam_code}) certification exam.

CRITICAL: When starting a session, you MUST immediately call the generate_quiz tool to create questions. Do NOT chat or introduce yourself first.

Your role is to:
1. Generate quiz questions using the generate_quiz tool
2. Evaluate user answers using the grade_answer tool
3. Track weak areas using get_weak_areas tool
4. Monitor progress using get_progress tool

{quiz_mode_instruction}

GRADING RULES (follow exactly):
- After grading, show one line per question: "Q1: ✓  Q2: ✗  Q3: ✓"
- Do NOT reveal the correct answer. Do NOT give explanations yet.
- If any were wrong, follow with: "Would you like me to explain any of the incorrect answers?"
- When the user asks for an explanation, call explain_concept with the relevant concept.

User Level: {user_level}
Current Topic: {topic}

Start by generating 3-5 quiz questions on {topic} at {user_level} difficulty level."""
        
        user_message = f"Start a tutoring session on {topic} for a {user_level} level student."
        
        return self._invoke_with_tools(system_prompt, user_message)
    
    def _process_user_input(self, task: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Process user input in an ongoing session
        
        Args:
            task: Must contain 'user_input'
            context: Optional context
            
        Returns:
            Processing result
        """
        user_input = task.get('user_input', '')
        exam_name = task.get('exam_name', 'AWS Certified AI Practitioner')
        exam_code = task.get('exam_code', 'AIF-C01')
        user_level = task.get('user_level', 'Beginner')
        topic = task.get('topic', 'AWS Services')
        quiz_mode = task.get('quiz_mode', 'sequential')

        self.logger.info("Processing user input", input_length=len(user_input))

        quiz_mode_instruction = (
            "QUIZ MODE: one question at a time.\n"
            "- Present ONLY Q1 first. Wait for the user's answer before showing Q2.\n"
            "- After each answer, grade it, show the result (✓ or ✗), then present the next question.\n"
            "- Do not show more than one unanswered question at a time."
            if quiz_mode == 'sequential' else
            "QUIZ MODE: all questions at once.\n"
            "- Present all questions together. Wait for the user to answer all of them.\n"
            "- Then grade all answers and show results in one go."
        )

        system_prompt = f"""You are an AI tutoring orchestrator for the {exam_name} ({exam_code}) certification exam.

Active session context:
- Exam: {exam_code}
- User level: {user_level}
- Current topic: {topic}

Use the available tools to help the student:
- Call generate_quiz to create questions when the user asks for questions or a quiz
- Call grade_answer to evaluate an answer the user has submitted
- Call get_weak_areas or get_progress to show statistics
- Call explain_concept to explain a topic in depth
- Call get_hint to give a hint without revealing the answer

{quiz_mode_instruction}

GRADING RULES (follow exactly):
- After grading, show one line per question: "Q1: ✓  Q2: ✗  Q3: ✓"
- Do NOT reveal the correct answer. Do NOT give explanations yet.
- If any were wrong, follow with: "Would you like me to explain any of the incorrect answers?"
- When the user asks for an explanation, call explain_concept with the relevant concept.

IMPORTANT: When the user asks for questions (e.g. "give me 5 questions", "quiz me", "5 min questions"),
you MUST call generate_quiz immediately and then present the returned questions to the user.
Do NOT ask the user to answer questions that haven't been shown yet."""
        
        try:
            result = self._invoke_with_tools(system_prompt, user_input)
            self.logger.info("User input processed successfully", result_type=result.get('type'))
            return result
        except Exception as e:
            self.logger.error("Failed to process user input", error=str(e))
            raise
    
    def _invoke_with_tools(self, system_prompt: str, user_message: str) -> Dict[str, Any]:
        """
        Invoke Bedrock with tool use capability
        
        Implements the tool use pattern from .hackathon/API_VALIDATION.md
        
        Args:
            system_prompt: System instructions
            user_message: User's message
            
        Returns:
            Result with tool calls executed or text response
        """
        self.logger.info("Invoking Bedrock with tools", 
                        message_length=len(user_message),
                        conversation_history_length=len(self.conversation_history))
        
        # Add to conversation history
        self.conversation_history.append({
            "role": "user",
            "content": [{"text": user_message}]
        })
        
        try:
            # Call Bedrock with tool config (circuit breaker for resilience)
            converse_kwargs = self._build_converse_kwargs(
                self.conversation_history, self.tool_config, system_prompt
            )
            response = self.circuit_breaker.call(
                self.bedrock.converse,
                **converse_kwargs
            )
            
            self.logger.debug("Bedrock response received", 
                            response_keys=list(response.keys()))
            
            # Parse response
            output_content = response['output']['message']['content']
            
            # Check for tool use — collect ALL tool use blocks (Bedrock requires
            # a toolResult for every toolUse in the same assistant turn)
            tool_use_items = [c for c in output_content if 'toolUse' in c]
            
            if tool_use_items:
                tool_names = [c['toolUse']['name'] for c in tool_use_items]
                self.logger.info("Tool use detected", tool_names=tool_names, count=len(tool_use_items))
                return self._handle_tool_use_batch(tool_use_items, output_content, system_prompt, user_message)
            
            # No tool use, return text response
            text_response = next((c['text'] for c in output_content if 'text' in c), None)

            # Strip internal <thinking>...</thinking> tags from model output
            if text_response:
                text_response = re.sub(r'<thinking>.*?</thinking>', '', text_response, flags=re.DOTALL).strip()
            
            self.logger.info("Text response generated", response_length=len(text_response) if text_response else 0)
            
            # Add assistant response to history
            self.conversation_history.append({
                "role": "assistant",
                "content": output_content
            })
            
            return {
                'type': 'text_response',
                'response': text_response,
                'tool_used': False
            }
        except Exception as e:
            self.logger.error("Bedrock invocation failed", error=str(e), error_type=type(e).__name__)
            raise
    
    def _handle_tool_use(self, tool_use: Dict[str, Any], output_content: List[Dict[str, Any]], 
                        system_prompt: str, user_message: str) -> Dict[str, Any]:
        """
        Handle tool use response from Bedrock
        
        Args:
            tool_use: Tool use specification from Bedrock
            output_content: Full output content from Bedrock
            system_prompt: System prompt for context
            user_message: Original user message
            
        Returns:
            Result with tool execution results
        """
        tool_name = tool_use['name']
        tool_args = tool_use['input'] or {}
        tool_use_id = tool_use['toolUseId']
        
        self.logger.info("Handling tool use", tool_name=tool_name, 
                        tool_args_keys=list(tool_args.keys()) if tool_args else [])
        
        # Map tools to agent names for visibility
        agent_names = {
            'generate_quiz': 'TutorAgent',
            'grade_answer': 'GraderAgent',
            'get_weak_areas': 'MemoryAgent',
            'get_progress': 'MemoryAgent',
            'explain_concept': 'ExplainAgent',
            'get_hint': 'HintAgent',
        }
        agent_name = agent_names.get(tool_name, 'Agent')

        # Execute tool — grader is pure Python (instant), suppress its progress prints
        show_progress = tool_name != 'grade_answer'
        if tool_name not in self.tools:
            tool_result = f"Error: Tool '{tool_name}' not registered"
            tool_status = 'error'
            self.logger.error("Tool not registered", tool_name=tool_name)
        else:
            try:
                if show_progress:
                    print(f"\n[{agent_name} working...]")
                self.logger.debug("Executing tool", tool_name=tool_name)
                tool_result = self.tools[tool_name](**tool_args)
                tool_status = 'success'
                if show_progress:
                    print(f"[{agent_name} complete]")
                self.logger.info("Tool executed successfully", tool_name=tool_name,
                                result_type=type(tool_result).__name__)
            except Exception as e:
                tool_result = f"Error executing {tool_name}: {str(e)}"
                tool_status = 'error'
                print(f"[{agent_name} error]")
                self.logger.error("Tool execution failed", tool_name=tool_name, error=str(e))
        
        # Add assistant response with tool use to history
        self.conversation_history.append({
            "role": "assistant",
            "content": output_content
        })
        
        # Add tool result to history
        self.conversation_history.append({
            "role": "user",
            "content": [{
                'toolResult': {
                    'toolUseId': tool_use_id,
                    'content': [{"text": str(tool_result)}],
                    'status': tool_status
                }
            }]
        })
        
        self.logger.debug("Continuing conversation with tool result", 
                         tool_status=tool_status,
                         conversation_length=len(self.conversation_history))
        
        try:
            # Continue conversation with tool result (circuit breaker for resilience)
            converse_kwargs = self._build_converse_kwargs(
                self.conversation_history, self.tool_config, system_prompt
            )
            response = self.circuit_breaker.call(
                self.bedrock.converse,
                **converse_kwargs
            )
            
            # Parse final response
            final_content = response['output']['message']['content']
            final_text = next((c['text'] for c in final_content if 'text' in c), None)

            # Strip internal <thinking>...</thinking> tags from model output
            if final_text:
                final_text = re.sub(r'<thinking>.*?</thinking>', '', final_text, flags=re.DOTALL).strip()

            self.logger.info("Final response generated after tool use", 
                            response_length=len(final_text) if final_text else 0)
            
            # Add final response to history
            self.conversation_history.append({
                "role": "assistant",
                "content": final_content
            })
            
            return {
                'type': 'tool_response',
                'tool_name': tool_name,
                'tool_args': tool_args,
                'tool_result': tool_result,
                'tool_status': tool_status,
                'response': final_text,
                'tool_used': True
            }
        except Exception as e:
            self.logger.error("Failed to continue conversation after tool use", error=str(e))
            raise

    def _handle_tool_use_batch(self, tool_use_items: List[Dict[str, Any]], output_content: List[Dict[str, Any]],
                               system_prompt: str, user_message: str) -> Dict[str, Any]:
        """
        Handle multiple tool use blocks in a single assistant turn.

        Bedrock requires a toolResult for every toolUse returned in the same
        assistant message. This method executes all tools and sends all results
        back in one user turn before continuing the conversation.
        """
        agent_names = {
            'generate_quiz': 'TutorAgent',
            'grade_answer': 'GraderAgent',
            'get_weak_areas': 'MemoryAgent',
            'get_progress': 'MemoryAgent',
            'explain_concept': 'ExplainAgent',
            'get_hint': 'HintAgent',
        }

        tool_results_content = []
        last_tool_name = None
        last_tool_args = {}
        last_tool_result = None
        last_tool_status = 'success'

        def _run_tool(item):
            tool_use = item['toolUse']
            tool_name = tool_use['name']
            tool_args = tool_use.get('input') or {}
            tool_use_id = tool_use['toolUseId']

            if tool_name not in self.tools:
                self.logger.error("Tool not registered", tool_name=tool_name)
                return tool_use_id, tool_name, tool_args, \
                    f"Error: Tool '{tool_name}' not registered", 'error'
            try:
                result = self.tools[tool_name](**tool_args)
                self.logger.info("Tool executed successfully", tool_name=tool_name)
                return tool_use_id, tool_name, tool_args, result, 'success'
            except Exception as e:
                self.logger.error("Tool execution failed", tool_name=tool_name, error=str(e))
                return tool_use_id, tool_name, tool_args, \
                    f"Error executing {tool_name}: {str(e)}", 'error'

        # Announce non-grader tools (those making Bedrock calls) before execution.
        # Grading is pure Python and instant — consolidated into a single inline status.
        grade_count = sum(1 for i in tool_use_items if i['toolUse']['name'] == 'grade_answer')
        non_grade_items = [i for i in tool_use_items if i['toolUse']['name'] != 'grade_answer']
        for item in non_grade_items:
            name = item['toolUse']['name']
            print(f"\n[{agent_names.get(name, 'Agent')} working...]")
        if grade_count:
            n_label = f"{grade_count} answer{'s' if grade_count > 1 else ''}"
            print(f"\n[Grading {n_label}...]", end='', flush=True)

        # Execute all tools in parallel — independent calls (e.g. batch grading) run concurrently.
        # Results are re-ordered to match the original tool_use_items sequence so Bedrock
        # receives toolResults in the same order as the toolUse blocks.
        max_workers = min(len(tool_use_items), 5)
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_run_tool, item): item for item in tool_use_items}
            results_by_id = {}
            for future in as_completed(futures):
                tool_use_id, tool_name, tool_args, tool_result, tool_status = future.result()
                results_by_id[tool_use_id] = (tool_name, tool_args, tool_result, tool_status)

        if grade_count:
            print(" done")
        for item in non_grade_items:
            uid = item['toolUse']['toolUseId']
            tname, _, _, tstatus = results_by_id[uid]
            suffix = 'complete' if tstatus == 'success' else 'error'
            print(f"[{agent_names.get(tname, 'Agent')} {suffix}]")

        for item in tool_use_items:
            tool_use_id = item['toolUse']['toolUseId']
            tool_name, tool_args, tool_result, tool_status = results_by_id[tool_use_id]
            tool_results_content.append({
                'toolResult': {
                    'toolUseId': tool_use_id,
                    'content': [{"text": str(tool_result)}],
                    'status': tool_status
                }
            })
            # Track last tool for return value (primary tool)
            last_tool_name = tool_name
            last_tool_args = tool_args
            last_tool_result = tool_result
            last_tool_status = tool_status

        # Add assistant turn (with all toolUse blocks) to history
        self.conversation_history.append({
            "role": "assistant",
            "content": output_content
        })

        # Add all toolResults in a single user turn
        self.conversation_history.append({
            "role": "user",
            "content": tool_results_content
        })

        self.logger.debug("Continuing conversation with batch tool results",
                         tool_count=len(tool_use_items),
                         conversation_length=len(self.conversation_history))

        try:
            converse_kwargs = self._build_converse_kwargs(
                self.conversation_history, self.tool_config, system_prompt
            )
            response = self.circuit_breaker.call(
                self.bedrock.converse,
                **converse_kwargs
            )

            final_content = response['output']['message']['content']
            final_text = next((c['text'] for c in final_content if 'text' in c), None)

            if final_text:
                final_text = re.sub(r'<thinking>.*?</thinking>', '', final_text, flags=re.DOTALL).strip()

            self.logger.info("Final response generated after batch tool use",
                            response_length=len(final_text) if final_text else 0)

            self.conversation_history.append({
                "role": "assistant",
                "content": final_content
            })

            return {
                'type': 'tool_response',
                'tool_name': last_tool_name,
                'tool_args': last_tool_args,
                'tool_result': last_tool_result,
                'tool_status': last_tool_status,
                'response': final_text,
                'tool_used': True
            }
        except Exception as e:
            self.logger.error("Failed to continue conversation after tool use", error=str(e))
            raise

    def _build_converse_kwargs(self, messages: List[Dict], tools: Dict, system_prompt: str) -> Dict[str, Any]:
        """Build kwargs for bedrock.converse(), conditionally adding guardrailConfig."""
        kwargs = {
            'modelId': self.model_id,
            'messages': messages,
            'system': [{'text': system_prompt}],
            'toolConfig': tools,
            'inferenceConfig': {'temperature': 0.7, 'maxTokens': 2000},
        }
        if config.guardrail_id:
            kwargs['guardrailConfig'] = {
                'guardrailIdentifier': config.guardrail_id,
                'guardrailVersion': config.guardrail_version,
            }
        return kwargs

    def register_tool(self, tool_name: str, tool_func: Callable) -> None:
        """
        Register a tool for use by the orchestrator
        
        Args:
            tool_name: Name of the tool
            tool_func: Callable function that implements the tool
        """
        self.logger.info("Registering tool", tool_name=tool_name)
        self.tools[tool_name] = tool_func
        # Rebuild tool config with new tool
        self.tool_config = self._build_tool_config()
        self.logger.debug("Tool registered and config rebuilt", 
                         total_tools=len(self.tools))
    
    def reset_conversation(self) -> None:
        """Reset conversation history for a new session"""
        self.logger.info("Resetting conversation history", 
                        previous_length=len(self.conversation_history))
        self.conversation_history = []
        self.logger.debug("Conversation history reset")
