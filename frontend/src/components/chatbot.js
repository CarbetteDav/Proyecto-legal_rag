import { ApiService } from '../services/api.js';

export class ChatbotComponent {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.corpus = [];
    this.selectedEstado = null;
    this.selectedNomenclatura = null;
    this.messages = [];
    
    if (this.container) {
      this.init();
    }
  }

  async init() {
    this.render();
    this.setupEventListeners();
    await this.loadCorpus();
  }

  render() {
    this.container.className = 'glass-panel chat-console-wrapper';
    this.container.innerHTML = `
      <div class="chat-header">
        <div class="chat-status">
          <span class="status-dot"></span>
          <span>RAG Jurídico (Gemma 3)</span>
        </div>
        <select class="chat-corpus-selector" id="corpus-selector">
          <option value="">Filtro: Todo el Corpus</option>
        </select>
      </div>
      
      <div class="chat-messages" id="chat-messages-container">
        <div class="message bot">
          ¡Hola! Soy tu asistente legal local. Puedo ayudarte a realizar consultas y encontrar información en las leyes federales o locales ingestadas en el corpus. ¿Qué duda deseas resolver hoy?
        </div>
      </div>
      
      <div class="chat-input-area">
        <form class="chat-form" id="chat-form">
          <input 
            type="text" 
            class="chat-input" 
            id="chat-input-field" 
            placeholder="Pregúntame algo sobre la legislación mexicana..." 
            autocomplete="off" 
            required
          />
          <button type="submit" class="btn btn-primary" id="chat-submit-btn">
            Enviar
          </button>
        </form>
      </div>
    `;
  }

  setupEventListeners() {
    const form = this.container.querySelector('#chat-form');
    const input = this.container.querySelector('#chat-input-field');
    const selector = this.container.querySelector('#corpus-selector');
    
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      
      input.value = '';
      await this.sendMessage(text);
    });

    selector.addEventListener('change', (e) => {
      const val = e.target.value;
      if (!val) {
        this.selectedEstado = null;
        this.selectedNomenclatura = null;
      } else {
        const [estado, nomenclatura] = val.split(':');
        this.selectedEstado = estado;
        this.selectedNomenclatura = nomenclatura;
      }
    });
  }

  async loadCorpus() {
    const selector = this.container.querySelector('#corpus-selector');
    try {
      const res = await ApiService.getCorpus();
      // Esperamos { "corpus": [ { "nomenclatura": "CPEUM", "estado": "federal", "paginas": 150 }, ... ] }
      this.corpus = res.corpus || [];
      
      this.corpus.forEach(item => {
        const opt = document.createElement('option');
        opt.value = `${item.estado}:${item.nomenclatura}`;
        opt.textContent = `${item.nomenclatura} (${item.estado.toUpperCase()})`;
        selector.appendChild(opt);
      });
    } catch (err) {
      console.error('Error al cargar corpus:', err);
    }
  }

  appendMessage(text, sender, citations = []) {
    const messagesContainer = this.container.querySelector('#chat-messages-container');
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender}`;
    msgDiv.textContent = text;

    if (citations && citations.length > 0) {
      const citationsDiv = document.createElement('div');
      citationsDiv.className = 'citations';
      citationsDiv.innerHTML = `<strong>Citas:</strong> ` + 
        citations.map(c => `<span class="citation-tag">${c}</span>`).join(' ');
      msgDiv.appendChild(citationsDiv);
    }

    messagesContainer.appendChild(msgDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  async sendMessage(text) {
    // 1. Mostrar mensaje del usuario
    this.appendMessage(text, 'user');
    
    // 2. Mostrar estado de cargando
    const submitBtn = this.container.querySelector('#chat-submit-btn');
    const originalBtnText = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<div class="loading-spinner"></div>';
    
    try {
      const res = await ApiService.realizarConsulta(
        text, 
        this.selectedEstado, 
        this.selectedNomenclatura,
        'corto'
      );
      // Esperamos { "respuesta": "...", "citas": [...], "valido": true }
      this.appendMessage(res.respuesta, 'bot', res.citas);
    } catch (err) {
      this.appendMessage(`Error: ${err.message}`, 'bot');
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = originalBtnText;
    }
  }
}
