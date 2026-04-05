import React, { useState, useEffect } from 'react';
import makerApi from '../api/makerApi';

const ScenarioSimulator = () => {
  const [districts, setDistricts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const [current, setCurrent] = useState({
    district: '',
    crop: '',
    season: '',
    soil: ''
  });

  const [hypothetical, setHypothetical] = useState({
    district: '',
    crop: '',
    season: '',
    soil: ''
  });

  useEffect(() => {
    loadDistricts();
  }, []);

  const loadDistricts = async () => {
    try {
      const data = await makerApi.getDistricts();
      setDistricts(data);
    } catch (error) {
      console.error('Error loading districts:', error);
    }
  };

  const handleSimulate = async () => {
    setLoading(true);
    try {
      const response = await makerApi.simulateScenario(current, hypothetical);
      setResult(response);
    } catch (error) {
      console.error('Error simulating scenario:', error);
      alert('Error simulating. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const seasons = ['Kuruvai', 'Samba', 'Thaladi', 'Summer'];
  const soils = ['Alluvial', 'Black Cotton', 'Red Sandy Loam', 'Red Loam', 'Laterite'];
  const crops = ['Paddy', 'Cotton', 'Groundnut', 'Sugarcane', 'Banana', 'Maize', 'Turmeric'];

  return (
    <div style={{ padding: '40px', maxWidth: '1400px', margin: '0 auto' }}>
      <div style={{ textAlign: 'center', marginBottom: '40px' }}>
        <h2 style={{ fontSize: '36px', fontWeight: '700', marginBottom: '8px', color: '#c9a227' }}>
          Scenario Simulator
        </h2>
        <p style={{ fontSize: '16px', color: '#a0b8a0' }}>
          Plan before you risk — compare two farming scenarios side by side
        </p>
      </div>

      <div className="grid-2" style={{ marginBottom: '32px' }}>
        <div className="glass-card">
          <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '20px', color: '#00c851' }}>
            MY CURRENT SITUATION
          </h3>
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>District</label>
              <select
                className="input-field"
                value={current.district}
                onChange={(e) => setCurrent({ ...current, district: e.target.value })}
              >
                <option value="">Select District</option>
                {districts.map((d, idx) => (
                  <option key={idx} value={d.name}>{d.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>Crop</label>
              <select
                className="input-field"
                value={current.crop}
                onChange={(e) => setCurrent({ ...current, crop: e.target.value })}
              >
                <option value="">Select Crop</option>
                {crops.map((c, idx) => (
                  <option key={idx} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>Season</label>
              <select
                className="input-field"
                value={current.season}
                onChange={(e) => setCurrent({ ...current, season: e.target.value })}
              >
                <option value="">Select Season</option>
                {seasons.map((s, idx) => (
                  <option key={idx} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>Soil</label>
              <select
                className="input-field"
                value={current.soil}
                onChange={(e) => setCurrent({ ...current, soil: e.target.value })}
              >
                <option value="">Select Soil</option>
                {soils.map((s, idx) => (
                  <option key={idx} value={s}>{s}</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="glass-card">
          <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '20px', color: '#ffbb33' }}>
            WHAT IF I TRY
          </h3>
          
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>District</label>
              <select
                className="input-field"
                value={hypothetical.district}
                onChange={(e) => setHypothetical({ ...hypothetical, district: e.target.value })}
                style={{ borderColor: hypothetical.district !== current.district && hypothetical.district ? '#c9a227' : 'rgba(201, 162, 39, 0.2)' }}
              >
                <option value="">Select District</option>
                {districts.map((d, idx) => (
                  <option key={idx} value={d.name}>{d.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>Crop</label>
              <select
                className="input-field"
                value={hypothetical.crop}
                onChange={(e) => setHypothetical({ ...hypothetical, crop: e.target.value })}
                style={{ borderColor: hypothetical.crop !== current.crop && hypothetical.crop ? '#c9a227' : 'rgba(201, 162, 39, 0.2)' }}
              >
                <option value="">Select Crop</option>
                {crops.map((c, idx) => (
                  <option key={idx} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>Season</label>
              <select
                className="input-field"
                value={hypothetical.season}
                onChange={(e) => setHypothetical({ ...hypothetical, season: e.target.value })}
                style={{ borderColor: hypothetical.season !== current.season && hypothetical.season ? '#c9a227' : 'rgba(201, 162, 39, 0.2)' }}
              >
                <option value="">Select Season</option>
                {seasons.map((s, idx) => (
                  <option key={idx} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '13px', marginBottom: '8px', color: '#a0b8a0' }}>Soil</label>
              <select
                className="input-field"
                value={hypothetical.soil}
                onChange={(e) => setHypothetical({ ...hypothetical, soil: e.target.value })}
                style={{ borderColor: hypothetical.soil !== current.soil && hypothetical.soil ? '#c9a227' : 'rgba(201, 162, 39, 0.2)' }}
              >
                <option value="">Select Soil</option>
                {soils.map((s, idx) => (
                  <option key={idx} value={s}>{s}</option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </div>

      <button
        onClick={handleSimulate}
        className="btn-primary"
        disabled={loading || !current.district || !hypothetical.district}
        style={{ width: '100%', opacity: loading || !current.district || !hypothetical.district ? 0.5 : 1 }}
      >
        {loading ? (
          <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
            <div className="loading-spinner"></div>
            Simulating...
          </span>
        ) : (
          '⚡ SIMULATE'
        )}
      </button>

      {result && result.comparison_sections && (
        <div style={{ marginTop: '32px' }}>
          {Object.entries(result.comparison_sections).map(([key, bullets], idx) => (
            <div key={key} className="glass-card fade-in-up" style={{ marginBottom: '20px', animationDelay: `${idx * 0.1}s`, opacity: 0 }}>
              <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '16px', color: '#c9a227' }}>
                {key.replace(/_/g, ' ').toUpperCase()}
              </h3>
              <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
                {bullets.map((bullet, bulletIdx) => (
                  <li key={bulletIdx} style={{ fontSize: '14px', lineHeight: '1.8', marginBottom: '12px', paddingLeft: '20px', position: 'relative' }}>
                    <span style={{ position: 'absolute', left: 0, color: '#c9a227', fontWeight: '700' }}>•</span>
                    <span>{String(bullet).replace(/<[^>]*>/g, '')}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default ScenarioSimulator;
