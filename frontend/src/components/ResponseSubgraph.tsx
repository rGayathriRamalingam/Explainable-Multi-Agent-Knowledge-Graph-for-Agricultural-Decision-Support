/**
 * ResponseSubgraph — Renders the query-specific subgraph highlighted inside
 * a broader "pool" of neighbouring KG nodes fetched from the real Neo4j graph.
 *
 * Flow:
 *  1. Extract core entities from the response (strategies 1–3 as before).
 *  2. Fetch 1-hop neighborhood of those entities from /kg/neighborhood.
 *  3. Render all neighbourhood nodes dimmed ("pool") with the response
 *     subgraph nodes in full colour / larger size so it looks like a
 *     highlighted region inside the real knowledge graph.
 */
import { useEffect, useRef, useState, useMemo } from 'react';
import cytoscape, { Core } from 'cytoscape';
import { QueryResponse } from '../types';
import { getKGNeighborhood } from '../services/api';

interface ResponseSubgraphProps {
  result: QueryResponse;
  fallbackResult?: QueryResponse;
  queryText?: string;
}

/* ── Node color palette (matches actual KG) ─────────────────────────────── */
const TYPE_COLORS: Record<string, string> = {
  Crop: '#4caf50',
  Disease: '#f44336',
  Pest: '#ff9800',
  Treatment: '#00bcd4',
  Soil: '#795548',
  Location: '#2196f3',
  Season: '#9c27b0',
  Scheme: '#ffc107',
};

const TYPE_EMOJI: Record<string, string> = {
  Crop: '🌾',
  Disease: '🦠',
  Pest: '🐛',
  Treatment: '💊',
  Soil: '🪨',
  Location: '📍',
  Season: '🌤️',
  Scheme: '📋',
};

/* ── Helpers to strip _Var_XXXXX / _District_XXXXX suffixes ─────────────── */
function cleanName(name: string): string {
  return name
    .replace(/_Var_\d+$/i, '')
    .replace(/_District_\d+$/i, '')
    .replace(/_/g, ' ');
}

/* ── Resolve a node type string to a canonical TYPE_COLORS key ─────────── */
function resolveType(raw: string): string {
  const lower = raw.toLowerCase();
  return Object.keys(TYPE_COLORS).find((t) => t.toLowerCase() === lower) || raw;
}

/* ── Known agricultural terms for text mining (Strategy 3) ─────────────── */
const KNOWN_CROPS = [
  'rice','paddy','wheat','maize','corn','sugarcane','cotton','soybean','sorghum','millet',
  'barley','oats','groundnut','peanut','sunflower','mustard','sesame','linseed','castor',
  'jute','tobacco','tea','coffee','rubber','coconut','arecanut','cashew','pepper','cardamom',
  'turmeric','ginger','clove','cinnamon','nutmeg','vanilla','saffron','cumin','coriander',
  'fennel','fenugreek','garlic','onion','potato','tomato','brinjal','eggplant','chilli',
  'okra','cabbage','cauliflower','carrot','radish','beetroot','spinach','lettuce','cucumber',
  'pumpkin','watermelon','muskmelon','papaya','banana','mango','guava','pomegranate','grape',
  'apple','orange','lemon','lime','pineapple','jackfruit','litchi','sapota','fig','date',
  'pigeon pea','pigeonpea','chickpea','lentil','moong','urad','masoor','arhar','toor',
  'bajra','ragi','jowar','rajma','cowpea','horsegram','bengal gram','black gram','green gram',
  'red gram','pearl millet','finger millet','foxtail millet',
];
const KNOWN_SOILS = [
  'black soil','red soil','alluvial soil','laterite soil','sandy soil','clay soil',
  'loamy soil','sandy loam','clay loam','silt soil','peaty soil','saline soil',
  'alkaline soil','acidic soil','regur soil','desert soil','mountain soil','forest soil',
];
const KNOWN_DISEASES = [
  'blight','wilt','rust','smut','rot','mosaic','leaf spot','mildew','canker','scab',
  'blast','streak','dieback','anthracnose','damping off','crown rot','root rot','stem rot',
  'brown spot','sheath blight','bacterial leaf blight','tungro','false smut',
];
const KNOWN_PESTS = [
  'stem borer','aphid','whitefly','thrips','bollworm','armyworm','cutworm','leaf miner',
  'fruit fly','mealybug','scale insect','jassid','hopper','mite','nematode','weevil',
  'beetle','caterpillar','grub','termite','locust','shoot fly','plant hopper','brown hopper',
];
const KNOWN_TREATMENTS = [
  'neem oil','fungicide','pesticide','herbicide','insecticide','bio-control','integrated pest management',
  'crop rotation','seed treatment','bordeaux mixture','copper oxychloride','mancozeb',
  'carbendazim','trichoderma','pseudomonas','beauveria','neem extract','organic manure',
];
const KNOWN_LOCATIONS = [
  'tamil nadu','karnataka','kerala','andhra pradesh','telangana','maharashtra','gujarat',
  'rajasthan','madhya pradesh','uttar pradesh','bihar','west bengal','odisha','assam',
  'punjab','haryana','himachal pradesh','uttarakhand','jharkhand','chhattisgarh','goa',
];
const KNOWN_SEASONS = ['kharif','rabi','zaid','summer','winter','monsoon','spring','autumn'];

