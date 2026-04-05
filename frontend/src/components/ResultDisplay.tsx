import { QueryResponse } from "../types";
import AgentTrace from "./AgentTrace";
import EvidencePanel from "./EvidencePanel";
import AlertsPanel from "./AlertsPanel";
import ResponseSubgraph from "./ResponseSubgraph";

interface ResultDisplayProps {
  result: QueryResponse;
  queryText?: string;
  graphFallbackResult?: QueryResponse | null;
}

function parseFormattedText(text: string) {
  // Parse template-formatted text with emojis and structure
  const lines = text.split('\n');
  const elements: JSX.Element[] = [];
  
  lines.forEach((line, idx) => {
    if (!line.trim()) {
      elements.push(<br key={`br-${idx}`} />);
      return;
    }
    
    // Headers (🌾, 💊, 🌱, etc.)
    if (line.match(/^[🌾💊🌱📊💰📈🐛⚠️✅🪲💡📋]/)) {
      elements.push(
        <h3 key={idx} className="result-header-line">
          {line}
        </h3>
      );
    }
    // List items (numbered or bulleted)
    else if (line.match(/^\s+\d+\./)) {
      elements.push(
        <div key={idx} className="result-list-item numbered">
          {line.trim()}
        </div>
      );
    }
    else if (line.match(/^\s+[•·]/)) {
      elements.push(
        <div key={idx} className="result-list-item bulleted">
          {line.trim()}
        </div>
      );
    }
    // Bold text (**text**)
    else if (line.includes('**')) {
      const parts = line.split('**');
      elements.push(
        <p key={idx} className="result-text">
          {parts.map((part, i) => 
            i % 2 === 1 ? <strong key={i}>{part}</strong> : part
          )}
        </p>
      );
    }
    // Regular text
    else {
      elements.push(
        <p key={idx} className="result-text">
          {line}
        </p>
      );
    }
  });
  
  return elements;
}

export default function ResultDisplay({ result, queryText, graphFallbackResult }: ResultDisplayProps) {
  const hasEntities = result.entities && Object.keys(result.entities).length > 0;
  const isOutOfScope = result.intent === "OUT_OF_SCOPE";
  const isFailure = result.structured_answer?.status === "no_entities" || 
                    result.structured_answer?.status === "out_of_scope";

  return (
    <div className={`result-card ${isFailure ? 'result-failure' : 'result-success'}`} role="region" aria-label="Query result">

      <div className="result-content">
        {/* 1. Main Answer */}
        {result.result && (
          <div className="answer-section">
            <div className="answer-content">
              {parseFormattedText(result.result)}
            </div>
          </div>
        )}

        {/* Explanation - Template Formatted with Structure */}
        {result.explanation && (
          <div className="explanation-section">
            <div className="explanation-content">
              {parseFormattedText(result.explanation)}
            </div>
          </div>
        )}

        {/* Suggestions for failed queries */}
        {result.structured_answer?.suggestions && (
          <div className="suggestions-section">
            <h4>💡 Try these instead:</h4>
            <ul className="suggestions-list">
              {result.structured_answer.suggestions.map((suggestion, idx) => (
                <li key={idx}>{suggestion}</li>
              ))}
            </ul>
          </div>
        )}

        {/* 2. Agents Triggered */}
        {result.agents_triggered && result.agents_triggered.length > 0 && (
          <div className="mt-4">
            <AgentTrace agents={result.agents_triggered} />
          </div>
        )}

        {/* 3. Evidence Nodes */}
        {result.evidence_nodes && result.evidence_nodes.length > 0 && (
          <div className="mt-4">
            <EvidencePanel nodes={result.evidence_nodes} />
          </div>
        )}

        {/* 4. Smart Alerts */}
        {result.alerts && result.alerts.length > 0 && (
          <div className="mt-4">
            <AlertsPanel alerts={result.alerts} />
          </div>
        )}

        {/* 5. Response-specific KG Subgraph */}
        <ResponseSubgraph result={result} fallbackResult={graphFallbackResult || undefined} queryText={queryText} />
      </div>
    </div>
  );
}
