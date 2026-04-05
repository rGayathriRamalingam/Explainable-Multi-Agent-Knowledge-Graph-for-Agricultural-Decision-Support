import { QueryResponse, ErrorResponse } from "../types";

const API_BASE = import.meta.env.VITE_API_BASE || "";

/** Read the stored JWT and return the Authorization header (or empty object). */
function authHeaders(): Record<string, string> {
  const token = localStorage.getItem("agri_auth_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * Check a fetch response. If 401, fire a global event so AuthContext can log
 * the user out cleanly; then throw.
 */
function checkStatus(response: Response, errorPrefix: string): void {
  if (response.status === 401) {
    window.dispatchEvent(new Event("agri:unauthorized"));
    throw new Error("Session expired – please sign in again");
  }
  if (!response.ok) {
    throw new Error(`${errorPrefix}: ${response.status}`);
  }
}

export async function queryAPI(text: string, outputLanguage: string = 'en'): Promise<QueryResponse> {
  const response = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
    },
    body: JSON.stringify({ text, language: outputLanguage }),
  });

  if (response.status === 401) {
    window.dispatchEvent(new Event("agri:unauthorized"));
    throw new Error("Session expired – please sign in again");
  }
  if (!response.ok) {
    const errorData: ErrorResponse = await response.json().catch(() => ({
      error: `HTTP ${response.status}: ${response.statusText}`,
    }));
    throw new Error(errorData.error || `HTTP ${response.status}`);
  }

  return response.json();
}

export async function getKnowledgeGraphData(
  nodeType?: string,
  limit: number = 100
): Promise<any> {
  const params = new URLSearchParams();
  if (nodeType) params.append('node_type', nodeType);
  params.append('limit', limit.toString());

  const response = await fetch(`${API_BASE}/kg/graph?${params}`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch KG data");
  return response.json();
}

export async function getDashboardStats(): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/stats`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch dashboard stats");
  return response.json();
}

export async function getTopCrops(limit: number = 10): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/top-crops?limit=${limit}`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch top crops");
  return response.json();
}

export async function getDiseaseAlerts(limit: number = 5): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/disease-alerts?limit=${limit}`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch disease alerts");
  return response.json();
}

export async function getLocations(limit: number = 10): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/locations?limit=${limit}`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch locations");
  return response.json();
}

export async function getSchemes(limit: number = 10): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/schemes?limit=${limit}`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch schemes");
  return response.json();
}

export async function getAnalytics(): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/analytics`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch analytics");
  return response.json();
}

export async function getEntityStats(): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/entity-stats`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch entity stats");
  return response.json();
}

export async function getKGInsights(): Promise<any> {
  const response = await fetch(`${API_BASE}/dashboard/kg-insights`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch KG insights");
  return response.json();
}

export async function getKGNeighborhood(names: string[]): Promise<{
  nodes: { id: string; name: string; type: string; color: string }[];
  edges: { source: string; target: string; label: string }[];
  seed_names: string[];
}> {
  const response = await fetch(`${API_BASE}/kg/neighborhood`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ names }),
  });
  if (!response.ok) return { nodes: [], edges: [], seed_names: [] };
  return response.json();
}

/** Weather Advisory Types */
export interface WeatherAdvisory {
  type: 'success' | 'warning' | 'info';
  icon: string;
  message: string;
}

export interface WeatherForecastDay {
  day: string;
  date: string;
  icon: string;
  tempMax: number;
  tempMin: number;
  precipitation: number;
}

export interface WeatherData {
  location: {
    latitude: number;
    longitude: number;
    timezone: string;
  };
  current: {
    temperature: number;
    humidity: number;
    precipitation: number;
    windSpeed: number;
    condition: string;
    icon: string;
  };
  forecast: WeatherForecastDay[];
  advisories: WeatherAdvisory[];
  lastUpdated: string;
}

export async function transcribeAudio(audioBlob: Blob, language: string = 'en'): Promise<string> {
  const formData = new FormData();
  formData.append('audio', audioBlob, 'recording.wav');
  formData.append('language', language);
  const response = await fetch(`${API_BASE}/transcribe`, {
    method: 'POST',
    headers: { ...authHeaders() },
    body: formData,
  });
  checkStatus(response, 'Transcription failed');
  const data = await response.json();
  return data.text || '';
}

export async function getWeatherAdvisory(lat: number, lon: number): Promise<WeatherData> {
  const response = await fetch(`${API_BASE}/weather/advisory?lat=${lat}&lon=${lon}`, {
    method: "GET",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to fetch weather data");
  return response.json();
}

export async function deleteMyAccount(): Promise<void> {
  const response = await fetch(`${API_BASE}/auth/me`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json", ...authHeaders() },
  });

  checkStatus(response, "Failed to delete account");
}