function extractFromText(text: string) {
  const lower = text.toLowerCase();
  const found: { name: string; type: string }[] = [];
  const seen = new Set<string>();

  const check = (terms: string[], type: string) => {
    for (const term of terms) {
      if (lower.includes(term) && !seen.has(term)) {
        seen.add(term);
        found.push({ name: term.split(' ').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' '), type });
      }
    }
  };

  check(KNOWN_CROPS, 'Crop');
  check(KNOWN_SOILS, 'Soil');
  check(KNOWN_DISEASES, 'Disease');
  check(KNOWN_PESTS, 'Pest');
  check(KNOWN_TREATMENTS, 'Treatment');
  check(KNOWN_LOCATIONS, 'Location');
  check(KNOWN_SEASONS, 'Season');
  return found;
}

function buildSyntheticGraph(queryText?: string, result?: QueryResponse): {
  elements: any[];
  coreNames: string[];
} {
  const query = (queryText || result?.result || result?.explanation || 'Agriculture query').trim();
  const queryLabel = query.length > 48 ? `${query.slice(0, 45)}...` : query;
  const intentLabel = result?.intent ? result.intent.replace(/_/g, ' ') : 'Query Context';
  const recommendationText = (result?.result || 'Generated guidance').split('\n')[0].trim();

  const queryNode = {
    data: {
      id: 'synthetic-query',
      label: queryLabel,
      type: 'Query',
      color: '#607d8b',
      size: 58,
      isCore: true,
    },
  };
  const intentNode = {
    data: {
      id: 'synthetic-intent',
      label: intentLabel,
      type: 'Scheme',
      color: TYPE_COLORS.Scheme,
      size: 46,
      isCore: true,
    },
  };
  const recNode = {
    data: {
      id: 'synthetic-rec',
      label: recommendationText.length > 50 ? `${recommendationText.slice(0, 47)}...` : recommendationText,
      type: 'Crop',
      color: TYPE_COLORS.Crop,
      size: 54,
      isCore: true,
    },
  };
  const soilNode = {
    data: {
      id: 'synthetic-soil',
      label: 'Soil Context',
      type: 'Soil',
      color: TYPE_COLORS.Soil,
      size: 42,
      isCore: false,
    },
  };

  return {
    elements: [
      queryNode,
      intentNode,
      recNode,
      soilNode,
      { data: { id: 'synthetic-e1', source: 'synthetic-query', target: 'synthetic-intent', label: 'ABOUT' } },
      { data: { id: 'synthetic-e2', source: 'synthetic-intent', target: 'synthetic-rec', label: 'SUGGESTS' } },
      { data: { id: 'synthetic-e3', source: 'synthetic-query', target: 'synthetic-soil', label: 'CONTEXT' } },
    ],
    coreNames: [queryLabel, intentLabel, recommendationText],
  };
}

