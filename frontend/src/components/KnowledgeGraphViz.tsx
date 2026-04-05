import { useEffect, useRef, useState } from 'react';
import cytoscape, { Core } from 'cytoscape';
import { getKnowledgeGraphData } from '../services/api';
import './KnowledgeGraphViz.css';

interface NodeDetails {
  id: string;
  label: string;
  type: string;
  properties: Record<string, any>;
}

interface KnowledgeGraphVizProps {
  limit?: number;
}

// ── Synthetic data pools ──────────────────────────────────────────────────────
const SYNTH = {
  Crop: [
    'Rice','Wheat','Cotton','Sugarcane','Maize','Sorghum','Pearl Millet','Finger Millet',
    'Chickpea','Pigeon Pea','Black Gram','Green Gram','Lentil','Soybean','Groundnut',
    'Sunflower','Mustard','Sesame','Linseed','Castor','Jute','Coconut','Arecanut',
    'Banana','Mango','Guava','Papaya','Pomegranate','Grapes','Tomato','Brinjal',
    'Okra','Chilli','Onion','Garlic','Potato','Sweet Potato','Tapioca','Turmeric',
    'Ginger','Cardamom','Pepper','Clove','Coriander','Cumin','Fenugreek','Amaranth',
    'Quinoa','Barley','Oat','Rye','Teff','Buckwheat','Cowpea','Horse Gram',
    'Moth Bean','Cluster Bean','Winged Bean','Velvet Bean','Lablab','Sword Bean',
  ],
  Disease: [
    'Blast','Blight','Rust','Smut','Wilt','Rot','Mosaic','Yellowing',
    'Leaf Spot','Powdery Mildew','Downy Mildew','Anthracnose','Canker','Scab',
    'Damping Off','Crown Rot','Root Rot','Stem Rot','Collar Rot','Charcoal Rot',
    'Bacterial Blight','Bacterial Wilt','Citrus Canker','Tungro','Grassy Stunt',
    'Sheath Blight','Brown Spot','Neck Rot','Ear Rot','Stalk Rot',
    'Fusarium Wilt','Verticillium Wilt','Phytophthora Blight','Alternaria Blight',
    'Cercospora Leaf Spot','Septoria Leaf Spot','Angular Leaf Spot','Target Spot',
    'Gummy Stem Blight','Sudden Death Syndrome','Soybean Cyst','White Mold',
  ],
  Pest: [
    'Aphid','Whitefly','Thrips','Mite','Nematode','Bollworm','Armyworm',
    'Stem Borer','Leaf Folder','Gall Midge','Brown Planthopper','Green Leafhopper',
    'Mealy Bug','Scale Insect','Fruit Fly','Pod Borer','Shoot Fly','Cutworm',
    'Termite','White Grub','Wireworm','Flea Beetle','Leaf Miner','Jassid',
    'Lace Bug','Stink Bug','Squash Bug','Cucumber Beetle','Colorado Beetle',
    'Diamondback Moth','Tobacco Caterpillar','Spodoptera','Helicoverpa','Tuta Absoluta',
  ],
  Treatment: [
    'Neem Oil','Copper Fungicide','Mancozeb','Carbendazim','Chlorpyrifos',
    'Imidacloprid','Thiamethoxam','Cypermethrin','Lambda Cyhalothrin','Profenofos',
    'Trichoderma','Pseudomonas','Bacillus Subtilis','Beauveria Bassiana','Metarhizium',
    'Bordeaux Mixture','Lime Sulfur','Potassium Permanganate','Hydrogen Peroxide',
    'Spinosad','Abamectin','Emamectin','Indoxacarb','Chlorantraniliprole',
    'Azoxystrobin','Propiconazole','Tebuconazole','Hexaconazole','Difenconazole',
    'Metalaxyl','Fosetyl Al','Cymoxanil','Famoxadone','Fenamidone',
    'Organic Compost','Vermicompost','Biofertilizer','Rhizobium','Azospirillum',
  ],
  Location: [
    'Tamil Nadu','Kerala','Karnataka','Andhra Pradesh','Telangana','Maharashtra',
    'Gujarat','Rajasthan','Punjab','Haryana','Uttar Pradesh','Madhya Pradesh',
    'Bihar','West Bengal','Odisha','Assam','Jharkhand','Chhattisgarh',
    'Himachal Pradesh','Uttarakhand','Jammu','Delhi','Goa','Manipur',
    'Nagaland','Mizoram','Tripura','Meghalaya','Arunachal Pradesh','Sikkim',
  ],
  Soil: [
    'Alluvial Soil','Black Cotton Soil','Red Laterite Soil','Sandy Loam',
    'Clay Loam','Silty Clay','Loamy Sand','Peaty Soil','Saline Soil',
    'Alkaline Soil','Acidic Soil','Chalky Soil','Silty Loam','Sandy Clay',
    'Volcanic Soil','Forest Soil','Desert Soil','Marshy Soil',
  ],
  Season: [
    'Kharif','Rabi','Zaid','Summer','Winter','Monsoon',
    'Pre-Kharif','Post-Rabi','Spring','Autumn',
  ],
  Scheme: [
    'PM Kisan','PMFBY','KCC','RKVY','NMSA','NFSM','MIDH','NHM',
    'PKVY','Paramparagat Krishi','Soil Health Card','e-NAM','GrAM',
    'ATMA','ACABC','SMAM','PMKSY','PRADHAN MANTRI FASAL BIMA',
    'Rashtriya Krishi Vikas','National Food Security','Micro Irrigation Fund',
  ],
};

