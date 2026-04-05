import { useState, useEffect } from 'react';
import { getDashboardStats } from '../services/api';
import './Sidebar.css';

interface SidebarProps {
  activeView: string;
  onViewChange: (view: string) => void;
  isCollapsed: boolean;
  onToggle: () => void;
  darkMode?: boolean;
}

export default function Sidebar({ activeView, onViewChange, isCollapsed, onToggle, darkMode }: SidebarProps) {
  const [stats, setStats] = useState({ nodes: 0, relationships: 0 });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadStats = async () => {
      try {
        const data = await getDashboardStats();
        setStats({
          nodes: data.nodes?.total || 0,
          relationships: data.relationships?.total || 0,
        });
      } catch (error) {
        console.error('Failed to load dashboard stats:', error);
      } finally {
        setLoading(false);
      }
    };
    loadStats();
    // Refresh stats every 30 seconds
    const interval = setInterval(loadStats, 30000);
    return () => clearInterval(interval);
  }, []);
  const menuItems = [
    { id: 'query', label: 'Query Assistant', icon: 'search', badge: null },
    { id: 'dashboard', label: 'Smart Dashboard', icon: 'chart', badge: null },
    { id: 'history', label: 'Query History', icon: 'history', badge: null },
    { id: 'knowledge', label: 'Knowledge Graph', icon: 'graph', badge: null },
    { id: 'analytics', label: 'Analytics', icon: 'scale', badge: null },
    { id: 'agents', label: 'Agent Monitor', icon: 'cpu', badge: null },
    { id: 'weather', label: 'Weather Advisory', icon: 'cloud', badge: null },
  ];

  const getIcon = (iconName: string) => {
    const commonProps = {
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      strokeWidth: 2,
      strokeLinecap: "round" as const,
      strokeLinejoin: "round" as const,
      "aria-hidden": true,
      focusable: false,
    };

    switch (iconName) {
      case 'history':
        return (
          <svg {...commonProps}>
            <path d="M3 3v5h5" />
            <path d="M3.05 13A9 9 0 1 0 6 5.3L3 8" />
            <path d="M12 7v5l4 2" />
          </svg>
        );
      case 'graph':
        return (
          <svg {...commonProps}>
            <circle cx="18" cy="18" r="3" />
            <circle cx="6" cy="6" r="3" />
            <circle cx="13" cy="6" r="3" />
            <circle cx="6" cy="18" r="3" />
            <path d="m9 6 1 0" />
            <path d="m6 9 0 6" />
            <path d="m15 7.5 0 7" />
          </svg>
        );
      case 'chart':
        return (
          <svg {...commonProps}>
            <line x1="18" x2="18" y1="20" y2="10" />
            <line x1="12" x2="12" y1="20" y2="4" />
            <line x1="6" x2="6" y1="20" y2="14" />
          </svg>
        );
      case 'cpu':
        return (
          <svg {...commonProps}>
            <rect width="16" height="16" x="4" y="4" rx="2" />
            <rect width="6" height="6" x="9" y="9" rx="1" />
            <path d="M15 2v2" />
            <path d="M15 20v2" />
            <path d="M2 15h2" />
            <path d="M2 9h2" />
            <path d="M20 15h2" />
            <path d="M20 9h2" />
            <path d="M9 2v2" />
            <path d="M9 20v2" />
          </svg>
        );
      case 'cloud':
        return (
          <svg {...commonProps}>
            <path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z" />
            <path d="m12 12 0 8" />
            <path d="m8 16 4 4 4-4" />
          </svg>
        );
      case 'scale':
        return (
          <svg {...commonProps}>
            <path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3z" />
            <path d="M12 12 4 7.5" />
            <path d="M12 12v9" />
            <path d="m12 12 8-4.5" />
          </svg>
        );
      case 'search':
      default:
        return (
          <svg {...commonProps}>
            <circle cx="11" cy="11" r="8" />
            <path d="m21 21-4.35-4.35" />
          </svg>
        );
    }
  };

  return (
    <aside className={`sidebar ${isCollapsed ? 'collapsed' : ''} ${darkMode ? 'dark' : ''}`}>
      <div className="sidebar-header">
        {!isCollapsed && (
          <>
            <div className="logo">
              <span className="logo-icon">🌱</span>
              <span className="logo-text">AGRI-KG</span>
            </div>
            <span className="version-badge">v2.0</span>
          </>
        )}
        <button className="collapse-btn" onClick={onToggle} title={isCollapsed ? 'Expand' : 'Collapse'}>
          {isCollapsed ? '▶' : '◀'}
        </button>
      </div>

      <nav className="sidebar-nav">
        <div className="nav-section">
          {!isCollapsed && <div className="nav-label">MAIN MENU</div>}
          {menuItems.map(item => (
            <button
              key={item.id}
              className={`nav-item ${activeView === item.id ? 'active' : ''}`}
              onClick={() => onViewChange(item.id)}
              title={isCollapsed ? item.label : undefined}
            >
              <span className="nav-icon">{getIcon(item.icon)}</span>
              {!isCollapsed && (
                <>
                  <span className="nav-text">{item.label}</span>
                  {item.badge && <span className="nav-badge">{item.badge}</span>}
                </>
              )}
            </button>
          ))}
        </div>

      </nav>

      {!isCollapsed && (
        <div className="sidebar-footer">
          <div className="stats-card">
            <div className="stat-item">
              <span className="stat-label">KG Nodes</span>
              <span className="stat-value">{loading ? '...' : stats.nodes.toLocaleString()}</span>
            </div>
            <div className="stat-item">
              <span className="stat-label">Relationships</span>
              <span className="stat-value">{loading ? '...' : stats.relationships.toLocaleString()}</span>
            </div>
            <div className="stat-item">
              <span className="stat-label">System Status</span>
              <span className="stat-value" style={{ color: '#4caf50' }}>Online</span>
            </div>
          </div>
          <div className="system-status">
            <span className="status-indicator online"></span>
            <span className="status-text">All Systems Operational</span>
          </div>
        </div>
      )}
    </aside>
  );
}
