import React, { useState, useEffect } from 'react';
import makerApi from '../api/makerApi';
import AgentStatusCard from './AgentStatusCard';

const Dashboard = () => {
  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, []);

  const loadData = async () => {
    try {
      const [statsData, historyData] = await Promise.all([
        makerApi.getStats(),
        makerApi.getHistory()
      ]);
      setStats(statsData);
      setHistory(historyData);
    } catch (error) {
      console.error('Error loading dashboard data:', error);
    }
  };

  if (!stats) {
    return <div style={{ padding: '40px', textAlign: 'center' }}>
      <div className="loading-spinner" style={{ margin: '0 auto' }}></div>
    </div>;
  }

  return (
    <div style={{ padding: '40px' }}>
      <h2 style={{ fontSize: '32px', fontWeight: '700', marginBottom: '32px', color: '#c9a227' }}>
        Dashboard
      </h2>

      <div className="grid-4" style={{ marginBottom: '32px' }}>
        <div className="glass-card">
          <div style={{ fontSize: '13px', color: '#a0b8a0', marginBottom: '8px' }}>Total Nodes</div>
          <div style={{ fontSize: '32px', fontWeight: '700', color: '#c9a227' }}>{stats.node_count}</div>
        </div>
        <div className="glass-card">
          <div style={{ fontSize: '13px', color: '#a0b8a0', marginBottom: '8px' }}>Total Relationships</div>
          <div style={{ fontSize: '32px', fontWeight: '700', color: '#c9a227' }}>{stats.relationship_count}</div>
        </div>
        <div className="glass-card">
          <div style={{ fontSize: '13px', color: '#a0b8a0', marginBottom: '8px' }}>Queries Today</div>
          <div style={{ fontSize: '32px', fontWeight: '700', color: '#c9a227' }}>{stats.query_count_today}</div>
        </div>
        <div className="glass-card">
          <div style={{ fontSize: '13px', color: '#a0b8a0', marginBottom: '8px' }}>Avg Confidence</div>
          <div style={{ fontSize: '32px', fontWeight: '700', color: '#c9a227' }}>{(stats.avg_confidence * 100).toFixed(1)}%</div>
        </div>
      </div>

      <h3 style={{ fontSize: '20px', fontWeight: '600', marginBottom: '16px' }}>Agent Status</h3>
      <div className="grid-3" style={{ marginBottom: '32px' }}>
        {stats.agent_status?.map((agent, idx) => (
          <AgentStatusCard key={idx} agent={agent} />
        ))}
      </div>

      <h3 style={{ fontSize: '20px', fontWeight: '600', marginBottom: '16px' }}>Recent Queries</h3>
      <div className="glass-card">
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid rgba(201, 162, 39, 0.2)' }}>
              <th style={{ padding: '12px', textAlign: 'left', fontSize: '13px', color: '#a0b8a0' }}>Time</th>
              <th style={{ padding: '12px', textAlign: 'left', fontSize: '13px', color: '#a0b8a0' }}>Query</th>
              <th style={{ padding: '12px', textAlign: 'left', fontSize: '13px', color: '#a0b8a0' }}>Intent</th>
              <th style={{ padding: '12px', textAlign: 'left', fontSize: '13px', color: '#a0b8a0' }}>Confidence</th>
              <th style={{ padding: '12px', textAlign: 'left', fontSize: '13px', color: '#a0b8a0' }}>Time (ms)</th>
            </tr>
          </thead>
          <tbody>
            {history.slice(0, 10).map((item, idx) => (
              <tr key={idx} style={{ borderBottom: '1px solid rgba(255, 255, 255, 0.05)' }}>
                <td style={{ padding: '12px', fontSize: '12px' }}>{new Date(item.timestamp).toLocaleTimeString()}</td>
                <td style={{ padding: '12px', fontSize: '12px' }}>{item.query_text.substring(0, 50)}...</td>
                <td style={{ padding: '12px', fontSize: '12px' }}>
                  <span className="badge">{item.intent}</span>
                </td>
                <td style={{ padding: '12px', fontSize: '12px', color: '#c9a227' }}>{(item.confidence * 100).toFixed(1)}%</td>
                <td style={{ padding: '12px', fontSize: '12px' }}>{item.response_time_ms}ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default Dashboard;
