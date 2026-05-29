"""
hy_client.py

Blender-side HTTP client that calls the HY-Motion inference server.
Handles server communication, error translation, and response parsing.
"""

import requests
import os

DEFAULT_SERVER_URL = "http://localhost:5002"
DEFAULT_TIMEOUT = 600  # 10 minutes for generation

class HYClientError(Exception):
    """Base exception for HY client errors."""
    pass

class ServerNotRunningError(HYClientError):
    """Raised when the inference server is not reachable."""
    pass

class ServerError(HYClientError):
    """Raised when the server returns an error."""
    def __init__(self, message: str, status_code: int = None):
        super().__init__(message)
        self.status_code = status_code

class GenerationError(HYClientError):
    """Raised when animation generation fails."""
    pass

class HYClient:
    def __init__(self, server_url: str = None, timeout: int = None):
        self.server_url = server_url or os.environ.get("HY_SERVER_URL", DEFAULT_SERVER_URL)
        self.timeout = timeout or DEFAULT_TIMEOUT

    def is_server_ready(self) -> bool:
        """Check if the inference server is running and models are loaded."""
        try:
            resp = requests.get(f"{self.server_url}/health", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                return data.get("model_loaded", False)
            return False
        except requests.exceptions.ConnectionError:
            return False
        except requests.exceptions.Timeout:
            return False

    def get_models_status(self) -> dict:
        """Get model download status."""
        try:
            resp = requests.get(f"{self.server_url}/models", timeout=5)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.ConnectionError as e:
            raise ServerNotRunningError(
                f"Cannot connect to HY-Motion server at {self.server_url}. "
                "Start it with: cd blender_ai_animation/server && USE_HF_MODELS=0 HF_TOKEN=<token> python3 server.py --port 5002"
            ) from e

    def generate(self, prompt: str, duration_seconds: int = 3) -> str:
        """
        Send generation request to the HY-Motion server.
        Returns the path to the generated NPZ file.
        Raises appropriate errors on failure.
        """
        if not prompt or len(prompt.strip()) == 0:
            raise GenerationError("Prompt cannot be empty")

        if not self.is_server_ready():
            raise ServerNotRunningError(
                f"Cannot connect to HY-Motion server at {self.server_url}. "
                "Start it with: cd blender_ai_animation/server && USE_HF_MODELS=0 HF_TOKEN=<token> python3 server.py --port 5002"
            )

        try:
            resp = requests.post(
                f"{self.server_url}/generate",
                json={"prompt": prompt, "duration_seconds": duration_seconds},
                timeout=self.timeout,
            )

            if resp.status_code == 503:
                raise ServerError(
                    "Server is starting up. Please wait and try again.",
                    status_code=503
                )

            if resp.status_code != 200:
                error_detail = resp.json().get("detail", resp.text)
                raise ServerError(
                    f"Server error: {error_detail}",
                    status_code=resp.status_code
                )

            data = resp.json()
            npz_path = data.get("npz_path") or data.get("fbx_path")

            if not npz_path or not os.path.exists(npz_path):
                raise GenerationError(
                    f"Server returned invalid file path: {npz_path}"
                )

            return npz_path

        except requests.exceptions.ConnectionError as e:
            raise ServerNotRunningError(
                f"Cannot connect to HY-Motion server at {self.server_url}. "
                "Start it with: cd blender_ai_animation/server && USE_HF_MODELS=0 HF_TOKEN=<token> python3 server.py --port 5002"
            ) from e

        except requests.exceptions.Timeout as e:
            raise GenerationError(
                f"Generation timed out after {self.timeout}s. "
                "Try a shorter duration or check GPU memory."
            ) from e

        except requests.exceptions.JSONDecodeError as e:
            raise ServerError(
                f"Invalid response from server: {resp.text[:200]}",
                status_code=resp.status_code if resp else None
            ) from e

    def trigger_download(self, folder: str) -> dict:
        """Trigger model download via the server's download endpoint."""
        try:
            resp = requests.post(
                f"{self.server_url}/download",
                params={"folder": folder},
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.ConnectionError as e:
            raise ServerNotRunningError(
                f"Cannot connect to server at {self.server_url}"
            ) from e

    def get_generation_status(self) -> dict:
        """Poll for current generation progress."""
        try:
            resp = requests.get(f"{self.server_url}/generation_status", timeout=5)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.ConnectionError:
            return {"status": "unknown", "progress": 0}
        except requests.exceptions.Timeout:
            return {"status": "unknown", "progress": 0}
        except Exception as e:
            print(f"[HYClient] get_generation_status unexpected error: {e}")
            return {"status": "unknown", "progress": 0}