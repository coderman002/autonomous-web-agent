from unittest.mock import MagicMock, patch

from agent_controller import BrowserController
from planner import AgentPlanner


def test_browser_controller_init():
    """Test BrowserController creation and defaults."""
    controller = BrowserController()
    assert controller.playwright is None
    assert controller.browser is None
    assert controller.page is None
    assert controller.elements == {}


def test_planner_response_parsing():
    """Test LLM response parser formats and cleanups."""
    planner = AgentPlanner(api_key="")
    
    # Test valid JSON
    valid_resp = '```json\n{"thought": "test", "action": "click", "target": "3"}\n```'
    parsed = planner.parse_llm_response(valid_resp)
    assert parsed["action"] == "click"
    assert parsed["target"] == "3"
    
    # Test raw JSON
    raw_resp = '{"action": "navigate", "value": "https://example.com"}'
    parsed = planner.parse_llm_response(raw_resp)
    assert parsed["action"] == "navigate"
    assert parsed["value"] == "https://example.com"
    
    # Test fallback extraction
    fallback_resp = 'I decide to call the "action":"type" with "target":"5" and "value":"search term"'
    parsed = planner.parse_llm_response(fallback_resp)
    assert parsed["action"] == "type"
    assert parsed["target"] == "5"
    assert parsed["value"] == "search term"


def test_simulated_planning_loop():
    """Test simulated steps executed in offline mode."""
    planner = AgentPlanner(api_key="")
    assert planner.has_llm is False
    
    mock_controller = MagicMock()
    mock_controller.elements = {"1": {"tagName": "input", "text": "search", "rect": {"x": 0, "y": 0, "width": 10, "height": 10}}}
    
    # Step 1 simulation
    action, desc = planner._run_simulated_step("Search Wikipedia", 1, mock_controller)
    assert action["action"] == "navigate"
    mock_controller.navigate_to.assert_called_once_with("https://www.wikipedia.org")
    
    # Step 2 simulation
    mock_controller.get_interactive_elements.return_value = "[1] <input> 'search'"
    action, desc = planner._run_simulated_step("Search Wikipedia", 2, mock_controller)
    assert action["action"] == "type"
    assert action["value"] == "Artificial Intelligence"
    
    # Step 4 simulation
    action, desc = planner._run_simulated_step("Search Wikipedia", 4, mock_controller)
    assert action["action"] == "complete"
    assert "Artificial Intelligence" in action["answer"]


@patch("planner.ChatOpenAI")
def test_llm_planner_step(mock_chat_openai):
    """Test LLM-driven planning step execution with mocked responses."""
    # Configure mock instance
    mock_llm_instance = MagicMock()
    mock_chat_openai.return_value = mock_llm_instance
    
    mock_llm_response = MagicMock()
    mock_llm_response.content = '```json\n{"thought": "Searching Google", "action": "click", "target": "2"}\n```'
    mock_llm_instance.invoke.return_value = mock_llm_response
    mock_llm_instance.return_value = mock_llm_response
    
    planner = AgentPlanner(api_key="fake-key")
    assert planner.has_llm is True
    
    mock_controller = MagicMock()
    mock_controller.page.url = "https://www.google.com"
    mock_controller.get_interactive_elements.return_value = "[2] <button> 'Google Search'"
    mock_controller.execute_action.return_value = "Clicked element [2]"
    
    action, outcome = planner.run_step("Search something", 1, mock_controller, [])
    
    assert action["action"] == "click"
    assert action["target"] == "2"
    assert "Clicked element [2]" in outcome
