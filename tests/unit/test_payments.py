import unittest
from unittest.mock import patch, MagicMock

# Ajustar PYTHONPATH para encontrar el backend
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../../backend')))

class TestPayments(unittest.TestCase):
    
    @patch('modules.payments._load_config')
    def test_obtener_planes(self, mock_load_config):
        # Configurar mock
        mock_load_config.return_value = {
            "planes": {
                "plan1": {
                    "nombre": "Plan Básico",
                    "precio": 100.0
                }
            }
        }
        
        # Importar y ejecutar función bajo prueba
        from modules.payments import obtener_planes
        planes = obtener_planes()
        
        self.assertIn("plan1", planes)
        self.assertEqual(planes["plan1"]["nombre"], "Plan Básico")
        self.assertEqual(planes["plan1"]["precio"], 100.0)

if __name__ == '__main__':
    unittest.main()