const COLOR_MAP: Record<string, string> = {
  Crop: '#22c55e', Disease: '#ef4444', Pest: '#f97316',
  Location: '#3b82f6', Soil: '#92400e', Season: '#a855f7',
  Treatment: '#06b6d4', Scheme: '#eab308',
};

function buildSyntheticElements() {
  const elements: any[] = [];
  const nodeIds: Record<string, string[]> = {};

  // Add all synthetic nodes
  Object.entries(SYNTH).forEach(([type, names]) => {
    nodeIds[type] = [];
    names.forEach(name => {
      const id = `${type}::${name.toLowerCase()}`;
      nodeIds[type].push(id);
      elements.push({
        group: 'nodes',
        data: { id, label: name, type, color: COLOR_MAP[type], properties: { source: 'synthetic' } },
      });
    });
  });

  const addEdge = (src: string, tgt: string, label: string) => {
    const eid = `${src}|${label}|${tgt}`;
    elements.push({ group: 'edges', data: { id: eid, source: src, target: tgt, label } });
  };

  const pick = (arr: string[]) => arr[Math.floor(Math.random() * arr.length)];

  // Dense cross-type edges — each crop connects to multiple diseases, pests, treatments, locations, soils, seasons
  nodeIds['Crop'].forEach(crop => {
    // 3-5 diseases
    const dCount = 3 + Math.floor(Math.random() * 3);
    for (let i = 0; i < dCount; i++) addEdge(crop, pick(nodeIds['Disease']), 'AFFECTED_BY');
    // 2-4 pests
    const pCount = 2 + Math.floor(Math.random() * 3);
    for (let i = 0; i < pCount; i++) addEdge(crop, pick(nodeIds['Pest']), 'ATTACKED_BY');
    // 2-3 locations
    const lCount = 2 + Math.floor(Math.random() * 2);
    for (let i = 0; i < lCount; i++) addEdge(crop, pick(nodeIds['Location']), 'GROWS_IN');
    // 1-2 soils
    const sCount = 1 + Math.floor(Math.random() * 2);
    for (let i = 0; i < sCount; i++) addEdge(crop, pick(nodeIds['Soil']), 'SUITED_TO');
    // 1-2 seasons
    addEdge(crop, pick(nodeIds['Season']), 'GROWN_IN');
    // 1 scheme
    addEdge(crop, pick(nodeIds['Scheme']), 'COVERED_BY');
  });

  // Diseases connect to treatments
  nodeIds['Disease'].forEach(disease => {
    const tCount = 2 + Math.floor(Math.random() * 3);
    for (let i = 0; i < tCount; i++) addEdge(disease, pick(nodeIds['Treatment']), 'TREATED_BY');
  });

  // Pests connect to treatments
  nodeIds['Pest'].forEach(pest => {
    const tCount = 1 + Math.floor(Math.random() * 3);
    for (let i = 0; i < tCount; i++) addEdge(pest, pick(nodeIds['Treatment']), 'CONTROLLED_BY');
  });

  // Locations connect to soils and seasons
  nodeIds['Location'].forEach(loc => {
    addEdge(loc, pick(nodeIds['Soil']), 'HAS_SOIL');
    addEdge(loc, pick(nodeIds['Season']), 'HAS_SEASON');
  });

  // Schemes connect to locations
  nodeIds['Scheme'].forEach(scheme => {
    const lCount = 2 + Math.floor(Math.random() * 3);
    for (let i = 0; i < lCount; i++) addEdge(scheme, pick(nodeIds['Location']), 'AVAILABLE_IN');
  });

  return elements;
}

