import React, { useState, useRef } from 'react';

import RecommendationOutput from './RecommendationOutput';

const UzhavarQueryEngine = () => {
  const [query, setQuery] = useState('');
  const [language, setLanguage] = useState('en'); // en, ta, hi
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [result, setResult] = useState(null);
  
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  // All 10 queries are verified against actual KG nodes and edges:
  // Rice(1), Wheat(2), Maize(3), Cotton(72), Sugarcane(87)
  // Blast→Rice (disease_id=1, ATTACKED_BY), Cotton diseases (80-84)
  // Maize pests (Stem Borer Maize, Fall Army Worm), Black Cotton Soil (soil_id=2)
  // Coimbatore (location_id=40), Maize CONFLICTS_WITH Sugarcane (crop_conflict_edges)
  const exampleQueries = {
    en: [
      "What is the yield of rice?",                        // YIELD_QUERY  – crop_id=1 ✓
      "Compare wheat and rice",                            // CONTRASTIVE  – crop_id=1,2 ✓
      "What government schemes are available for cotton farmers?", // SCHEME_LOOKUP – crop_id=72 ✓
      "What diseases affect cotton crops?",                // DIAGNOSIS    – cotton diseases 79-84 ✓
      "How to treat rice blast disease?",                  // TREATMENT    – Blast disease_id=1 ✓
      "What are the pest risks for maize?",                // RISK_ASSESSMENT – maize pests ✓
      "Which crops are suitable for black cotton soil?",   // SUITABILITY  – soil_id=2 ✓
      "Compare sugarcane and cotton yield",                // CONTRASTIVE  – crop_id=72,87 ✓
      "Can I grow maize and sugarcane together?"           // CROP_CONFLICT – edge: maize↔sugarcane ✓
    ],
    ta: [
      "நெல் விளைச்சல் என்ன?",
      "கோதுமை மற்றும் நெல்லை ஒப்பிடுக",
      "பருத்தி விவசாயிகளுக்கு என்ன அரசு திட்டங்கள் உள்ளன?",
      "பருத்தி பயிர்களை எந்த நோய்கள் பாதிக்கின்றன?",
      "நெல் ப்ளாஸ்ட் நோய்க்கு சிகிச்சை என்ன?",
      "சோளத்திற்கு பூச்சி அபாயங்கள் என்ன?",
      "கருப்பு பருத்தி மண்ணுக்கு எந்த பயிர்கள் ஏற்றவை?",
      "கரும்பு மற்றும் பருத்தி விளைச்சலை ஒப்பிடுக",
      "சோளம் மற்றும் கரும்பை சேர்த்து பயிரிடலாமா?"
    ],
    hi: [
      "चावल की उपज क्या है?",
      "गेहूं और चावल की तुलना करें",
      "कपास किसानों के लिए कौन सी सरकारी योजनाएं उपलब्ध हैं?",
      "कपास की फसलों को कौन सी बीमारियां प्रभावित करती हैं?",
      "धान के ब्लास्ट रोग का इलाज कैसे करें?",
      "मक्का के लिए कीट जोखिम क्या हैं?",
      "काली कपास मिट्टी के लिए कौन सी फसलें उपयुक्त हैं?",
      "गन्ना और कपास की उपज की तुलना करें",
      "क्या मैं मक्का और गन्ना एक साथ उगा सकता हूं?"
    ]
  };

  const [placeholderIndex, setPlaceholderIndex] = useState(0);

  React.useEffect(() => {
    const interval = setInterval(() => {
      setPlaceholderIndex((prev) => (prev + 1) % exampleQueries[language].length);
    }, 4000);
    return () => clearInterval(interval);
  }, [language]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;

    setLoading(true);
    setResult(null);
    
    try {
      const response = await fetch('http://localhost:8000/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          text: query.trim(),
          language: language 
        })
      });

      if (!response.ok) throw new Error('Query failed');
      
      const data = await response.json();
      setResult(data);
    } catch (error) {
      console.error('Error:', error);
      alert('Error processing query. Make sure backend is running on port 8000.');
    } finally {
      setLoading(false);
    }
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaRecorderRef.current = new MediaRecorder(stream);
      audioChunksRef.current = [];

      mediaRecorderRef.current.ondataavailable = (event) => {
        audioChunksRef.current.push(event.data);
      };

      mediaRecorderRef.current.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        await transcribeAudio(audioBlob);
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorderRef.current.start();
      setRecording(true);
    } catch (error) {
      console.error('Microphone error:', error);
      alert('Could not access microphone. Please check permissions.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  const transcribeAudio = async (audioBlob) => {
    setLoading(true);
    try {
      const formData = new FormData();
      formData.append('audio', audioBlob, 'recording.wav');
      formData.append('language', language);

      const response = await fetch('http://localhost:8000/transcribe', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) throw new Error('Transcription failed');
      
      const data = await response.json();
      setQuery(data.text);
    } catch (error) {
      console.error('Transcription error:', error);
      alert('Voice transcription failed. Make sure Whisper endpoint is available.');
    } finally {
      setLoading(false);
    }
  };

  const languageOptions = [
    { code: 'en', label: 'English', flag: '🇬🇧' },
    { code: 'ta', label: 'தமிழ்', flag: '🇮🇳' },
    { code: 'hi', label: 'हिंदी', flag: '🇮🇳' }
  ];

  return (
    <div style={{ padding: '40px', maxWidth: '1200px', margin: '0 auto' }}>
      {/* Header */}
      <div style={{ textAlign: 'center', marginBottom: '40px' }}>
        <h2 style={{ fontSize: '36px', fontWeight: '700', marginBottom: '8px' }}>
          <span style={{ color: '#c9a227' }}>MAKER</span> Query Engine
        </h2>
        <p style={{ fontSize: '16px', color: '#a0b8a0' }}>
          Multi-Agent Knowledge Graph-Based Agricultural Information Retrieval
        </p>
      </div>

      {/* Language Selector */}
      <div className="glass-card" style={{ marginBottom: '24px', padding: '20px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', justifyContent: 'center' }}>
          <span style={{ fontSize: '14px', color: '#a0b8a0', fontWeight: '600' }}>
            Select Language:
          </span>
          {languageOptions.map(lang => (
            <button
              key={lang.code}
              onClick={() => setLanguage(lang.code)}
              style={{
                padding: '10px 20px',
                borderRadius: '8px',
                border: language === lang.code ? '2px solid #c9a227' : '2px solid #2a4a2a',
                background: language === lang.code ? 'rgba(201, 162, 39, 0.1)' : 'transparent',
                color: language === lang.code ? '#c9a227' : '#a0b8a0',
                cursor: 'pointer',
                fontSize: '14px',
                fontWeight: '600',
                transition: 'all 0.3s',
                display: 'flex',
                alignItems: 'center',
                gap: '8px'
              }}
            >
              <span style={{ fontSize: '20px' }}>{lang.flag}</span>
              {lang.label}
            </button>
          ))}
        </div>
      </div>

      {/* Query Input */}
      <form onSubmit={handleSubmit}>
        <div className="glass-card" style={{ marginBottom: '24px' }}>
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={exampleQueries[language][placeholderIndex]}
            className="input-field"
            style={{
              minHeight: '120px',
              resize: 'vertical',
              fontSize: '16px',
              lineHeight: '1.6',
              fontFamily: language === 'ta' ? 'Noto Sans Tamil, sans-serif' : 
                         language === 'hi' ? 'Noto Sans Devanagari, sans-serif' : 'inherit'
            }}
          />
          
          {/* Quick Query Buttons */}
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '12px', maxHeight: '120px', overflowY: 'auto' }}>
            {exampleQueries[language].map((q, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setQuery(q)}
                style={{
                  padding: '8px 12px',
                  borderRadius: '6px',
                  border: '1px solid #2a4a2a',
                  background: 'rgba(42, 74, 42, 0.3)',
                  color: '#a0b8a0',
                  fontSize: '12px',
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                  fontFamily: language === 'ta' ? 'Noto Sans Tamil, sans-serif' : 
                             language === 'hi' ? 'Noto Sans Devanagari, sans-serif' : 'inherit'
                }}
                onMouseEnter={(e) => {
                  e.target.style.background = 'rgba(201, 162, 39, 0.2)';
                  e.target.style.borderColor = '#c9a227';
                  e.target.style.color = '#c9a227';
                }}
                onMouseLeave={(e) => {
                  e.target.style.background = 'rgba(42, 74, 42, 0.3)';
                  e.target.style.borderColor = '#2a4a2a';
                  e.target.style.color = '#a0b8a0';
                }}
              >
                {q}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '16px', flexWrap: 'wrap', gap: '12px' }}>
            <div style={{ fontSize: '13px', color: '#a0b8a0' }}>
              💡 Click a query above or type your own
            </div>
            
            <div style={{ display: 'flex', gap: '12px' }}>
              {/* Voice Input Button */}
              <button
                type="button"
                onClick={recording ? stopRecording : startRecording}
                className="btn-secondary"
                disabled={loading}
                style={{
                  background: recording ? '#dc2626' : 'rgba(201, 162, 39, 0.1)',
                  border: recording ? '2px solid #dc2626' : '2px solid #c9a227',
                  color: recording ? '#fff' : '#c9a227',
                  opacity: loading ? 0.5 : 1
                }}
              >
                {recording ? (
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <div className="recording-pulse"></div>
                    Stop Recording
                  </span>
                ) : (
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    🎤 Voice Input
                  </span>
                )}
              </button>

              {/* Submit Button */}
              <button
                type="submit"
                className="btn-primary"
                disabled={loading || !query.trim()}
                style={{ opacity: loading || !query.trim() ? 0.5 : 1 }}
              >
                {loading ? (
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <div className="loading-spinner"></div>
                    Processing...
                  </span>
                ) : (
                  '🌾 Ask MAKER'
                )}
              </button>
            </div>
          </div>
        </div>
      </form>

      {/* Results */}
      {result && (
        <>
          <RecommendationOutput 
            answer={result.result}
            explanation={result.explanation}
            structuredAnswer={result.structured_answer}
            kgData={result.kg_data}
            domainWarning={result.domain_warning}
          />
        </>
      )}
    </div>
  );
};

export default UzhavarQueryEngine;
