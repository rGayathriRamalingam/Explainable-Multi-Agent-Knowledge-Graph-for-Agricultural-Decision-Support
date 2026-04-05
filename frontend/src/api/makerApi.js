import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

const makerApi = {
  query: async (queryText, language = 'en') => {
    const response = await axios.post(`${API_BASE_URL}/query`, {
      text: queryText,
      language: language
    });
    return response.data;
  },

  transcribe: async (audioBlob, language = 'en') => {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.wav');
    formData.append('language', language);
    
    const response = await axios.post(`${API_BASE_URL}/transcribe`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    });
    return response.data;
  },

  getStats: async () => {
    const response = await axios.get(`${API_BASE_URL}/dashboard/stats`);
    return response.data;
  },

  getTopCrops: async (limit = 10) => {
    const response = await axios.get(`${API_BASE_URL}/dashboard/top-crops?limit=${limit}`);
    return response.data;
  },

  getDiseaseAlerts: async (limit = 5) => {
    const response = await axios.get(`${API_BASE_URL}/dashboard/disease-alerts?limit=${limit}`);
    return response.data;
  },

  getKGGraph: async (nodeType = null, limit = 100) => {
    const params = new URLSearchParams();
    if (nodeType) params.append('node_type', nodeType);
    params.append('limit', limit);
    
    const response = await axios.get(`${API_BASE_URL}/kg/graph?${params}`);
    return response.data;
  }
};

export default makerApi;
