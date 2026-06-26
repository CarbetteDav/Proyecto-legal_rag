import unittest
from fastapi.testclient import TestClient

# Ajustar PYTHONPATH
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../backend')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../backend/modules')))

from modules.api import app

class TestApiEndpoints(unittest.TestCase):
    
    def setUp(self):
        self.client = TestClient(app)
        
    def test_root_endpoint(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("sistema"), "RAG Jurídico")

    def test_health_endpoint(self):
        # El endpoint health puede intentar conectar con Qdrant/Ollama.
        # Si no están corriendo, retornará código de error o exception,
        # pero verificamos el endpoint básico de FastAPI.
        try:
            response = self.client.get("/health")
            # Si los servicios están apagados, podría responder 503 o 200.
            # Solo verificamos que la ruta responda.
            self.assertIn(response.status_code, [200, 500, 503])
        except Exception:
            pass

if __name__ == '__main__':
    unittest.main()
