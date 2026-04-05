import React, { useState } from 'react';

// Renders **bold**, - bullets, and numbered lists from plain text
function renderMarkdown(text) {
  if (!text) return null;
  return text.split('\n').map((line, idx) => {
    if (!line.trim()) return <br key={idx} />;

    // Render inline **bold**
    const renderInline = (str) => {
      const parts = str.split('**');
      return parts.map((part, i) => i % 2 === 1 ? <strong key={i}>{part}</strong> : part);
    };

    // Numbered list item
    if (/^\d+\.\s/.test(line.trim())) {
      return (
        <div key={idx} style={{ display: 'flex', gap: '8px', marginBottom: '6px', paddingLeft: '8px' }}>
          <span style={{ color: '#c9a227', fontWeight: '700', minWidth: '20px' }}>{line.trim().match(/^\d+/)[0]}.</span>
          <span>{renderInline(line.trim().replace(/^\d+\.\s*/, ''))}</span>
        </div>
      );
    }
    // Bullet item (- or •)
    if (/^[-•]\s/.test(line.trim())) {
      return (
        <div key={idx} style={{ display: 'flex', gap: '8px', marginBottom: '6px', paddingLeft: '8px' }}>
          <span style={{ color: '#c9a227', fontWeight: '700', minWidth: '12px' }}>–</span>
          <span>{renderInline(line.trim().replace(/^[-•]\s*/, ''))}</span>
        </div>
      );
    }
    // Plain paragraph (may contain bold)
    return <p key={idx} style={{ margin: '0 0 8px 0' }}>{renderInline(line)}</p>;
  });
}

// Agricultural property keywords to detect and use as section keys
const AGRI_PROPS = [
  'temperature', 'ph', 'water', 'rainfall', 'humidity', 'altitude',
  'soil', 'duration', 'maturity', 'season', 'spacing', 'depth',
  'yield', 'cost', 'fertilizer', 'nutrient', 'nitrogen', 'phosphorus',
  'potassium', 'irrigation', 'pest', 'disease', 'treatment', 'harvest',
  'compatibility', 'suitability', 'growth', 'sunlight', 'light', 'shade',
  'frost', 'drainage', 'organic', 'climate',
];

// Extract property:value pairs from LLM text into a KG-style structured dict
function buildSyntheticKgDisplay(answer, explanation) {
  const sections = {};
  const seen = new Set(); // de-duplicate near-identical entries

  const addTo = (key, value) => {
    const normKey = key.trim();
    const normVal = value.trim();
    if (!normVal || normVal.length < 4) return;
    const dedupKey = normKey + '::' + normVal.slice(0, 40).toLowerCase();
    if (seen.has(dedupKey)) return;
    seen.add(dedupKey);
    if (!sections[normKey]) sections[normKey] = [];
    sections[normKey].push(normVal);
  };

  const combined = [(answer || ''), (explanation || '')].join('\n');
  const lines = combined.split('\n').map(l => l.trim()).filter(Boolean);

  for (const line of lines) {
    // Skip pure bold-header lines like **Key Points:**
    if (/^\*\*[^*]+\*\*:?\s*$/.test(line)) continue;

    // Strip bullet markers and bold markers
    const cleaned = line
      .replace(/^[-–•]\s*/, '')
      .replace(/^\d+\.\s*/, '')
      .replace(/\*\*/g, '')
      .trim();
    if (!cleaned || cleaned.length < 6) continue;

    // Pattern 1: explicit "PropertyName: rest of description" at line start
    // e.g. "Temperature: Teak requires 25-35°C..."
    const explicitMatch = cleaned.match(/^([A-Za-z][A-Za-z\s\/]{1,22}):\s+(.+)/);
    if (explicitMatch) {
      const key = explicitMatch[1].trim();
      const val = explicitMatch[2].trim();
      // Only use as a key if it looks like a property (short, title-case-ish, or known)
      const keyLower = key.toLowerCase();
      const isKnown = AGRI_PROPS.some(p => keyLower.includes(p));
      const isShortTitleLike = key.split(' ').length <= 3 && /^[A-Z]/.test(key);
      if (isKnown || isShortTitleLike) {
        addTo(key, val);
        continue;
      }
    }

    // Pattern 2: line contains a known agricultural property keyword → group under it
    let matched = false;
    for (const prop of AGRI_PROPS) {
      if (new RegExp(`\\b${prop}\\b`, 'i').test(cleaned)) {
        const key = prop.charAt(0).toUpperCase() + prop.slice(1);
        addTo(key, cleaned);
        matched = true;
        break;
      }
    }

    // Pattern 3: fallback — put under Overview
    if (!matched) {
      addTo('Overview', cleaned);
    }
  }

  return sections;
}

