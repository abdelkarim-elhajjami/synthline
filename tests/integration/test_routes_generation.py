import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
from api import app
from dependencies import get_dependencies

client = TestClient(app)

@pytest.fixture
def mock_deps():
    """Create a mock for dependencies."""
    deps = MagicMock()
    deps.promptline = MagicMock()
    deps.generator = MagicMock()
    deps.system_ctx = MagicMock()
    deps.logger = MagicMock()
    
    return deps

@pytest.fixture(autouse=True)
def override_deps(mock_deps):
    """Override the global dependency with our mock."""
    app.dependency_overrides[get_dependencies] = lambda: mock_deps
    yield
    app.dependency_overrides = {}

def test_instantiate_prompts_success(mock_deps):
    """Test instantiating the initial prompts, one per request."""
    # Arrange
    parameters = {
        "generator": {"llm": "gpt-4"}, 
        "samples_per_prompt": 1,
    }
    expected_prompts = [
        {"request": parameters, "prompt": "Generated Prompt"}
    ]
    mock_deps.promptline.instantiate_prompts.return_value = expected_prompts
    
    # Act
    response = client.post("/api/instantiate-prompts", json={"parameters": parameters})
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["prompts"] == expected_prompts
    mock_deps.promptline.instantiate_prompts.assert_called_once()

def test_generate_start_success(mock_deps):
    """Test starting a generation task."""
    # Arrange
    connection_id = "test-conn-123"
    parameters = {
        "generator": {"llm": "gpt-4"},
        "target_texts": 10,
        "samples_per_prompt": 2,
    }
    
    # Mock WebSocket connection existence
    mock_socket = MagicMock()
    mock_deps.system_ctx.get_connection.return_value = mock_socket
    
    # Act
    with patch("asyncio.create_task") as mock_create_task:
        def _consume_task(coro):
            coro.close()
            return MagicMock()
        mock_create_task.side_effect = _consume_task
        response = client.post(
            "/api/generate-texts", 
            json={"parameters": parameters, "connection_id": connection_id}
        )
        
        # Assert
        assert response.status_code == 200
        assert response.json()["status"] == "generation_started"
        assert response.json()["connection_id"] == connection_id
        assert isinstance(response.json()["operation_id"], str)
        
        # Check that the background task was scheduled
        mock_create_task.assert_called_once()

def test_generate_missing_websocket(mock_deps):
    """Test that generation fails if WebSocket isn't connected."""
    # Arrange
    mock_deps.system_ctx.get_connection.return_value = None
    
    # Act
    response = client.post(
        "/api/generate-texts", 
        json={"parameters": {}, "connection_id": "missing-id"}
    )
    
    # Assert
    assert response.status_code == 400
    assert "WebSocket connection not found" in response.json()["detail"]

def test_instantiate_prompts_rejects_missing_parameters():
    """A request body without parameters is rejected (422)."""
    # Act
    response = client.post("/api/instantiate-prompts", json={}) # Missing 'parameters'
    
    # Assert
    assert response.status_code == 422

def test_optimize_prompts_start_success(mock_deps):
    """Test starting an optimization task."""
    # Arrange
    connection_id = "test-opt-conn-123"
    parameters = {"pace_iterations": 2, "samples_per_prompt": 1}
    
    # Mock WebSocket existence
    mock_socket = MagicMock()
    mock_deps.system_ctx.get_connection.return_value = mock_socket
    
    # Act
    with patch("asyncio.create_task") as mock_create_task:
        def _consume_task(coro):
            coro.close()
            return MagicMock()
        mock_create_task.side_effect = _consume_task
        response = client.post(
            "/api/optimize-prompts",
            json={
                "parameters": parameters, 
                "connection_id": connection_id,
                "api_keys": {}
            }
        )
        
        # Assert
        assert response.status_code == 200
        assert response.json()["status"] == "optimization_started"
        assert isinstance(response.json()["operation_id"], str)
        
        # Check that the background task was scheduled
        mock_create_task.assert_called_once()

def test_optimize_prompts_no_ws(mock_deps):
    """Test optimization failure when WebSocket is missing."""
    # Arrange
    mock_deps.system_ctx.get_connection.return_value = None
    
    # Act
    response = client.post(
        "/api/optimize-prompts",
        json={
            "parameters": {}, 
            "connection_id": "missing-id",
            "api_keys": {}
        }
    )
    
    # Assert
    assert response.status_code == 400
    assert "WebSocket connection not found" in response.json()["detail"]