/* ── Build Cytoscape elements from the response ─────────────────────────── */
function buildGraphElements(result: QueryResponse): {
  elements: any[];
  coreNames: string[];          // names of the response-specific nodes
} {
  // ─── Strategy 1: Use backend-provided subgraph when available ───
  const sg = result.subgraph;
  if (sg && sg.nodes && sg.nodes.length >= 2) {
    const cyNodes = sg.nodes.map((n) => {
      const nodeType = resolveType(n.label || '');
      return {
        data: {
          id: n.id,
          label: cleanName(n.name || n.label || n.id),
          type: nodeType,
          color: TYPE_COLORS[nodeType] || n.color || '#9e9e9e',
          size: nodeType === 'Crop' ? 55 : nodeType === 'Location' ? 50 : 42,
        },
      };
    });

    const cyEdges = (sg.links || []).map((link, i) => {
      const src = typeof link.source === 'object' ? link.source.id : link.source;
      const tgt = typeof link.target === 'object' ? link.target.id : link.target;
      return {
        data: {
          id: `e${i}`,
          source: src,
          target: tgt,
          label: (link.label || link.type || '').replace(/_/g, ' '),
        },
      };
    });

    return {
      elements: [...cyNodes, ...cyEdges],
      coreNames: cyNodes.map((n) => n.data.label),
    };
  }

  // ─── Strategy 2: Build from entities + structured_answer ───
  const nodes: Map<string, { id: string; label: string; type: string }> = new Map();
  const edges: { source: string; target: string; label: string }[] = [];

  const addNode = (id: string, label: string, type: string) => {
    const key = id.toLowerCase();
    if (!nodes.has(key)) {
      nodes.set(key, { id: key, label: cleanName(label), type });
    }
  };

  const addEdge = (src: string, tgt: string, label: string) => {
    edges.push({ source: src.toLowerCase(), target: tgt.toLowerCase(), label });
  };

  // Extract from entities
  const entitiesByType: Record<string, string[]> = {};
  if (result.entities) {
    for (const [typeName, values] of Object.entries(result.entities)) {
      const type = typeName.replace(/s$/, '');
      const nodeType = resolveType(type.charAt(0).toUpperCase() + type.slice(1));
      const namesList: string[] = [];
      if (Array.isArray(values)) {
        for (const v of values) {
          const name =
            (v as any).node_name || (v as any).text || (v as any).name || String(v);
          if (name) {
            addNode(name, name, nodeType);
            namesList.push(name);
          }
        }
      }
      entitiesByType[nodeType] = namesList;
    }
  }

  // Extract from structured_answer
  const sa = result.structured_answer || ({} as any);

  if (sa.crop || sa.threats) {
    const cropName = sa.crop || entitiesByType['Crop']?.[0];
    if (cropName) {
      addNode(cropName, cropName, 'Crop');
      for (const d of sa.threats?.diseases || []) {
        const dName = d.name || d.disease_name || d;
        if (dName && typeof dName === 'string') { addNode(dName, dName, 'Disease'); addEdge(cropName, dName, 'AFFECTED_BY'); }
      }
      for (const p of sa.threats?.pests || []) {
        const pName = p.name || p.pest_name || p;
        if (pName && typeof pName === 'string') { addNode(pName, pName, 'Pest'); addEdge(cropName, pName, 'ATTACKED_BY'); }
      }
    }
  }

  if (sa.disease_treatments || sa.pest_treatments) {
    for (const t of sa.disease_treatments?.treatments || []) {
      const tName = t.name || t.treatment_name || t;
      if (tName && typeof tName === 'string') { addNode(tName, tName, 'Treatment'); const d = entitiesByType['Disease']?.[0]; if (d) addEdge(d, tName, 'TREATED_BY'); }
    }
    for (const t of sa.pest_treatments?.treatments || []) {
      const tName = t.name || t.treatment_name || t;
      if (tName && typeof tName === 'string') { addNode(tName, tName, 'Treatment'); const p = entitiesByType['Pest']?.[0]; if (p) addEdge(p, tName, 'CONTROLLED_BY'); }
    }
  }

  if (sa.suitable_crops?.length || sa.soil_info?.soil_type) {
    const soilType = sa.soil_info?.soil_type || entitiesByType['Soil']?.[0];
    if (soilType) {
      addNode(soilType, soilType, 'Soil');
      for (const c of sa.suitable_crops || []) {
        const cName = c.name || c.crop_name || c;
        if (cName && typeof cName === 'string') { addNode(cName, cName, 'Crop'); addEdge(soilType, cName, 'SUITABLE_FOR'); }
      }
    }
  }

  if (sa.schemes && Array.isArray(sa.schemes)) {
    for (const s of sa.schemes) {
      const sName = s.name || s.scheme_name || s;
      if (sName && typeof sName === 'string') { addNode(sName, sName, 'Scheme'); const crop = entitiesByType['Crop']?.[0]; if (crop) addEdge(sName, crop, 'BENEFITS'); }
    }
  }

  // Evidence nodes
  if (result.evidence_nodes) {
    for (const ev of result.evidence_nodes) {
      addNode(ev.name, ev.name, resolveType(ev.type || 'Crop'));
    }
  }

  // ─── Strategy 3: Mine the response text when we still have <2 nodes ───
  if (nodes.size < 2) {
    const combinedText = [result.result || '', result.explanation || ''].join(' ');
    const textEntities = extractFromText(combinedText);
    for (const te of textEntities) {
      addNode(te.name, te.name, te.type);
      if (!entitiesByType[te.type]) entitiesByType[te.type] = [];
      entitiesByType[te.type].push(te.name);
    }
  }

  // Auto-infer relationships if none created
  if (edges.length === 0) {
    const crops = entitiesByType['Crop'] || [];
    const diseases = entitiesByType['Disease'] || [];
    const pests = entitiesByType['Pest'] || [];
    const treatments = entitiesByType['Treatment'] || [];
    const locations = entitiesByType['Location'] || [];
    const soils = entitiesByType['Soil'] || [];
    for (const c of crops) {
      for (const d of diseases) addEdge(c, d, 'AFFECTED_BY');
      for (const p of pests) addEdge(c, p, 'ATTACKED_BY');
      for (const l of locations) addEdge(c, l, 'GROWS_IN');
      for (const s of soils) addEdge(s, c, 'SUITABLE_FOR');
    }
    for (const d of diseases) { for (const t of treatments) addEdge(d, t, 'TREATED_BY'); }
    for (const p of pests) { for (const t of treatments) addEdge(p, t, 'CONTROLLED_BY'); }
  }

  // Fallback: star topology from first node
  if (edges.length === 0 && nodes.size > 1) {
    const allNodes = Array.from(nodes.values());
    for (let i = 1; i < allNodes.length; i++) addEdge(allNodes[0].id, allNodes[i].id, 'RELATED_TO');
  }

  // Build Cytoscape elements — remove disconnected nodes
  const edgeSet = new Set<string>();
  const validEdges = edges.filter((e) => {
    if (e.source === e.target) return false;
    if (!nodes.has(e.source) || !nodes.has(e.target)) return false;
    const key = `${e.source}->${e.target}:${e.label}`;
    if (edgeSet.has(key)) return false;
    edgeSet.add(key);
    return true;
  });

  // Collect IDs that participate in at least one edge
  const connectedIds = new Set<string>();
  for (const e of validEdges) {
    connectedIds.add(e.source);
    connectedIds.add(e.target);
  }

  const cyNodes = Array.from(nodes.values())
    .filter((n) => connectedIds.has(n.id))
    .map((n) => ({
      data: {
        id: n.id,
        label: n.label,
        type: n.type,
        color: TYPE_COLORS[n.type] || '#9e9e9e',
        size: n.type === 'Crop' ? 55 : n.type === 'Location' ? 50 : 42,
      },
    }));

  const cyEdges = validEdges.map((e, i) => ({
    data: { id: `e${i}`, source: e.source, target: e.target, label: e.label.replace(/_/g, ' ') },
  }));

  return {
    elements: [...cyNodes, ...cyEdges],
    coreNames: cyNodes.map((n) => n.data.label),
  };
}