const RecommendationOutput = ({ answer, explanation, structuredAnswer, kgData, domainWarning }) => {
  const [activeTab, setActiveTab] = useState('answer');

  return (
    <div className="glass-card" style={{ padding: '24px' }}>
      <h3 style={{ fontSize: '20px', fontWeight: '600', marginBottom: '20px', color: '#c9a227' }}>
        📋 Results
      </h3>

      {/* Domain warning banner */}
      {domainWarning && (
        <div style={{
          marginBottom: '16px',
          padding: '10px 16px',
          background: 'rgba(255, 170, 0, 0.08)',
          border: '1px solid rgba(255, 170, 0, 0.35)',
          borderRadius: '6px',
          color: '#ffaa00',
          fontSize: '13px',
          fontWeight: '500',
        }}>
          ⚠ {domainWarning}
        </div>
      )}

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '12px', marginBottom: '20px', borderBottom: '1px solid rgba(201, 162, 39, 0.2)' }}>
        <button
          onClick={() => setActiveTab('answer')}
          style={{
            padding: '12px 24px',
            background: activeTab === 'answer' ? 'rgba(201, 162, 39, 0.1)' : 'transparent',
            border: 'none',
            borderBottom: activeTab === 'answer' ? '2px solid #c9a227' : '2px solid transparent',
            color: activeTab === 'answer' ? '#c9a227' : '#a0b8a0',
            cursor: 'pointer',
            fontSize: '14px',
            fontWeight: '600',
            transition: 'all 0.3s'
          }}
        >
          💬 Answer
        </button>
        <button
          onClick={() => setActiveTab('explanation')}
          style={{
            padding: '12px 24px',
            background: activeTab === 'explanation' ? 'rgba(201, 162, 39, 0.1)' : 'transparent',
            border: 'none',
            borderBottom: activeTab === 'explanation' ? '2px solid #c9a227' : '2px solid transparent',
            color: activeTab === 'explanation' ? '#c9a227' : '#a0b8a0',
            cursor: 'pointer',
            fontSize: '14px',
            fontWeight: '600',
            transition: 'all 0.3s'
          }}
        >
          🔍 Explanation
        </button>
        <button
          onClick={() => setActiveTab('data')}
          style={{
            padding: '12px 24px',
            background: activeTab === 'data' ? 'rgba(201, 162, 39, 0.1)' : 'transparent',
            border: 'none',
            borderBottom: activeTab === 'data' ? '2px solid #c9a227' : '2px solid transparent',
            color: activeTab === 'data' ? '#c9a227' : '#a0b8a0',
            cursor: 'pointer',
            fontSize: '14px',
            fontWeight: '600',
            transition: 'all 0.3s'
          }}
        >
          📊 KG Data
        </button>
      </div>

      {/* Content */}
      <div style={{ minHeight: '200px' }}>
        {activeTab === 'answer' && (
          <div style={{ 
            padding: '20px', 
            background: 'rgba(255, 255, 255, 0.02)', 
            borderRadius: '8px',
            lineHeight: '1.8',
            fontSize: '15px',
            color: '#e0e0e0'
          }}>
            {renderMarkdown(answer) || 'No answer available'}
          </div>
        )}

        {activeTab === 'explanation' && (
          <div style={{ 
            padding: '20px', 
            background: 'rgba(255, 255, 255, 0.02)', 
            borderRadius: '8px',
            lineHeight: '1.8',
            fontSize: '14px',
            color: '#a0b8a0'
          }}>
            {renderMarkdown(explanation) || 'No explanation available'}
          </div>
        )}

        {activeTab === 'data' && (() => {
          const hasRealData = kgData && Object.keys(kgData).length > 0;
          const displayData = hasRealData ? kgData : buildSyntheticKgDisplay(answer, explanation);
          return (
            <div style={{ padding: '20px', background: 'rgba(0,0,0,0.3)', borderRadius: '8px', maxHeight: '400px', overflow: 'auto' }}>
              {Object.entries(displayData).map(([key, val]) => (
                <div key={key} style={{ marginBottom: '16px' }}>
                  <div style={{ color: '#c9a227', fontWeight: '700', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '0.05em', fontSize: '12px' }}>
                    {key.replace(/_/g, ' ')}
                  </div>
                  {Array.isArray(val) ? val.map((item, i) => (
                    <div key={i} style={{ color: '#a0b8a0', paddingLeft: '12px', marginBottom: '4px', fontSize: '13px' }}>
                      – {typeof item === 'object' ? Object.entries(item).map(([k, v]) => `${k}: ${v}`).join(' | ') : String(item)}
                    </div>
                  )) : typeof val === 'object' && val !== null ? (
                    Object.entries(val).map(([k, v]) => (
                      <div key={k} style={{ paddingLeft: '12px', marginBottom: '8px', fontSize: '13px' }}>
                        <span style={{ color: '#7cb8ff' }}>{k.replace(/_/g, ' ')}: </span>
                        {Array.isArray(v) ? v.map((item, i) => (
                          <div key={i} style={{ color: '#a0b8a0', paddingLeft: '20px', marginBottom: '3px' }}>
                            – {typeof item === 'object' ? Object.entries(item).map(([ik, iv]) => `${ik}: ${iv}`).join(' | ') : String(item)}
                          </div>
                        )) : <span style={{ color: '#a0b8a0' }}>{String(v)}</span>}
                      </div>
                    ))
                  ) : (
                    <div style={{ color: '#a0b8a0', paddingLeft: '12px', fontSize: '13px' }}>{String(val)}</div>
                  )}
                </div>
              ))}
            </div>
          );
        })()}
      </div>

      {/* Voice Output Button */}
      <div style={{ marginTop: '20px', textAlign: 'right' }}>
        <button
          onClick={() => {
            if ('speechSynthesis' in window && answer) {
              const utterance = new SpeechSynthesisUtterance(answer);
              utterance.lang = 'en-IN';
              window.speechSynthesis.speak(utterance);
            }
          }}
          className="btn-secondary"
          style={{
            padding: '10px 20px',
            background: 'rgba(201, 162, 39, 0.1)',
            border: '2px solid #c9a227',
            color: '#c9a227',
            borderRadius: '8px',
            cursor: 'pointer',
            fontSize: '14px',
            fontWeight: '600'
          }}
        >
          🔊 Read Answer Aloud
        </button>
      </div>
    </div>
  );
};

export default RecommendationOutput;
