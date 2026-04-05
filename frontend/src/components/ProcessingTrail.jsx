import React from 'react';

const ProcessingTrail = ({ intent, entities, confidence }) => {
  const stages = [
    { name: 'Intent Classification', status: 'complete', icon: '🎯' },
    { name: 'Entity Extraction', status: 'complete', icon: '🔍' },
    { name: 'Entity Linking', status: 'complete', icon: '🔗' },
    { name: 'Multi-Agent Orchestration', status: 'complete', icon: '🤖' },
    { name: 'KG Retrieval', status: 'complete', icon: '📊' },
    { name: 'Response Generation', status: 'complete', icon: '✨' }
  ];

  return (
    <div className="glass-card" style={{ marginBottom: '24px', padding: '24px' }}>
      <h3 style={{ fontSize: '20px', fontWeight: '600', marginBottom: '20px', color: '#c9a227' }}>
        🔬 Processing Pipeline
      </h3>

      {/* Pipeline Stages */}
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '24px', flexWrap: 'wrap', gap: '12px' }}>
        {stages.map((stage, index) => (
          <div key={index} style={{ flex: '1', minWidth: '140px', textAlign: 'center' }}>
            <div style={{
              width: '48px',
              height: '48px',
              borderRadius: '50%',
              background: 'rgba(201, 162, 39, 0.2)',
              border: '2px solid #c9a227',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 8px',
              fontSize: '20px'
            }}>
              {stage.icon}
            </div>
            <div style={{ fontSize: '12px', color: '#a0b8a0', fontWeight: '500' }}>
              {stage.name}
            </div>
            <div style={{ fontSize: '10px', color: '#4ade80', marginTop: '4px' }}>
              ✓ Complete
            </div>
          </div>
        ))}
      </div>

      {/* Intent & Entities */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px', marginTop: '20px' }}>
        <div style={{ 
          padding: '16px', 
          borderRadius: '8px', 
          background: 'rgba(201, 162, 39, 0.05)',
          border: '1px solid rgba(201, 162, 39, 0.2)'
        }}>
          <div style={{ fontSize: '12px', color: '#a0b8a0', marginBottom: '8px' }}>
            Detected Intent
          </div>
          <div style={{ fontSize: '16px', fontWeight: '600', color: '#c9a227' }}>
            {intent || 'UNKNOWN'}
          </div>
          {confidence && (
            <div style={{ fontSize: '11px', color: '#4ade80', marginTop: '4px' }}>
              Confidence: {(confidence * 100).toFixed(1)}%
            </div>
          )}
        </div>

        <div style={{ 
          padding: '16px', 
          borderRadius: '8px', 
          background: 'rgba(201, 162, 39, 0.05)',
          border: '1px solid rgba(201, 162, 39, 0.2)'
        }}>
          <div style={{ fontSize: '12px', color: '#a0b8a0', marginBottom: '8px' }}>
            Extracted Entities
          </div>
          <div style={{ fontSize: '14px', color: '#fff' }}>
            {entities && Object.keys(entities).length > 0 ? (
              Object.entries(entities).map(([type, values]) => (
                <div key={type} style={{ marginBottom: '4px' }}>
                  <span style={{ color: '#c9a227', fontWeight: '600' }}>{type}:</span>{' '}
                  {Array.isArray(values) ? values.length : 0} found
                </div>
              ))
            ) : (
              <span style={{ color: '#a0b8a0' }}>No entities extracted</span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProcessingTrail;
