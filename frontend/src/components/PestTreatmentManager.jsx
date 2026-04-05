import React, { useState, useEffect } from 'react';
import makerApi from '../api/makerApi';
import ProcessingTrail from './ProcessingTrail';
import RecommendationOutput from './RecommendationOutput';

const PestTreatmentManager = () => {
  const [step, setStep] = useState(1);
  const [districts, setDistricts] = useState([]);
  const [crops, setCrops] = useState([]);
  const [symptoms, setSymptoms] = useState([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const [formData, setFormData] = useState({
    district: '',
    season: '',
    crop: '',
    soil: '',
    symptoms: [],
    severity: '',
    treatment_preference: ''
  });

  useEffect(() => {
    loadDistricts();
    loadSymptoms();
  }, []);

  const loadDistricts = async () => {
    try {
      const data = await makerApi.getDistricts();
      setDistricts(data);
    } catch (error) {
      console.error('Error loading districts:', error);
    }
  };

  const loadSymptoms = async () => {
    try {
      const data = await makerApi.getSymptoms();
      setSymptoms(data);
    } catch (error) {
      console.error('Error loading symptoms:', error);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const response = await makerApi.analyzePest(formData);
      setResult(response);
    } catch (error) {
      console.error('Error analyzing pest:', error);
      alert('Error analyzing. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const seasons = ['Kuruvai', 'Samba', 'Thaladi', 'Summer'];
  const severityLevels = [
    { value: 'low', label: 'Just Started', desc: 'Few plants affected' },
    { value: 'medium', label: 'Spreading', desc: '25% of field' },
    { value: 'high', label: 'Severe', desc: '50%+ of field' }
  ];

  return (
    <div style={{ padding: '40px', maxWidth: '1200px', margin: '0 auto' }}>
      <div style={{ textAlign: 'center', marginBottom: '40px' }}>
        <h2 style={{ fontSize: '36px', fontWeight: '700', marginBottom: '8px', color: '#c9a227' }}>
          Pest & Treatment Manager
        </h2>
        <p style={{ fontSize: '16px', color: '#a0b8a0' }}>
          Report what you see — MAKER identifies and treats it
        </p>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="glass-card" style={{ marginBottom: '24px' }}>
          <div style={{ marginBottom: '24px' }}>
            <label style={{ display: 'block', fontSize: '14px', fontWeight: '600', marginBottom: '8px' }}>
              Step 1: Location
            </label>
            <div className="grid-2">
              <select
                className="input-field"
                value={formData.district}
                onChange={(e) => setFormData({ ...formData, district: e.target.value })}
                required
              >
                <option value="">Select District</option>
                {districts.map((d, idx) => (
                  <option key={idx} value={d.name}>{d.name}</option>
                ))}
              </select>
              <select
                className="input-field"
                value={formData.season}
                onChange={(e) => setFormData({ ...formData, season: e.target.value })}
                required
              >
                <option value="">Select Season</option>
                {seasons.map((s, idx) => (
                  <option key={idx} value={s}>{s}</option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ marginBottom: '24px' }}>
            <label style={{ display: 'block', fontSize: '14px', fontWeight: '600', marginBottom: '8px' }}>
              Step 2: Your Crop
            </label>
            <div className="grid-2">
              <input
                type="text"
                className="input-field"
                placeholder="Enter crop name (e.g., Paddy, Cotton)"
                value={formData.crop}
                onChange={(e) => setFormData({ ...formData, crop: e.target.value })}
                required
              />
              <input
                type="text"
                className="input-field"
                placeholder="Soil type (e.g., Red Loam)"
                value={formData.soil}
                onChange={(e) => setFormData({ ...formData, soil: e.target.value })}
                required
              />
            </div>
          </div>

          <div style={{ marginBottom: '24px' }}>
            <label style={{ display: 'block', fontSize: '14px', fontWeight: '600', marginBottom: '8px' }}>
              Step 3: What You See (Select symptoms)
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '12px' }}>
              {symptoms.slice(0, 12).map((symptom, idx) => (
                <label key={idx} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={formData.symptoms.includes(symptom.name)}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setFormData({ ...formData, symptoms: [...formData.symptoms, symptom.name] });
                      } else {
                        setFormData({ ...formData, symptoms: formData.symptoms.filter(s => s !== symptom.name) });
                      }
                    }}
                  />
                  <span style={{ fontSize: '13px' }}>{symptom.name}</span>
                </label>
              ))}
            </div>
          </div>

          <div style={{ marginBottom: '24px' }}>
            <label style={{ display: 'block', fontSize: '14px', fontWeight: '600', marginBottom: '8px' }}>
              Step 4: Severity
            </label>
            <div className="grid-3">
              {severityLevels.map((level, idx) => (
                <div
                  key={idx}
                  onClick={() => setFormData({ ...formData, severity: level.value })}
                  className="glass-card"
                  style={{
                    padding: '16px',
                    cursor: 'pointer',
                    border: formData.severity === level.value ? '2px solid #c9a227' : '1px solid rgba(201, 162, 39, 0.2)',
                    textAlign: 'center'
                  }}
                >
                  <div style={{ fontSize: '16px', fontWeight: '600', marginBottom: '4px' }}>{level.label}</div>
                  <div style={{ fontSize: '12px', color: '#a0b8a0' }}>{level.desc}</div>
                </div>
              ))}
            </div>
          </div>

          <div style={{ marginBottom: '24px' }}>
            <label style={{ display: 'block', fontSize: '14px', fontWeight: '600', marginBottom: '8px' }}>
              Step 5: Treatment Preference
            </label>
            <div className="grid-3">
              {['Chemical', 'Organic', 'Show Both'].map((pref, idx) => (
                <div
                  key={idx}
                  onClick={() => setFormData({ ...formData, treatment_preference: pref })}
                  className="glass-card"
                  style={{
                    padding: '16px',
                    cursor: 'pointer',
                    border: formData.treatment_preference === pref ? '2px solid #c9a227' : '1px solid rgba(201, 162, 39, 0.2)',
                    textAlign: 'center',
                    fontWeight: '600'
                  }}
                >
                  {pref}
                </div>
              ))}
            </div>
          </div>

          <button
            type="submit"
            className="btn-primary"
            disabled={loading}
            style={{ width: '100%', opacity: loading ? 0.5 : 1 }}
          >
            {loading ? (
              <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
                <div className="loading-spinner"></div>
                Analyzing...
              </span>
            ) : (
              '🔍 ANALYSE MY CROP'
            )}
          </button>
        </div>
      </form>

      {result && (
        <>
          <div className="glass-card" style={{ marginBottom: '24px' }}>
            <h3 style={{ fontSize: '18px', fontWeight: '600', marginBottom: '12px', color: '#c9a227' }}>
              Diagnosis Confidence
            </h3>
            <p style={{ fontSize: '14px', lineHeight: '1.6' }}>
              MAKER identified the problem with <strong style={{ color: '#c9a227' }}>{(result.diagnosis.confidence * 100).toFixed(1)}%</strong> confidence
              based on your reported symptoms. Severity: <strong style={{ color: '#ffbb33' }}>{result.diagnosis.severity}</strong>
            </p>
          </div>

          <ProcessingTrail
            intent="pest_attack"
            entities={{ crops: [formData.crop], districts: [formData.district] }}
            agentResults={result.agent_results}
            kgPath={[]}
            confidence={result.diagnosis.confidence}
          />
          
          <RecommendationOutput sections={result.recommendation_sections} />
        </>
      )}
    </div>
  );
};

export default PestTreatmentManager;
