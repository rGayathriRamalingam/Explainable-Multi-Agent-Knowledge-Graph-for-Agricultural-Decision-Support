import React from 'react';

const AgentStatusCard = ({ agent }) => {
  const statusColor = agent.status === 'active' ? '#00ff88' : '#404040';
  
  return (
    <div className="glass-card" style={{ padding: '16px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '12px' }}>
        <h3 style={{ fontSize: '16px', fontWeight: '600' }}>{agent.name}</h3>
        <div style={{ width: '10px', height: '10px', borderRadius: '50%', background: statusColor }}></div>
      </div>
      
      <div style={{ fontSize: '13px', color: '#a0b8a0', marginBottom: '8px' }}>
        <div>Queries Today: <span style={{ color: '#c9a227', fontWeight: '600' }}>{agent.queries_today}</span></div>
        <div>Avg Confidence: <span style={{ color: '#c9a227', fontWeight: '600' }}>{(agent.avg_confidence * 100).toFixed(1)}%</span></div>
        {agent.last_query_time && (
          <div>Last Query: <span style={{ color: '#c9a227', fontWeight: '600' }}>{agent.last_query_time.toFixed(2)}s</span></div>
        )}
      </div>
      
      <div className="progress-bar">
        <div className="progress-fill" style={{ width: `${agent.avg_confidence * 100}%` }}></div>
      </div>
    </div>
  );
};

export default AgentStatusCard;
