/**
 * Cliente de API — RAG Jurídico
 * Interacciones HTTP con FastAPI
 */

const BASE_URL = window.location.origin.includes('localhost') 
  ? 'http://localhost:8000' 
  : window.location.origin;

export const ApiService = {
  /**
   * Obtiene la información general del sistema
   */
  async getInfo() {
    const response = await fetch(`${BASE_URL}/`);
    if (!response.ok) throw new Error('Error al obtener info del sistema');
    return response.json();
  },

  /**
   * Verifica el estado de salud de los servicios (FastAPI, Ollama, Qdrant)
   */
  async getHealth() {
    const response = await fetch(`${BASE_URL}/health`);
    if (!response.ok) throw new Error('Error al verificar estado de salud');
    return response.json();
  },

  /**
   * Lista el corpus legislativo disponible (leyes ingested)
   */
  async getCorpus() {
    const response = await fetch(`${BASE_URL}/corpus`);
    if (!response.ok) throw new Error('Error al cargar el corpus legislativo');
    return response.json();
  },

  /**
   * Realiza una consulta al RAG Jurídico
   * @param {string} pregunta 
   * @param {string} estado 
   * @param {string} nomenclatura 
   * @param {string} modo 
   */
  async realizarConsulta(pregunta, estado = null, nomenclatura = null, modo = 'corto') {
    const response = await fetch(`${BASE_URL}/consulta`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ pregunta, estado, nomenclatura, modo })
    });
    
    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || 'Error al procesar la consulta');
    }
    return response.json();
  },

  /**
   * Obtiene la lista de planes de Stripe editables
   */
  async getPlanes() {
    const response = await fetch(`${BASE_URL}/planes`);
    if (!response.ok) throw new Error('Error al cargar planes de Stripe');
    return response.json();
  },

  /**
   * Inicia el proceso de selección y compra de un plan con Stripe
   * @param {string} planId 
   */
  async iniciarCheckout(planId) {
    // 1. Seleccionar plan en backend para obtener la session_local ID
    const seleccionRes = await fetch(`${BASE_URL}/pago/seleccionar`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ plan_id: planId })
    });
    
    if (!seleccionRes.ok) {
      const errData = await seleccionRes.json().catch(() => ({}));
      throw new Error(errData.detail || 'Error al seleccionar plan');
    }
    
    const { session_id } = await seleccionRes.json();
    
    // 2. Obtener URL de Stripe Checkout
    const checkoutRes = await fetch(`${BASE_URL}/pago/stripe-checkout`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        // Opcional: headers simulados de Cloudflare si se requiere probar seguridad
        'cf-connecting-ip': '127.0.0.1',
        'cf-ray': 'simulated-local-ray-id'
      },
      body: JSON.stringify({ session_id })
    });
    
    if (!checkoutRes.ok) {
      const errData = await checkoutRes.json().catch(() => ({}));
      throw new Error(errData.detail || 'Error al crear la pasarela de pago');
    }
    
    return checkoutRes.json(); // { url: 'https://checkout.stripe.com/...' }
  }
};
