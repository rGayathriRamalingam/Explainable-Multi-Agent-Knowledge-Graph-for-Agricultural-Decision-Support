import { useState, useCallback, useEffect } from "react";
import Sidebar from "./components/Sidebar.tsx";
import TopBar from "./components/TopBar";
import QueryForm from "./components/QueryForm";
import ResultDisplay from "./components/ResultDisplay";
import ErrorDisplay from "./components/ErrorDisplay";
import SmartDashboard from "./components/SmartDashboard";
import LoginPage from "./components/LoginPage";
import { 
  QueryHistoryView, 
  KnowledgeGraphView, 
  AnalyticsView, 
  AgentMonitorView, 
  WeatherView,
  SchemesView 
} from "./components/DashboardViews";
import { queryAPI } from "./services/api";
import { useAuth } from "./context/AuthContext";
import { QueryResponse } from "./types";
import "./App.css";

export default function App() {
  const { isAuthenticated, isGuest, isLoading, user, logout, deleteAccount } = useAuth();

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '100vh', background: '#0a2a0a', color: '#81c784', fontFamily: 'sans-serif', fontSize: '1.1rem' }}>
        🌱 Loading…
      </div>
    );
  }

  if (!isAuthenticated && !isGuest) {
    return <LoginPage />;
  }

  return <AppContent user={user} onLogout={logout} onDeleteAccount={deleteAccount} />;
}

function AppContent({ user, onLogout, onDeleteAccount }: { user: { username: string } | null; onLogout: () => void; onDeleteAccount: () => Promise<void> }) {
  const { queryHistory, addToHistory } = useAuth();
  const [activeView, setActiveView] = useState<string>('query');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [outputLanguage, setOutputLanguage] = useState<string>('en');
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    const saved = localStorage.getItem('darkMode');
    return saved ? JSON.parse(saved) : false;
  });
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [lastEnglishGraphResult, setLastEnglishGraphResult] = useState<QueryResponse | null>(null);
  const [queryText, setQueryText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [requestId, setRequestId] = useState<string | null>(null);

  const hasGraphPayload = useCallback((data: QueryResponse | null): boolean => {
    if (!data) return false;
    if ((data.subgraph?.nodes?.length || 0) >= 2) return true;
    if (data.entities && Object.keys(data.entities).length > 0) return true;
    if ((data.evidence_nodes?.length || 0) >= 2) return true;
    return false;
  }, []);

  // Apply dark mode class to document
  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark-mode');
    } else {
      document.documentElement.classList.remove('dark-mode');
    }
    localStorage.setItem('darkMode', JSON.stringify(darkMode));
  }, [darkMode]);

  const toggleDarkMode = useCallback(() => {
    setDarkMode(prev => !prev);
  }, []);

  const handleQuery = useCallback(async (query: string) => {
    setLoading(true);
    setError(null);
    setResult(null);
    setRequestId(null);
    setQueryText(query);

    try {
      // Backend auto-detects input language, we send preferred output language
      const data = await queryAPI(query, outputLanguage);
      setResult(data);

      // Keep the last graph-capable English response so non-English views can reuse it.
      if (outputLanguage === 'en' && hasGraphPayload(data)) {
        setLastEnglishGraphResult(data);
      }

      // For non-English responses with missing graph payload, fetch an English
      // copy in the background and cache only its graph-capable response.
      if (outputLanguage !== 'en' && !hasGraphPayload(data)) {
        try {
          const englishGraphData = await queryAPI(query, 'en');
          if (hasGraphPayload(englishGraphData)) {
            setLastEnglishGraphResult(englishGraphData);
          }
        } catch {
          // Keep the localized answer even if English graph fallback fails.
        }
      }

      // Add to query history
      addToHistory(query);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : "Failed to process query";
      setError(errorMessage);
    } finally {
      setLoading(false);
    }
  }, [outputLanguage, hasGraphPayload, addToHistory]);

  const handleRetry = useCallback(() => {
    setError(null);
    setRequestId(null);
  }, []);

  const handleViewChange = useCallback((view: string) => {
    setActiveView(view);
    // Clear results when switching views
    if (view !== 'query') {
      setResult(null);
      setError(null);
    }
  }, []);

  const renderView = () => {
    switch (activeView) {
      case 'query':
        return (
          <div className="query-view">
            <div className="query-view-header">
              <h2 className="view-title">🔍 Query Assistant</h2>
              <p className="view-description">
                Ask about crop diseases, pests, treatments, or suitable crops for your location
              </p>
            </div>
            <QueryForm onSubmit={handleQuery} loading={loading} language={outputLanguage} />
            
            {error && (
              <ErrorDisplay
                error={error}
                requestId={requestId || undefined}
                onRetry={handleRetry}
              />
            )}

            {result && !loading && (
              <ResultDisplay
                result={result}
                queryText={queryText}
                graphFallbackResult={lastEnglishGraphResult}
              />
            )}
          </div>
        );
      case 'dashboard':
        return (
          <SmartDashboard
            sessionQueryCount={queryHistory.length}
            recentQueries={queryHistory}
          />
        );
      case 'history':
        return <QueryHistoryView recentQueries={queryHistory} onQueryClick={(q) => { setActiveView('query'); handleQuery(q); }} />;
      case 'knowledge':
        return <KnowledgeGraphView />;
      case 'analytics':
        return <AnalyticsView />;
      case 'agents':
        return <AgentMonitorView />;
      case 'weather':
        return <WeatherView language={outputLanguage} />;
      case 'schemes':
        return <SchemesView />;
      default:
        return <div>View not found</div>;
    }
  };

  return (
    <div className={`dashboard-app ${darkMode ? 'dark-mode' : ''}`}>
      <Sidebar 
        activeView={activeView}
        onViewChange={handleViewChange}
        isCollapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
        darkMode={darkMode}
      />
      
      <div className={`main-content ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
        <TopBar 
          currentView={activeView} 
          onLanguageChange={setOutputLanguage}
          darkMode={darkMode}
          onToggleDarkMode={toggleDarkMode}
          username={user?.username}
          onLogout={onLogout}
          onDeleteAccount={onDeleteAccount}
        />
        
        <main className="dashboard-main">
          {renderView()}
        </main>
      </div>
    </div>
  );
}

