import { useState, useEffect } from 'react';
import { getSchemes, getAnalytics, getEntityStats, getKGInsights, getWeatherAdvisory } from '../services/api';
import KnowledgeGraphViz from './KnowledgeGraphViz';
import './DashboardViews.css';

// Query History View
export function QueryHistoryView({ recentQueries = [], onQueryClick }: { recentQueries?: string[]; onQueryClick?: (query: string) => void }) {
  return (
    <div className="view-container">
      <div className="view-header">
        <h2>Query History</h2>
        <span style={{ fontSize: '0.9rem', color: '#888' }}>{recentQueries.length} saved queries for this account</span>
      </div>
      {recentQueries.length === 0 ? (
        <div className="no-data-message">No queries yet in this session. Go to Query Assistant to ask a question.</div>
      ) : (
        <div className="history-grid">
          {recentQueries.slice().reverse().map((query, idx) => (
            <div
              key={idx}
              className="history-card"
              style={{ cursor: 'pointer' }}
              onClick={() => onQueryClick?.(query)}
            >
              <div className="history-header">
                <span className="intent-tag">QUERY</span>
                <span className="history-time">#{recentQueries.length - idx}</span>
              </div>
              <p className="history-query">{query}</p>
              <div className="history-footer">
                <span className="status-badge success">✓ Completed</span>
                <span style={{ fontSize: '0.8rem', color: '#4caf50', cursor: 'pointer' }}>Click to re-run →</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// Knowledge Graph View
export function KnowledgeGraphView() {
  return (
    <div className="view-container kg-view">
      <KnowledgeGraphViz limit={750} />
    </div>
  );
}

// Analytics Dashboard
export function AnalyticsView() {
  const [analytics, setAnalytics] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadAnalytics = async () => {
      try {
        const data = await getAnalytics();
        setAnalytics(data);
      } catch (error) {
        console.error('Failed to load analytics:', error);
      } finally {
        setLoading(false);
      }
    };
    loadAnalytics();
  }, []);

  return (
    <div className="view-container">
      <div className="view-header">
        <h2>Knowledge Graph Analytics</h2>
        <button className="action-btn primary" onClick={() => window.location.reload()}>Refresh</button>
      </div>
      {loading ? (
        <div className="loading-message">Loading analytics data...</div>
      ) : analytics ? (
        <div className="analytics-grid">
          <div className="metric-card large">
            <div className="metric-header">
              <span className="metric-icon">📊</span>
              <span className="metric-label">Total Entities</span>
            </div>
            <div className="metric-value">{analytics.summary?.total_nodes?.toLocaleString() || 0}</div>
            <div className="metric-change neutral">{analytics.summary?.entity_types || 0} entity types</div>
          </div>
          <div className="metric-card">
            <div className="metric-header">
              <span className="metric-icon">🔗</span>
              <span className="metric-label">Relationships</span>
            </div>
            <div className="metric-value">{analytics.summary?.total_relationships?.toLocaleString() || 0}</div>
            <div className="metric-change neutral">{analytics.summary?.relationship_types || 0} types</div>
          </div>
          <div className="metric-card">
            <div className="metric-header">
              <span className="metric-icon">🌾</span>
              <span className="metric-label">Top Crop Yield</span>
            </div>
            <div className="metric-value">{analytics.top_crops?.[0]?.yield || 0} kg/ha</div>
            <div className="metric-change positive">{(analytics.top_crops?.[0]?.name || 'N/A').replace(/_Var_\d+$/, '')}</div>
          </div>
          <div className="metric-card">
            <div className="metric-header">
              <span className="metric-icon">📍</span>
              <span className="metric-label">Avg Crops/Location</span>
            </div>
            <div className="metric-value">{analytics.location_stats?.avg_crops_per_location?.toFixed(1) || 0}</div>
            <div className="metric-change neutral">Max: {analytics.location_stats?.max_crops || 0}</div>
          </div>
          <div className="metric-card wide">
            <h3>Top 5 High-Yield Crops</h3>
            <div className="query-list">
              {analytics.top_crops?.map((crop: any, idx: number) => (
                <div key={idx} className="query-item">
                  <span className="query-rank">#{idx + 1}</span>
                  <span className="query-text">{crop.name.replace(/_Var_\d+$/, '')}</span>
                  <span className="query-count">{crop.yield} kg/ha</span>
                </div>
              ))}
              {(!analytics.top_crops || analytics.top_crops.length === 0) && (
                <div className="no-data-message">No crop yield data available</div>
              )}
            </div>
          </div>

        </div>
      ) : (
        <div className="no-data-message">Unable to load analytics data</div>
      )}
    </div>
  );
}

// Agent Monitor View
export function AgentMonitorView() {
  const [agentStats, setAgentStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadAgentStats = async () => {
      try {
        const data = await getEntityStats();
        setAgentStats(data);
      } catch (error) {
        console.error('Failed to load agent stats:', error);
      } finally {
        setLoading(false);
      }
    };
    loadAgentStats();
  }, []);

  return (
    <div className="view-container">
      <div className="view-header">
        <h2>Domain Agent Data Coverage</h2>
        <div className="system-health">
          <span className="health-dot online"></span>
          <span>{agentStats?.agents?.filter((a: any) => a.status === 'active').length || 0} agents with data</span>
        </div>
      </div>
      {loading ? (
        <div className="loading-message">Loading agent statistics...</div>
      ) : agentStats?.agents ? (
        <div className="agents-grid">
          {agentStats.agents.filter((agent: any) => agent.agent !== 'Season Agent' && agent.agent !== 'Scheme Agent').map((agent: any) => (
            <div key={agent.agent} className="agent-card">
              <div className="agent-header">
                <h3>{agent.agent}</h3>
                <span className={`agent-status ${agent.status}`}>{agent.status}</span>
              </div>
              <div className="agent-stats">
                <div className="agent-stat">
                  <span className="stat-label">Entities</span>
                  <span className="stat-value">{agent.total_entities?.toLocaleString()}</span>
                </div>
                <div className="agent-stat">
                  <span className="stat-label">Relationships</span>
                  <span className="stat-value">{agent.total_relationships?.toLocaleString()}</span>
                </div>
                <div className="agent-stat">
                  <span className="stat-label">Data Quality</span>
                  <span className="stat-value">{agent.completeness_pct?.toFixed(0)}%</span>
                </div>
              </div>
              <div className="agent-activity">
                <div className="activity-info">
                  <span style={{ fontSize: '0.85rem', color: '#666' }}>Domain: {agent.domain}</span>
                  <span style={{ fontSize: '0.85rem', color: '#666' }}>Avg Properties: {agent.avg_properties?.toFixed(1)}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="no-data-message">Unable to load agent statistics</div>
      )}
    </div>
  );
}

// Insights View
export function InsightsView() {
  const [insights, setInsights] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadInsights = async () => {
      try {
        const data = await getKGInsights();
        setInsights(data.insights || []);
      } catch (error) {
        console.error('Failed to load insights:', error);
      } finally {
        setLoading(false);
      }
    };
    loadInsights();
  }, []);

  return (
    <div className="view-container">
      <div className="view-header">
        <h2>Knowledge Graph Insights</h2>
        <button className="action-btn primary" onClick={() => window.location.reload()}>Refresh</button>
      </div>
      {loading ? (
        <div className="loading-message">Analyzing Knowledge Graph patterns...</div>
      ) : (
        <div className="insights-list">
          {insights.filter((insight) => insight.title !== 'Government Scheme Database').map((insight, idx) => (
            <div key={idx} className={`insight-card ${insight.type}`}>
              <span className="insight-icon">{insight.icon}</span>
              <div className="insight-content">
                <h3>{insight.title}</h3>
                <p>{insight.description}</p>
                <span className="insight-time">Priority: {insight.priority} | Real-time KG analysis</span>
              </div>
            </div>
          ))}
          {insights.length === 0 && (
            <div className="no-data-message">
              No insights available. Knowledge Graph is being analyzed.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// Weather Advisory View
// Tamil translations for weather
const weatherTranslations: Record<string, Record<string, string>> = {
  en: {
    title: 'Weather Advisory',
    forecast: '7-Day Forecast',
    advisory: 'Agricultural Advisory',
    humidity: 'Humidity',
    wind: 'Wind',
    rainfall: 'Rainfall',
    lastUpdated: 'Last updated',
    requestingLocation: 'Requesting location access...',
    fetchingWeather: 'Fetching weather data...',
    tryAgain: 'Try Again',
    locationDenied: 'Location access denied. Please enable location permissions to see weather advisories.',
    locationUnavailable: 'Location unavailable. Please try again.',
    locationError: 'Could not get your location. Please try again.',
    geoNotSupported: 'Geolocation is not supported by your browser',
    // Weather conditions
    'Clear sky': 'Clear sky',
    'Mainly clear': 'Mainly clear',
    'Partly cloudy': 'Partly cloudy',
    'Overcast': 'Overcast',
    'Fog': 'Fog',
    'Light drizzle': 'Light drizzle',
    'Moderate drizzle': 'Moderate drizzle',
    'Dense drizzle': 'Dense drizzle',
    'Slight rain': 'Slight rain',
    'Moderate rain': 'Moderate rain',
    'Heavy rain': 'Heavy rain',
    'Slight snow': 'Slight snow',
    'Moderate snow': 'Moderate snow',
    'Heavy snow': 'Heavy snow',
    'Thunderstorm': 'Thunderstorm',
    // Days
    'Sun': 'Sun', 'Mon': 'Mon', 'Tue': 'Tue', 'Wed': 'Wed', 'Thu': 'Thu', 'Fri': 'Fri', 'Sat': 'Sat',
  },
  ta: {
    title: 'வானிலை ஆலோசனை',
    forecast: '7 நாள் முன்னறிவிப்பு',
    advisory: 'விவசாய ஆலோசனை',
    humidity: 'ஈரப்பதம்',
    wind: 'காற்று',
    rainfall: 'மழை',
    lastUpdated: 'கடைசியாக புதுப்பிக்கப்பட்டது',
    requestingLocation: 'இருப்பிடத்தை கோருகிறது...',
    fetchingWeather: 'வானிலை தரவைப் பெறுகிறது...',
    tryAgain: 'மீண்டும் முயற்சிக்கவும்',
    locationDenied: 'இருப்பிட அணுகல் மறுக்கப்பட்டது. வானிலை ஆலோசனைகளைப் பார்க்க இருப்பிட அனுமதிகளை இயக்கவும்.',
    locationUnavailable: 'இருப்பிடம் கிடைக்கவில்லை. மீண்டும் முயற்சிக்கவும்.',
    locationError: 'உங்கள் இருப்பிடத்தைப் பெற முடியவில்லை. மீண்டும் முயற்சிக்கவும்.',
    geoNotSupported: 'உங்கள் உலாவியில் Geolocation ஆதரிக்கப்படவில்லை',
    // Weather conditions in Tamil
    'Clear sky': 'தெளிவான வானம்',
    'Mainly clear': 'பெரும்பாலும் தெளிவு',
    'Partly cloudy': 'ஓரளவு மேகமூட்டம்',
    'Overcast': 'மேகமூட்டம்',
    'Fog': 'மூடுபனி',
    'Light drizzle': 'லேசான தூறல்',
    'Moderate drizzle': 'மிதமான தூறல்',
    'Dense drizzle': 'அடர்த்தியான தூறல்',
    'Slight rain': 'சிறிது மழை',
    'Moderate rain': 'மிதமான மழை',
    'Heavy rain': 'கனமழை',
    'Slight snow': 'சிறிது பனி',
    'Moderate snow': 'மிதமான பனி',
    'Heavy snow': 'கனமான பனி',
    'Thunderstorm': 'இடியுடன் கூடிய மழை',
    // Days in Tamil
    'Sun': 'ஞாயி', 'Mon': 'திங்', 'Tue': 'செவ்', 'Wed': 'புத', 'Thu': 'வியா', 'Fri': 'வெள்', 'Sat': 'சனி',
  },
};

// Tamil advisory translations
const advisoryTranslations: Record<string, Record<string, string>> = {
  en: {},
  ta: {
    'High temperature alert: Increase irrigation frequency and mulch to retain soil moisture.': 'அதிக வெப்பநிலை எச்சரிக்கை: நீர்ப்பாசன அதிர்வெண்ணை அதிகரித்து மண் ஈரப்பதத்தை தக்கவைக்க மல்ச்சிங் செய்யவும்.',
    'Low temperature alert: Protect tender crops with covers. Delay sowing heat-sensitive varieties.': 'குறைந்த வெப்பநிலை எச்சரிக்கை: மென்மையான பயிர்களை உறைகளால் பாதுகாக்கவும். வெப்பத்தை உணர்திறன் கொண்ட வகைகளை விதைப்பதை தாமதப்படுத்தவும்.',
    'High humidity increases disease risk. Monitor for fungal infections and apply preventive sprays.': 'அதிக ஈரப்பதம் நோய் அபாயத்தை அதிகரிக்கிறது. பூஞ்சை தொற்றுக்களை கண்காணித்து தடுப்பு தெளிப்புகளை பயன்படுத்தவும்.',
    'Low humidity: Increase irrigation. Mist spraying recommended for vegetable crops.': 'குறைந்த ஈரப்பதம்: நீர்ப்பாசனத்தை அதிகரிக்கவும். காய்கறி பயிர்களுக்கு மஞ்சள் தெளிப்பு பரிந்துரைக்கப்படுகிறது.',
    'Heavy rainfall: Delay spraying operations. Ensure proper drainage in fields.': 'கனமழை: தெளிப்பு நடவடிக்கைகளை தாமதப்படுத்தவும். வயல்களில் சரியான வடிகால் உறுதிசெய்யவும்.',
    'Light to moderate rainfall: Good conditions for transplanting and fertilizer application.': 'லேசான முதல் மிதமான மழை: நடவு மற்றும் உர பயன்பாட்டிற்கு நல்ல நிலைமைகள்.',
    'Dry conditions: Ideal for harvesting. Schedule irrigation for standing crops.': 'வறண்ட நிலைமைகள்: அறுவடைக்கு ஏற்றது. நிற்கும் பயிர்களுக்கு நீர்ப்பாசனத்தை திட்டமிடவும்.',
    'Strong winds: Avoid pesticide spraying. Secure structures and staked crops.': 'வலுவான காற்று: பூச்சிக்கொல்லி தெளிப்பதை தவிர்க்கவும். கட்டமைப்புகள் மற்றும் கம்பி கட்டிய பயிர்களை பாதுகாக்கவும்.',
    'Kharif sowing season: Good time for rice, maize, cotton, soybean, and groundnut.': 'கரிஃப் விதைப்பு பருவம்: நெல், மக்காச்சோளம், பருத்தி, சோயாபீன் மற்றும் நிலக்கடலைக்கு நல்ல நேரம்.',
    'Rabi sowing season: Good time for wheat, mustard, chickpea, and lentil.': 'ரபி விதைப்பு பருவம்: கோதுமை, கடுகு, கொண்டைக்கடலை மற்றும் பருப்பு வகைகளுக்கு நல்ல நேரம்.',
    'Zaid/summer season: Suitable for cucumber, watermelon, muskmelon, and vegetables.': 'சைட்/கோடை பருவம்: வெள்ளரி, தர்பூசணி, முலாம் பழம் மற்றும் காய்கறிகளுக்கு ஏற்றது.',
    'Normal weather conditions. Continue regular farming activities.': 'சாதாரண வானிலை நிலைமைகள். வழக்கமான விவசாய நடவடிக்கைகளை தொடரவும்.',
  },
};

// Dynamic advisory patterns for Tamil
const dynamicAdvisoryPatterns: Array<{ pattern: RegExp; replacement: string }> = [
  { 
    pattern: /Optimal temperature \(([0-9.]+)°C\) for most kharif and rabi crops\./,
    replacement: 'உகந்த வெப்பநிலை ($1°C) பெரும்பாலான கரீப் மற்றும் ரபி பயிர்களுக்கு சிறந்தது.'
  },
];

export function WeatherView({ language = 'en' }: { language?: string }) {
  const [weatherData, setWeatherData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [locationStatus, setLocationStatus] = useState<'pending' | 'granted' | 'denied' | 'unavailable'>('pending');
  
  // Translation helper
  const t = (key: string) => weatherTranslations[language]?.[key] || weatherTranslations['en'][key] || key;
  
  // Advisory translation with pattern matching for dynamic messages
  const tAdvisory = (msg: string) => {
    if (language === 'en') return msg;
    // Check exact match first
    if (advisoryTranslations[language]?.[msg]) {
      return advisoryTranslations[language][msg];
    }
    // Try pattern matching for dynamic content
    if (language === 'ta') {
      for (const { pattern, replacement } of dynamicAdvisoryPatterns) {
        if (pattern.test(msg)) {
          return msg.replace(pattern, replacement);
        }
      }
    }
    return msg;
  };

  // Default fallback: Chennai, India
  const DEFAULT_LAT = 13.0827;
  const DEFAULT_LON = 80.2707;

  const fetchWeather = async (lat: number, lon: number) => {
    try {
      setLoading(true);
      setError(null);
      const data = await getWeatherAdvisory(lat, lon);
      setWeatherData(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch weather data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!navigator.geolocation) {
      setLocationStatus('unavailable');
      fetchWeather(DEFAULT_LAT, DEFAULT_LON);
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocationStatus('granted');
        fetchWeather(position.coords.latitude, position.coords.longitude);
      },
      () => {
        setLocationStatus('denied');
        fetchWeather(DEFAULT_LAT, DEFAULT_LON);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 300000 }
    );
  }, []);

  const handleRetry = () => {
    setLoading(true);
    setError(null);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocationStatus('granted');
        fetchWeather(position.coords.latitude, position.coords.longitude);
      },
      () => fetchWeather(DEFAULT_LAT, DEFAULT_LON),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  return (
    <div className="view-container">
      <div className="view-header">
        <h2>🌦️ {t('title')}</h2>
        {weatherData && (
          <div className="weather-location-badge">
            📍 {locationStatus === 'granted'
              ? `${weatherData.location.latitude.toFixed(2)}°, ${weatherData.location.longitude.toFixed(2)}°`
              : 'Chennai, India (default)'}
          </div>
        )}
      </div>

      {loading && (
        <div className="weather-loading">
          <div className="loading-spinner"></div>
          <p>{locationStatus === 'pending' ? t('requestingLocation') : t('fetchingWeather')}</p>
        </div>
      )}

      {weatherData && !loading && (
        <div className="weather-container">
          {/* Current Weather */}
          <div className="weather-current">
            <div className="weather-icon">{weatherData.current.icon}</div>
            <div className="weather-temp">{weatherData.current.temperature}°C</div>
            <div className="weather-condition">{t(weatherData.current.condition)}</div>
            <div className="weather-details">
              <div className="detail-item">💧 {t('humidity')}: {weatherData.current.humidity}%</div>
              <div className="detail-item">💨 {t('wind')}: {weatherData.current.windSpeed} km/h</div>
              <div className="detail-item">🌧️ {t('rainfall')}: {weatherData.current.precipitation}mm</div>
            </div>
          </div>

          {/* 7-Day Forecast */}
          <div className="weather-forecast">
            <h3>{t('forecast')}</h3>
            <div className="forecast-grid">
              {weatherData.forecast.map((day: any) => (
                <div key={day.date} className="forecast-day">
                  <div className="forecast-day-name">{t(day.day)}</div>
                  <div className="forecast-icon">{day.icon}</div>
                  <div className="forecast-temp">{day.tempMax}°/{day.tempMin}°</div>
                  {day.precipitation > 0 && (
                    <div className="forecast-rain">💧 {day.precipitation}mm</div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Agricultural Advisories */}
          <div className="agricultural-advisory">
            <h3>🌾 {t('advisory')}</h3>
            {weatherData.advisories.map((advisory: any, idx: number) => (
              <div key={idx} className={`advisory-item advisory-${advisory.type}`}>
                <span className="advisory-icon">{advisory.icon}</span>
                <p>{tAdvisory(advisory.message)}</p>
              </div>
            ))}
          </div>

          {/* Last Updated */}
          <div className="weather-updated">
            {t('lastUpdated')}: {new Date(weatherData.lastUpdated).toLocaleTimeString()}
          </div>
        </div>
      )}
    </div>
  );
}

// Schemes View
// Government Schemes View
export function SchemesView() {
  const [schemes, setSchemes] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    const loadSchemes = async () => {
      try {
        const data = await getSchemes(15);
        setSchemes(data.schemes || []);
      } catch (error) {
        console.error('Failed to load schemes:', error);
      } finally {
        setLoading(false);
      }
    };
    loadSchemes();
  }, []);

  const filteredSchemes = schemes.filter(scheme => 
    scheme.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    (scheme.description && scheme.description.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  return (
    <div className="view-container">
      <div className="view-header">
        <h2>Government Schemes</h2>
        <input 
          type="search" 
          placeholder="Search schemes..." 
          className="scheme-search"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />
      </div>
      {loading ? (
        <div className="loading-message">Loading schemes...</div>
      ) : (
        <div className="schemes-grid">
          {filteredSchemes.map((scheme, idx) => (
            <div key={idx} className="scheme-card">
              <div className="scheme-badge">Government Scheme</div>
              <h3>{scheme.name}</h3>
              <div className="scheme-details">
                {scheme.description && (
                  <p className="scheme-description">{scheme.description}</p>
                )}
                {scheme.benefits && (
                  <div className="scheme-detail">
                    <span className="detail-label">Benefits:</span>
                    <span>{scheme.benefits}</span>
                  </div>
                )}
                {scheme.eligibility && (
                  <div className="scheme-detail">
                    <span className="detail-label">Eligibility:</span>
                    <span>{scheme.eligibility}</span>
                  </div>
                )}
                {scheme.applicable_crops && scheme.applicable_crops.length > 0 && (
                  <div className="scheme-detail">
                    <span className="detail-label">Applicable Crops:</span>
                    <span>{scheme.applicable_crops.join(', ')}</span>
                  </div>
                )}
              </div>
              <button className="scheme-btn">View Details →</button>
            </div>
          ))}
          {filteredSchemes.length === 0 && (
            <div className="no-data-message">
              {searchTerm ? 'No schemes match your search.' : 'No schemes available in the Knowledge Graph.'}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
