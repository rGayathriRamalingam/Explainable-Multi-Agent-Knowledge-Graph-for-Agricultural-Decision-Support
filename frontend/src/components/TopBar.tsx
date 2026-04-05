import { useState } from 'react';
import './TopBar.css';

interface TopBarProps {
  currentView: string;
  onLanguageChange?: (lang: string) => void;
  darkMode?: boolean;
  onToggleDarkMode?: () => void;
  username?: string;
  onLogout?: () => void;
  onDeleteAccount?: () => Promise<void>;
}

export default function TopBar({ currentView, onLanguageChange, darkMode, onToggleDarkMode, username, onLogout, onDeleteAccount }: TopBarProps) {
  const [currentLanguage, setCurrentLanguage] = useState('en');
  const [showLangDropdown, setShowLangDropdown] = useState(false);
  const [isDeletingAccount, setIsDeletingAccount] = useState(false);

  const viewNames: Record<string, string> = {
    query: 'Query Assistant',
    history: 'Query History',
    knowledge: 'Knowledge Graph Explorer',
    analytics: 'Analytics Dashboard',
    agents: 'Agent Activity Monitor',
    insights: 'Agricultural Insights',
    weather: 'Weather Advisory',
    schemes: 'Government Schemes',
  };

  const languages = [
    { code: 'en', name: 'English', flag: '🇬🇧' },
    { code: 'hi', name: 'हिन्दी', flag: '🇮🇳' },
    { code: 'ta', name: 'தமிழ்', flag: '🇮🇳' },
  ];

  const currentLang = languages.find(l => l.code === currentLanguage);

  const handleLanguageSelect = (langCode: string) => {
    setCurrentLanguage(langCode);
    setShowLangDropdown(false);
    if (onLanguageChange) {
      onLanguageChange(langCode);
    }
  };

  const handleDeleteAccount = async () => {
    if (!onDeleteAccount || isDeletingAccount) return;

    const confirmed = window.confirm(
      "Delete your account permanently? This action cannot be undone."
    );
    if (!confirmed) return;

    setIsDeletingAccount(true);
    try {
      await onDeleteAccount();
    } catch (error) {
      const message = error instanceof Error ? error.message : "Failed to delete account";
      window.alert(message);
    } finally {
      setIsDeletingAccount(false);
    }
  };

  return (
    <div className="topbar">
      <div className="breadcrumbs">
        <span className="breadcrumb-item">Dashboard</span>
        <span className="breadcrumb-separator">›</span>
        <span className="breadcrumb-item active">{viewNames[currentView] || 'Home'}</span>
      </div>

      <div className="topbar-actions">
        {/* Dark Mode Toggle */}
        <button 
          className="action-icon dark-mode-toggle" 
          onClick={onToggleDarkMode}
          title={darkMode ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
        >
          <span>{darkMode ? '☀️' : '🌙'}</span>
        </button>

        <div className="language-selector">
          <button 
            className="lang-btn" 
            onClick={() => setShowLangDropdown(!showLangDropdown)}
            title="Output Language"
          >
            <span className="lang-flag">{currentLang?.flag}</span>
            <span className="lang-code">{currentLang?.code.toUpperCase()}</span>
            <span className="lang-arrow">▼</span>
          </button>
          
          {showLangDropdown && (
            <div className="lang-dropdown">
              <div className="lang-header">
                <span className="lang-title">Response Language</span>
              </div>
              <div className="lang-list">
                {languages.map(lang => (
                  <button
                    key={lang.code}
                    className={`lang-option ${lang.code === currentLanguage ? 'active' : ''}`}
                    onClick={() => handleLanguageSelect(lang.code)}
                  >
                    <span className="lang-flag">{lang.flag}</span>
                    <span className="lang-name">{lang.name}</span>
                    {lang.code === currentLanguage && <span className="lang-check">✓</span>}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="user-profile">
          <div className="avatar">
            <span>👤</span>
          </div>
          <div className="user-info">
            <div className="user-name">{username || 'Guest'}</div>
          </div>
          {onLogout && (
            <button className="logout-btn" onClick={onLogout} title="Sign Out">
              Sign Out
            </button>
          )}
          {onDeleteAccount && (
            <button
              className="delete-account-btn"
              onClick={handleDeleteAccount}
              title="Delete Account"
              disabled={isDeletingAccount}
            >
              {isDeletingAccount ? 'Deleting...' : 'Delete Account'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
