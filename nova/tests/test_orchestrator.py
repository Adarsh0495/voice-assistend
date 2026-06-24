import pytest
from nova.ai.orchestrator import LLMOrchestrator

@pytest.mark.asyncio
async def test_fallback_heuristic_matching():
    orchestrator = LLMOrchestrator()
    
    # Test open application
    res = orchestrator._fallback_response("open Chrome", None)
    assert res["action"] == "open_application"
    assert res["parameters"]["app_name"] == "chrome"

    # Test create folder
    res = orchestrator._fallback_response("create folder test-project", None)
    assert res["action"] == "create_folder"
    assert res["parameters"]["folder_path"] == "test-project"

    # Test run command
    res = orchestrator._fallback_response("run mvn clean install", None)
    assert res["action"] == "run_terminal_command"
    assert res["parameters"]["command"] == "mvn clean install"

    # Test show CPU status
    res = orchestrator._fallback_response("show CPU usage", None)
    assert res["action"] == "get_system_status"

    # Test slow laptop check
    res = orchestrator._fallback_response("why is my laptop slow", None)
    assert res["action"] == "analyze_slowness"

    # Test remember path
    res = orchestrator._fallback_response("remember my project path is /home/user/projects/resQ", None)
    assert res["action"] == "remember_path"
    assert res["parameters"]["path"] == "/home/user/projects/resQ"

    # Test heuristic greetings and status checks
    res_greet = orchestrator._heuristic_match("hi")
    assert res_greet is not None
    assert res_greet["action"] is None
    assert "hello" in res_greet["response"].lower() or "hey" in res_greet["response"].lower()

    res_status = orchestrator._heuristic_match("how are you")
    assert res_status is not None
    assert res_status["action"] is None
    assert "functioning" in res_status["response"].lower() or "amazing" in res_status["response"].lower() or "great" in res_status["response"].lower()

    res_name = orchestrator._heuristic_match("whats your name?")
    assert res_name is not None
    assert res_name["action"] is None
    assert "nova" in res_name["response"].lower()

@pytest.mark.asyncio
async def test_search_ddg_integration():
    from unittest.mock import AsyncMock, MagicMock, patch
    from nova.ai.search import search_ddg
    
    # 1. Test DDG Instant Answer API mock
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"AbstractText": "Paris is the capital of France."}
    
    mock_get_api = AsyncMock(return_value=mock_response)
    with patch("httpx.AsyncClient.get", mock_get_api):
        res = await search_ddg("what is the capital of france")
        assert res == "Paris is the capital of France."

    # 2. Test DDG HTML Scrape mock
    mock_html_response = MagicMock()
    mock_html_response.status_code = 200
    mock_html_response.text = '<html><body><a class="result__snippet">France Capital is Paris</a></body></html>'
    
    mock_empty_response = MagicMock()
    mock_empty_response.status_code = 200
    mock_empty_response.json.return_value = {}
    
    async def mock_get(url, *args, **kwargs):
        if "api.duckduckgo.com" in url:
            return mock_empty_response
        return mock_html_response

    mock_get_scrape = AsyncMock(side_effect=mock_get)
    with patch("httpx.AsyncClient.get", mock_get_scrape):
        res = await search_ddg("what is the capital of france")
        assert res == "France Capital is Paris"


@pytest.mark.asyncio
async def test_fetch_url_content():
    from unittest.mock import AsyncMock, MagicMock, patch
    from nova.ai.search import fetch_url_content

    # Mock a website response with title, scripts, styles, nav, and body text
    mock_html = """
    <html>
        <head>
            <title>Nova Test Page</title>
            <style>body { color: red; }</style>
            <script>console.log("hello");</script>
        </head>
        <body>
            <header>Header Info</header>
            <nav>Nav links</nav>
            <main>
                <h1>Welcome to Nova</h1>
                <p>Nova is a local voice assistant.</p>
            </main>
            <footer>Footer Info</footer>
        </body>
    </html>
    """
    mock_res = MagicMock()
    mock_res.status_code = 200
    mock_res.text = mock_html

    with patch("httpx.AsyncClient.get", AsyncMock(return_value=mock_res)):
        res = await fetch_url_content("https://example.com/test")
        
        # Verify title is extracted
        assert "Title: Nova Test Page" in res
        # Verify script/style/nav/header/footer content is removed
        assert "Header Info" not in res
        assert "console.log" not in res
        # Verify core content remains
        assert "Welcome to Nova" in res
        assert "Nova is a local voice assistant." in res


@pytest.mark.asyncio
async def test_orchestrator_url_detection():
    from unittest.mock import AsyncMock, patch
    orchestrator = LLMOrchestrator()

    # Stub the fetch_url_content function
    with patch("nova.ai.orchestrator.fetch_url_content", AsyncMock(return_value="Scraped text from example.com")) as mock_fetch, \
         patch("nova.ai.orchestrator.search_ddg", AsyncMock(return_value="")) as mock_ddg, \
         patch("nova.ai.orchestrator.LLMOrchestrator._stream_ollama") as mock_stream:
         
        # Setup mock stream generator
        async def mock_generator(*args, **kwargs):
            yield '{"action": null, "response": "This is a response."}'
        mock_stream.return_value = mock_generator()

        user_input = "Tell me about this website: https://example.com/article"
        await orchestrator.parse_command(user_input)

        # Verify fetch was called with the detected URL
        mock_fetch.assert_called_once_with("https://example.com/article")
        # Verify DDG search was bypassed
        mock_ddg.assert_not_called()


@pytest.mark.asyncio
async def test_orchestrator_spelling_integration():
    orchestrator = LLMOrchestrator()
    
    # Test that a typo-ridden query triggers the correct heuristic match instantly
    res = await orchestrator.parse_command("hey nova, turn on my blutooth")
    assert res is not None
    assert res["action"] == "set_bluetooth"
    assert res["parameters"]["enabled"] is True
    assert "Turning on Bluetooth" in res["response"]

def test_clean_search_query():
    from nova.ai.search import clean_search_query
    assert clean_search_query("what is the capital of France?") == "what is the capital of france"
    assert clean_search_query("Thank you, I am going to take care. So, what is the population in Kerala?") == "what is the population in kerala"
    assert clean_search_query("Hey Nova, do you know what the weather in Tokyo is?") == "what the weather in tokyo is"