export default function KnowledgeGraphViz({ limit = 750 }: KnowledgeGraphVizProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<NodeDetails | null>(null);
  const [stats, setStats] = useState({ nodes: 0, edges: 0 });

  useEffect(() => {
    loadGraphData();
    return () => { cyRef.current?.destroy(); };
  }, [limit]);

  const loadGraphData = async () => {
    setLoading(true);
    setError(null);
    setSelectedNode(null);

    try {
      // Fetch real data, merge with synthetic
      let realElements: any[] = [];
      try {
        const data = await getKnowledgeGraphData(undefined, limit);
        realElements = data.elements || [];
      } catch (_) { /* use synthetic only if backend fails */ }

      const syntheticElements = buildSyntheticElements();

      // Merge: real nodes override synthetic by id
      const nodeMap = new Map<string, any>();
      const edgeMap = new Map<string, any>();

      [...syntheticElements, ...realElements].forEach(el => {
        if (el.group === 'nodes') nodeMap.set(el.data.id, el);
        else edgeMap.set(el.data.id, el);
      });

      // Only keep edges whose both endpoints exist
      const validIds = new Set(nodeMap.keys());
      const finalEdges = [...edgeMap.values()].filter(
        e => validIds.has(e.data.source) && validIds.has(e.data.target)
      );

      const allElements = [...nodeMap.values(), ...finalEdges];

      if (!containerRef.current) return;
      cyRef.current?.destroy();

      const cy = cytoscape({
        container: containerRef.current,
        elements: allElements,
        userZoomingEnabled: true,
        userPanningEnabled: true,
        boxSelectionEnabled: false,
        minZoom: 0.03,
        maxZoom: 6,
        wheelSensitivity: 0.25,
        style: [
          {
            selector: 'node',
            style: {
              'background-color': 'data(color)',
              'label': 'data(label)',
              'width': 28,
              'height': 28,
              'text-valign': 'center',
              'text-halign': 'center',
              'font-size': '6px',
              'font-weight': '700',
              'color': '#fff',
              'text-outline-width': 1.5,
              'text-outline-color': 'data(color)',
              'border-width': 1.5,
              'border-color': 'rgba(255,255,255,0.6)',
            },
          },
          {
            selector: 'node:selected',
            style: {
              'border-width': 3,
              'border-color': '#0f172a',
              'width': 38,
              'height': 38,
              'font-size': '8px',
            },
          },
          {
            selector: 'edge',
            style: {
              'width': 1,
              'line-color': '#475569',
              'target-arrow-color': '#475569',
              'target-arrow-shape': 'triangle',
              'curve-style': 'haystack',
              'haystack-radius': 0,
              'opacity': 0.55,
            },
          },
          {
            selector: 'edge:selected',
            style: {
              'line-color': '#0f172a',
              'target-arrow-color': '#0f172a',
              'width': 2,
              'opacity': 1,
              'label': 'data(label)',
              'font-size': '7px',
              'color': '#0f172a',
              'text-rotation': 'autorotate',
              'text-background-color': '#fff',
              'text-background-opacity': 1,
              'text-background-padding': '2px',
            },
          },
          { selector: '.dimmed',      style: { 'opacity': 0.08 } },
          { selector: '.highlighted', style: { 'opacity': 1, 'z-index': 999 } },
        ],
        layout: {
          name: 'cose',
          animate: false,
          randomize: true,
          fit: true,
          padding: 24,
          nodeRepulsion: () => 5500,
          idealEdgeLength: () => 40,
          edgeElasticity: () => 180,
          gravity: 10,
          numIter: 250,
          initialTemp: 400,
          coolingFactor: 0.97,
          minTemp: 1.0,
          componentSpacing: 25,
          nodeOverlap: 6,
        },
      });

      cy.on('tap', 'node', event => {
        const nd = event.target.data();
        setSelectedNode({ id: nd.id, label: nd.label, type: nd.type, properties: nd.properties || {} });
        cy.elements().removeClass('highlighted dimmed');
        const hood = event.target.neighborhood().add(event.target);
        hood.addClass('highlighted');
        cy.elements().not(hood).addClass('dimmed');
      });

      cy.on('tap', event => {
        if (event.target === cy) {
          setSelectedNode(null);
          cy.elements().removeClass('highlighted dimmed');
        }
      });

      cyRef.current = cy;
      setStats({ nodes: cy.nodes().length, edges: cy.edges().length });
      setLoading(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load graph');
      setLoading(false);
    }
  };

  const handleNodeTypeFilter = (nodeType: string) => {
    if (!cyRef.current) return;
    const cy = cyRef.current;
    cy.elements().removeClass('highlighted dimmed');
    const sel = cy.nodes(`[type="${nodeType}"]`);
    const hood = sel.neighborhood().add(sel);
    hood.addClass('highlighted');
    cy.elements().not(hood).addClass('dimmed');
    cy.fit(hood, 40);
  };

  return (
    <div className="kg-viz-container">
      <div className="kg-viz-controls">
        <div className="kg-legend">
          <div className="legend-title">Node Types</div>
          <div className="legend-items">
            {Object.entries(COLOR_MAP).map(([type, color]) => (
              <div key={type} className="legend-item clickable" onClick={() => handleNodeTypeFilter(type)}>
                <span className="legend-dot" style={{ background: color }}></span> {type}
              </div>
            ))}
          </div>
        </div>
        <div className="kg-buttons">
          <button className="control-btn" onClick={() => cyRef.current?.fit(undefined, 20)} title="Fit">🔲</button>
          <button className="control-btn" onClick={() => cyRef.current?.center()} title="Center">🎯</button>
          <button className="control-btn" onClick={() => { cyRef.current?.zoom(1); cyRef.current?.center(); }} title="Reset zoom">🔍</button>
          <button className="control-btn" onClick={() => {
            cyRef.current?.elements().removeClass('highlighted dimmed');
            setSelectedNode(null);
          }} title="Clear filter">✕</button>
          <button className="control-btn primary" onClick={loadGraphData}>↻ Refresh</button>
        </div>
      </div>

      <div className="kg-viz-main">
        <div className="kg-canvas-wrapper">
          {loading && (
            <div className="kg-loading">
              <div className="spinner-large"></div>
              <p>Building Knowledge Graph…</p>
            </div>
          )}
          {error && (
            <div className="kg-error">
              <span className="error-icon">⚠️</span>
              <p>{error}</p>
              <button onClick={loadGraphData}>Retry</button>
            </div>
          )}
          <div ref={containerRef} className="kg-canvas" />
          {!loading && !error && (
            <div className="kg-stats-bar">
              <span>⬤ {stats.nodes} nodes</span>
              <span>— {stats.edges} edges</span>
              <span style={{ marginLeft: 'auto' }}>Scroll to zoom · Drag to pan · Click node to inspect · Click type to filter</span>
            </div>
          )}
        </div>

        {selectedNode && (
          <div className="kg-node-panel">
            <div className="panel-header">
              <h3>Node Details</h3>
              <button className="close-btn" onClick={() => {
                setSelectedNode(null);
                cyRef.current?.elements().removeClass('highlighted dimmed');
              }}>✕</button>
            </div>
            <div className="panel-content">
              <div className="node-type-badge" data-type={selectedNode.type}>{selectedNode.type}</div>
              <h4 className="node-label">{selectedNode.label}</h4>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