/* ── Component ──────────────────────────────────────────────────────────── */
export default function ResponseSubgraph({ result, fallbackResult, queryText }: ResponseSubgraphProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const [selectedNode, setSelectedNode] = useState<{ label: string; type: string; isCore: boolean } | null>(null);
  const [expanded, setExpanded] = useState(true);
  const [poolData, setPoolData] = useState<any>(null);
  const [poolLoading, setPoolLoading] = useState(false);

  /* ── 1. Build the core graph and optionally fall back to a previous response ─── */
  const primaryGraph = useMemo(() => buildGraphElements(result), [result]);
  const fallbackGraph = useMemo(
    () => (fallbackResult ? buildGraphElements(fallbackResult) : { elements: [], coreNames: [] }),
    [fallbackResult]
  );
  const shouldUseFallback = primaryGraph.coreNames.length < 2 && fallbackGraph.coreNames.length >= 2;
  const shouldUseSynthetic = primaryGraph.coreNames.length < 2 && fallbackGraph.coreNames.length < 2;
  const syntheticGraph = useMemo(() => buildSyntheticGraph(queryText, result), [queryText, result]);
  const coreElements = shouldUseSynthetic ? syntheticGraph.elements : (shouldUseFallback ? fallbackGraph.elements : primaryGraph.elements);
  const coreNames = shouldUseSynthetic ? syntheticGraph.coreNames : (shouldUseFallback ? fallbackGraph.coreNames : primaryGraph.coreNames);
  const coreNodeCount = coreElements.filter((e: any) => !e.data.source).length;

  /* ── 2. Fetch neighbourhood pool from Neo4j ─── */
  useEffect(() => {
    if (coreNames.length === 0) return;
    let cancelled = false;
    setPoolLoading(true);
    getKGNeighborhood(coreNames)
      .then((data) => { if (!cancelled) setPoolData(data); })
      .catch(() => {})
      .finally(() => { if (!cancelled) setPoolLoading(false); });
    return () => { cancelled = true; };
  }, [coreNames.join('|')]);

  /* ── 3. Merge pool + core into a single Cytoscape element set ─── */
  const { mergedElements, totalNodes, totalEdges, presentTypes } = useMemo(() => {
    const nodeMap = new Map<string, any>();
    const edgeList: any[] = [];
    const edgeKeySet = new Set<string>();
    const types = new Set<string>();

    // Build set of core name stems for matching (lowercase, no suffix)
    const coreStems = new Set(coreNames.map((n) => n.toLowerCase()));
    // Also extract individual significant words from core names for fuzzy matching
    const coreWords = new Set<string>();
    for (const stem of coreStems) {
      for (const w of stem.split(/\s+/)) {
        if (w.length >= 3) coreWords.add(w); // skip tiny words
      }
    }

    // Helper: does a pool-node name match any core entity?
    const matchesCore = (name: string): boolean => {
      const lower = name.toLowerCase().replace(/_/g, ' ');
      for (const stem of coreStems) {
        if (lower.includes(stem)) return true;
      }
      const words = lower.split(/[\s_]+/);
      for (const w of words) {
        if (w.length >= 3 && coreWords.has(w)) return true;
      }
      return false;
    };

    // ── Always add core nodes first — they represent the response ──
    const coreTypes = new Set<string>();
    for (const el of coreElements) {
      if (!el.data.source) {
        coreTypes.add(el.data.type);
        types.add(el.data.type);
        nodeMap.set(el.data.id, {
          data: { ...el.data, isCore: true, size: el.data.type === 'Crop' ? 60 : el.data.type === 'Location' ? 54 : 48 },
        });
      }
    }
    // Core edges
    for (const el of coreElements) {
      if (el.data.source) {
        const key = `${el.data.source}->${el.data.target}:${el.data.label}`;
        if (!edgeKeySet.has(key)) {
          edgeKeySet.add(key);
          edgeList.push({ data: { ...el.data, isCore: true } });
        }
      }
    }

    if (poolData && poolData.nodes && poolData.nodes.length > 0) {
      // ── Pool nodes: all types included to create dense KG backdrop ──
      for (const n of poolData.nodes) {
        const ntype = resolveType(n.type || '');
        const nid = n.id;
        if (nodeMap.has(nid)) continue;
        types.add(ntype);
        const isCore = matchesCore(n.name || '');
        nodeMap.set(nid, {
          data: {
            id: nid,
            label: cleanName(n.name || nid),
            type: ntype,
            color: TYPE_COLORS[ntype] || n.color || '#9e9e9e',
            size: isCore ? (ntype === 'Crop' ? 50 : 40) : 18,
            isCore,
          },
        });
      }

      // Pool edges — only between nodes that made it into nodeMap
      for (const e of poolData.edges || []) {
        const src = e.source;
        const tgt = e.target;
        if (src === tgt || !nodeMap.has(src) || !nodeMap.has(tgt)) continue;
        const lbl = (e.label || 'RELATED_TO').replace(/_/g, ' ');
        const key = `${src}->${tgt}:${lbl}`;
        if (edgeKeySet.has(key)) continue;
        edgeKeySet.add(key);
        const srcCore = nodeMap.get(src)?.data.isCore;
        const tgtCore = nodeMap.get(tgt)?.data.isCore;
        edgeList.push({
          data: {
            id: `pe${edgeList.length}`,
            source: src,
            target: tgt,
            label: lbl,
            isCore: srcCore && tgtCore,
          },
        });
      }
    }

    {
      // Ensure core-only edges are always present even without pool
      for (const el of coreElements) {
        if (el.data.source) {
          const key = `${el.data.source}->${el.data.target}:${el.data.label}`;
          if (!edgeKeySet.has(key)) {
            edgeKeySet.add(key);
            edgeList.push({ data: { ...el.data, isCore: true } });
          }
        }
      }
    }

    const allElements = [...Array.from(nodeMap.values()), ...edgeList];
    return {
      mergedElements: allElements,
      totalNodes: nodeMap.size,
      totalEdges: edgeList.length,
      presentTypes: Array.from(types),
    };
  }, [coreElements, poolData]);

  /* ── 4. Render with Cytoscape ─── */
  useEffect(() => {
    if (!containerRef.current || !expanded || mergedElements.length === 0) return;

    const timer = setTimeout(() => {
      if (!containerRef.current) return;

      const cy = cytoscape({
        container: containerRef.current,
        elements: mergedElements,
        style: [
          /* ── Core (highlighted) nodes ── */
          {
            selector: 'node[?isCore]',
            style: {
              'background-color': 'data(color)',
              label: 'data(label)',
              width: 'data(size)',
              height: 'data(size)',
              'text-valign': 'bottom',
              'text-halign': 'center',
              'font-size': '12px',
              'font-weight': 'bold',
              color: '#111',
              'text-outline-width': 3,
              'text-outline-color': '#fff',
              'border-width': 3.5,
              'border-color': '#fff',
              'text-margin-y': 6,
              'z-index': 20,
              'overlay-opacity': 0,
            },
          },
          /* ── Pool (context) nodes ── */
          {
            selector: 'node[!isCore]',
            style: {
              'background-color': 'data(color)',
              label: 'data(label)',
              width: 'data(size)',
              height: 'data(size)',
              'text-valign': 'bottom',
              'text-halign': 'center',
              'font-size': '6px',
              'font-weight': 'normal',
              color: '#bbb',
              'text-outline-width': 1,
              'text-outline-color': '#fff',
              'border-width': 0.5,
              'border-color': '#e8e8e8',
              'text-margin-y': 3,
              opacity: 0.22,
              'z-index': 3,
            },
          },
          /* ── Core edges (reasoning chain — the "why") ── */
          {
            selector: 'edge[?isCore]',
            style: {
              width: 4,
              'line-color': '#455a64',
              'target-arrow-color': '#37474f',
              'target-arrow-shape': 'triangle',
              'arrow-scale': 1.4,
              'curve-style': 'bezier',
              label: 'data(label)',
              'font-size': '12px',
              'font-weight': 'bold',
              color: '#263238',
              'text-rotation': 'autorotate',
              'text-margin-y': -12,
              'text-outline-width': 2,
              'text-outline-color': '#fff',
              'text-background-color': '#fff',
              'text-background-opacity': 0.8,
              'text-background-padding': '3px',
              'z-index': 15,
            },
          },
          /* ── Pool edges ── */
          {
            selector: 'edge[!isCore]',
            style: {
              width: 0.5,
              'line-color': '#e8e8e8',
              'target-arrow-color': '#e8e8e8',
              'target-arrow-shape': 'triangle',
              'arrow-scale': 0.5,
              'curve-style': 'bezier',
              label: '',
              opacity: 0.15,
              'z-index': 1,
            },
          },
          /* ── Click interactions ── */
          {
            selector: '.click-dim',
            style: { opacity: 0.08 },
          },
          {
            selector: '.click-highlight',
            style: { opacity: 1, 'z-index': 30 },
          },
        ],
        layout: {
          name: 'cose',
          animate: true,
          animationDuration: 1000,
          fit: true,
          padding: 30,
          nodeOverlap: 30,
          idealEdgeLength: () => totalNodes <= 10 ? 130 : totalNodes <= 30 ? 90 : 70,
          nodeRepulsion: () => totalNodes <= 10 ? 600000 : totalNodes <= 30 ? 300000 : 200000,
          gravity: 0.8,
          gravityRange: 1.5,
          nestingFactor: 0.1,
          numIter: 1500,
          randomize: false,
        } as any,
        minZoom: 0.3,
        maxZoom: 3,
        wheelSensitivity: 0.25,
      });

      /* Click a node: highlight it + its neighbourhood */
      cy.on('tap', 'node', (event) => {
        const node = event.target;
        const isCore = node.data('isCore');
        setSelectedNode({ label: node.data('label'), type: node.data('type'), isCore });
        cy.elements().removeClass('click-highlight click-dim');
        const hood = node.neighborhood().add(node);
        hood.addClass('click-highlight');
        cy.elements().not(hood).addClass('click-dim');
      });

      /* Click background: reset */
      cy.on('tap', (event) => {
        if (event.target === cy) {
          setSelectedNode(null);
          cy.elements().removeClass('click-highlight click-dim');
        }
      });

      cyRef.current = cy;
    }, 80);

    return () => {
      clearTimeout(timer);
      if (cyRef.current) {
        cyRef.current.destroy();
        cyRef.current = null;
      }
    };
  }, [mergedElements, expanded, totalNodes]);

  return (
    <div className="response-subgraph">
      <div className="response-subgraph-header" onClick={() => setExpanded(!expanded)}>
        <div className="rsg-title">
          <span className="rsg-icon">🔗</span>
          <h3>Knowledge Subgraph</h3>
          <span className="rsg-count">
            {coreNodeCount} matched · {totalNodes} total nodes · {totalEdges} relationships
          </span>
          {poolLoading && <span className="rsg-loading">loading context…</span>}
        </div>
        <span className={`rsg-chevron ${expanded ? 'open' : ''}`}>▾</span>
      </div>

      {expanded && (
        <div className="rsg-body">
          {/* Legend */}
          <div className="rsg-legend">
            {presentTypes.map((t) => (
              <span key={t} className="rsg-legend-item">
                <span className="rsg-legend-dot" style={{ backgroundColor: TYPE_COLORS[t] || '#9e9e9e' }} />
                {TYPE_EMOJI[t] || ''} {t}
              </span>
            ))}
            <span className="rsg-legend-sep">|</span>
            <span className="rsg-legend-item">
              <span className="rsg-legend-dot rsg-legend-core" /> Response
            </span>
            <span className="rsg-legend-item">
              <span className="rsg-legend-dot rsg-legend-pool" /> KG Context
            </span>
          </div>

          {/* Canvas */}
          <div className="rsg-canvas-wrap">
            <div ref={containerRef} className="rsg-canvas" />
            {selectedNode && (
              <div className={`rsg-tooltip ${selectedNode.isCore ? 'rsg-tooltip-core' : 'rsg-tooltip-pool'}`}>
                <span
                  className="rsg-tooltip-badge"
                  style={{ backgroundColor: TYPE_COLORS[selectedNode.type] || '#9e9e9e' }}
                >
                  {selectedNode.type}
                </span>
                <span className="rsg-tooltip-label">{selectedNode.label}</span>
                <span className="rsg-tooltip-tag">{selectedNode.isCore ? '⭐ Response' : 'KG Context'}</span>
              </div>
            )}
          </div>

          <div className="rsg-hint">Scroll to zoom</div>
        </div>
      )}
    </div>
  );
}
