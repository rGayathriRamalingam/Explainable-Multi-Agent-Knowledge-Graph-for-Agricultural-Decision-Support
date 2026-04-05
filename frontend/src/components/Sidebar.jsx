import React from 'react';

const Sidebar = ({ activePage, setActivePage }) => {
  const menuItems = [
    { id: 'query', icon: '🌾', label: 'Uzhavar Query', tamil: 'உழவர் வினவல்' },
  ];

  return (
    <div style={{
      width: '260px',
      height: '100vh',
      background: '#0d2010',
      borderRight: '1px solid rgba(201, 162, 39, 0.2)',
      padding: '24px 0',
      position: 'fixed',
      left: 0,
      top: 0
    }}>
      <div style={{ padding: '0 24px', marginBottom: '40px' }}>
        <h1 style={{ fontSize: '28px', fontWeight: '700', color: '#c9a227', marginBottom: '4px' }}>
          MAKER
        </h1>
        <p style={{ fontSize: '11px', color: '#a0b8a0', lineHeight: '1.4' }}>
          Multi-Agent Knowledge Graph Agricultural System
        </p>
      </div>

      <nav>
        {menuItems.map((item) => (
          <div
            key={item.id}
            onClick={() => setActivePage(item.id)}
            style={{
              padding: '16px 24px',
              cursor: 'pointer',
              background: activePage === item.id ? 'linear-gradient(135deg, #1a4a1a, #2d6e2d)' : 'transparent',
              borderLeft: activePage === item.id ? '4px solid #c9a227' : '4px solid transparent',
              transition: 'all 0.3s ease',
              display: 'flex',
              alignItems: 'center',
              gap: '12px'
            }}
            onMouseEnter={(e) => {
              if (activePage !== item.id) {
                e.currentTarget.style.background = 'rgba(201, 162, 39, 0.1)';
                e.currentTarget.style.borderLeftColor = '#c9a227';
              }
            }}
            onMouseLeave={(e) => {
              if (activePage !== item.id) {
                e.currentTarget.style.background = 'transparent';
                e.currentTarget.style.borderLeftColor = 'transparent';
              }
            }}
          >
            <span style={{ fontSize: '20px' }}>{item.icon}</span>
            <div>
              <div style={{ fontSize: '14px', fontWeight: '600', color: '#f0f0f0' }}>
                {item.label}
              </div>
              <div className="tamil-text" style={{ fontSize: '11px', color: '#a0b8a0' }}>
                {item.tamil}
              </div>
            </div>
          </div>
        ))}
      </nav>

      <div style={{ position: 'absolute', bottom: '24px', left: '24px', right: '24px' }}>
        <div className="glass-card" style={{ padding: '12px' }}>
          <div style={{ fontSize: '11px', color: '#a0b8a0', marginBottom: '4px' }}>System Status</div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#00ff88' }}></div>
            <span style={{ fontSize: '13px', fontWeight: '600', color: '#00ff88' }}>All Systems Online</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Sidebar;
