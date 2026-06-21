import json
import logging
import re
import time
from typing import Any, Dict, List, Tuple

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

import config
from agent_controller import BrowserController

logger = logging.getLogger("AgentPlanner")

class AgentPlanner:
    def __init__(self, api_key: str = "", model_name: str = ""):
        self.api_key = api_key or config.OPENAI_API_KEY
        self.model_name = model_name or config.OPENAI_MODEL_NAME
        self.has_llm = False
        
        if self.api_key:
            try:
                self.llm = ChatOpenAI(
                    model=self.model_name,
                    api_key=self.api_key,
                    temperature=0.1,
                    openai_api_base=config.OPENAI_API_BASE
                )
                self.has_llm = True
            except Exception as e:
                logger.error(f"Failed to initialize ChatOpenAI: {e}")
                
        if not self.has_llm:
            logger.warning("No OpenAI key found or initialization failed. Playwright will operate in dynamic simulation mode.")

    def parse_llm_response(self, text: str) -> Dict[str, Any]:
        """
        Extract JSON structure containing target actions from model responses.
        Handles formatting mistakes robustly.
        """
        # Try finding markdown code block
        json_match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1).strip())
            except Exception:
                pass
                
        # Try raw JSON parse
        try:
            return json.loads(text.strip())
        except Exception:
            pass
            
        # Regex heuristics for fallback parsing
        action_match = re.search(r'"action"\s*:\s*"([^"]+)"', text)
        target_match = re.search(r'"target"\s*:\s*"([^"]+)"', text)
        value_match = re.search(r'"value"\s*:\s*"([^"]+)"', text)
        answer_match = re.search(r'"answer"\s*:\s*"([^"]+)"', text)
        
        if action_match:
            action = action_match.group(1)
            parsed = {"action": action}
            if target_match:
                parsed["target"] = target_match.group(1)
            if value_match:
                parsed["value"] = value_match.group(1)
            if answer_match:
                parsed["answer"] = answer_match.group(1)
            return parsed
            
        # Complete fallback
        return {
            "thought": "I failed to generate a standard JSON action, so I am ending the loop.",
            "action": "complete",
            "answer": "Error parsing model generation: " + text[:200]
        }

    def run_step(
        self,
        goal: str,
        step_number: int,
        controller: BrowserController,
        history: List[str]
    ) -> Tuple[Dict[str, Any], str]:
        """
        Run a single reasoning step, querying the LLM to yield the next action.
        """
        if not self.has_llm:
            return self._run_simulated_step(goal, step_number, controller)
            
        current_url = controller.page.url
        elements_list = controller.get_interactive_elements()
        
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", (
                "You are an autonomous web browsing agent. Your goal is: '{goal}'\n\n"
                "You inspect pages, choose appropriate elements, and act. You MUST return a single "
                "valid JSON block wrapped in ```json ... ``` tags containing:\n"
                "- 'thought': Your logical reasoning for the next step\n"
                "- 'action': One of: 'navigate', 'click', 'type', 'press_enter', 'scroll', 'complete'\n"
                "- 'target': The element key ID inside brackets (e.g. '12') if clicking/typing\n"
                "- 'value': Target URL to navigate to, text to type, or scroll direction ('up'/'down')\n"
                "- 'answer': The final summary of your findings when using the 'complete' action\n\n"
                "Guidelines:\n"
                "1. If you are stuck or hit error blocks, try fallback actions (like scrolling or returning home).\n"
                "2. If you see search inputs, click them, type query values, and press enter.\n"
                "3. Make sure to complete the task within the action limits."
            )),
            ("user", (
                "Step Number: {step}\n"
                "Current URL: {url}\n"
                "Action History so far:\n{history}\n\n"
                "Interactive Elements on Current Page:\n"
                "{elements}\n\n"
                "Determine the next action. Output JSON:"
            ))
        ])

        history_str = "\n".join(history) if history else "No actions taken yet."
        chain = prompt_template | self.llm
        
        try:
            logger.info(f"Querying planner for step {step_number}...")
            response = chain.invoke({
                "goal": goal,
                "step": step_number,
                "url": current_url,
                "history": history_str,
                "elements": elements_list
            })
            
            action_payload = self.parse_llm_response(response.content)
            
            # Execute action
            action_type = action_payload.get("action", "")
            target = action_payload.get("target", "")
            val = action_payload.get("value", "")
            
            if action_type == "navigate":
                controller.navigate_to(val)
                result_desc = f"Navigated to {val}"
            elif action_type in ["click", "type", "press_enter", "scroll"]:
                result_desc = controller.execute_action(action_type, target, val)
            elif action_type == "complete":
                result_desc = f"Task completed: {action_payload.get('answer', '')}"
            else:
                result_desc = f"Invalid action choice '{action_type}'."
                
            return action_payload, result_desc
            
        except Exception as e:
            logger.error(f"Failed planner step execution: {e}")
            return {
                "thought": "I encountered an error. Ending loop.",
                "action": "complete",
                "answer": f"Error running LLM step: {e}"
            }, f"Error: {e}"

    def _run_simulated_step(
        self,
        goal: str,
        step_number: int,
        controller: BrowserController
    ) -> Tuple[Dict[str, Any], str]:
        """
        Simulate page navigation actions to demo application features offline without API keys.
        """
        time.sleep(1.5)  # Simulate latency
        
        if step_number == 1:
            url = "https://www.wikipedia.org"
            controller.navigate_to(url)
            return {
                "thought": "Initializing target search and navigating to Wikipedia main page.",
                "action": "navigate",
                "value": url
            }, f"Navigated to {url}"
            
        elif step_number == 2:
            # Simulate searching AI
            controller.get_interactive_elements()
            # Try to find input search box
            target_key = "1"
            for k, el in controller.elements.items():
                if el["tagName"] in ["input", "textarea"] or "search" in el["text"].lower():
                    target_key = k
                    break
                    
            value = "Artificial Intelligence"
            controller.execute_action("type", target_key, value)
            return {
                "thought": f"Search input focused. Typing query '{value}' in target [{target_key}].",
                "action": "type",
                "target": target_key,
                "value": value
            }, f"Typed '{value}' into search field."
            
        elif step_number == 3:
            controller.execute_action("press_enter", "")
            return {
                "thought": "Submitting search query by pressing Enter.",
                "action": "press_enter"
            }, "Pressed Enter."
            
        else:
            ans = "Artificial Intelligence (AI) is intelligence-perceiving, synthesizing, and inferring information demonstrated by machines."
            return {
                "thought": "Target summaries found on Wikipedia. Terminating browser task successfully.",
                "action": "complete",
                "answer": ans
            }, f"Completed: {ans}"
            
# Helper import
