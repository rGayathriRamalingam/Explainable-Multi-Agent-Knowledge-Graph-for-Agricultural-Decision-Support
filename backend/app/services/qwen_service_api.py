"""
Qwen Service using HuggingFace InferenceClient
Uses official HF client library - handles API changes automatically
"""

from huggingface_hub import InferenceClient
import logging
import os
import re
import json
from pathlib import Path
import httpx

logger = logging.getLogger(__name__)

# Load Tamil dictionary
DICTIONARY_PATH = Path(__file__).parent.parent.parent / "tamil_agricultural_dictionary.txt"
TAMIL_CONTEXT = ""

if DICTIONARY_PATH.exists():
    with open(DICTIONARY_PATH, 'r', encoding='utf-8') as f:
        TAMIL_CONTEXT = f.read()
    logger.info("✅ Tamil agricultural dictionary loaded")
else:
    logger.warning("⚠️ Tamil dictionary not found")


class QwenServiceAPI:
    def __init__(self, hf_token=None):
        """
        Initialize Qwen service with HuggingFace InferenceClient
        
        Args:
            hf_token: HuggingFace API token (get from https://huggingface.co/settings/tokens)
                     Or set HF_TOKEN environment variable
        """
        self.hf_token = hf_token or os.getenv("HF_TOKEN")
        if not self.hf_token:
            raise ValueError("HuggingFace token required. Get it from https://huggingface.co/settings/tokens")
        
        # Use official HF client
        self.client = InferenceClient(token=self.hf_token)
        self.model = "Qwen/Qwen2.5-7B-Instruct"
        self.chat_api_url = os.getenv("HF_CHAT_API_URL", "https://router.huggingface.co/v1/chat/completions")
        
        logger.info("✅ Qwen API service initialized")
    
    def translate_to_english(self, query: str, source_language: str) -> str:
        """
        Translate Tamil/Hindi/English query to English
        
        Args:
            query: User query in Tamil/Hindi/English
            source_language: 'tamil', 'hindi', or 'english'
        
        Returns:
            Translated English query
        """
        if source_language.lower() == "english":
            return query
        
        lang_name = source_language.capitalize()
        
        # Add Tamil dictionary context for better translation
        if source_language.lower() == "tamil" and TAMIL_CONTEXT:
            prompt = f"""You are an agricultural AI assistant. Use this Tamil-English dictionary:

{TAMIL_CONTEXT[:2000]}

IMPORTANT: Keep entity IDs like Wheat_Var_661, Cotton_Var_123 EXACTLY as they are. Do NOT translate them.

Translate this Tamil query to English:

Tamil: {query}

English translation (keep entity IDs unchanged):"""
        else:
            prompt = f"Translate {lang_name} to English. Preserve entity IDs exactly.\\n\\n{lang_name}: {query}"
        
        return self._generate(prompt, max_tokens=100)
    
    def generate_response(
        self,
        query: str,
        kg_data: dict,
        target_language: str,
        intent: str = "GENERAL",
        kg_relevant: bool = True,
    ) -> str:
        """
        Generate response in target language.
        If kg_relevant=True, KG data is used as grounding context.
        If kg_relevant=False, Qwen answers from its own agricultural knowledge.
        """
        kg_text = self._format_kg_data(kg_data, intent) if kg_relevant else ""

        # Normalise language codes
        _lang_norm = {
            "english": "en", "en": "en",
            "tamil": "ta",  "ta": "ta",
            "hindi":  "hi",  "hi": "hi",
        }
        lang_code = _lang_norm.get(target_language.lower(), "en")
        lang_instruction = {
            "ta": "You MUST write your entire response in Tamil script (தமிழ்). Use correct Tamil agricultural vocabulary.",
            "hi": "You MUST write your entire response in Hindi (हिंदी).",
            "en": "Respond in simple, clear English suitable for a farmer.",
        }[lang_code]

        # Add Tamil vocabulary hints for translation accuracy
        tamil_hint = ""
        if lang_code == "ta" and TAMIL_CONTEXT:
            tamil_hint = f"\nTamil agricultural vocabulary reference:\n{TAMIL_CONTEXT[:1000]}\n"

        intent_guidance = {
            "DIAGNOSIS": (
                "You are diagnosing crop diseases and pests. "
                "List the specific disease/pest names found, their severity levels, and incidence rates from the data. "
                "Highlight the highest-severity threats first. Give practical field advice."
            ),
            "RISK_ASSESSMENT": (
                "You are assessing agricultural risk for a crop. "
                "List specific threats with exact severity and incidence values from the data. "
                "Classify each as high/medium/low risk. Prioritize urgent action items."
            ),
            "TREATMENT": (
                "You are recommending treatments. "
                "List each treatment by name with its efficacy score from the data. "
                "Group into chemical, biological, and cultural methods. "
                "Recommend the top 2-3 most effective options."
            ),
            "SUITABILITY": (
                "You are recommending crops for specific growing conditions. "
                "For each crop in the data, explain why it suits the soil or location "
                "(mention yield in kg/ha, water requirement, pH range, input cost). "
                "Rank from most to least suitable and give a clear top recommendation."
            ),
            "CONTRASTIVE": (
                "You are comparing crops side by side. "
                "For each crop, cite the exact yield (kg/ha), MSP price (Rs/quintal), "
                "duration (days), water requirement, and input cost from the data. "
                "End with a clear recommendation of which crop is better and why."
            ),
            "YIELD_QUERY": (
                "You are explaining crop yield and economics. "
                "State the actual yield in kg/ha and MSP price from the data. "
                "Estimate approximate revenue per hectare (yield in kg x MSP per kg). "
                "Suggest how the farmer can maximize returns."
            ),
            "SCHEME_LOOKUP": (
                "You are explaining government agricultural schemes. "
                "For each scheme in the data, clearly state its name, type, focus area, and what "
                "specific benefit it gives to the farmer. List high-priority schemes first. "
                "Tell the farmer how to access these schemes."
            ),
            "CROP_CONFLICT": (
                "You are analyzing crop rotation conflicts. "
                "State which crops conflict and the exact reason (nutrient competition, allelopathy, "
                "same season) from the data. If no conflicts are found, explicitly say so and "
                "suggest safe rotation options using the crop data provided."
            ),
            "COUNTERFACTUAL": (
                "You are doing a what-if scenario analysis. "
                "Use the crop's exact temperature range, pH range, water requirement, and duration "
                "from the data to evaluate whether the farmer's scenario is feasible. "
                "Be specific about which conditions match or do not match."
            ),
            "WHAT_IF": (
                "You are doing a what-if scenario analysis. "
                "Use the crop's exact temperature range, pH range, water requirement, and duration "
                "from the data to evaluate whether the farmer's scenario is feasible."
            ),
        }.get(intent, "You are an expert agricultural advisor helping a Tamil Nadu farmer.")

        if kg_relevant and kg_text:
            kg_section = f"\nKnowledge Graph data retrieved from Neo4j:\n{kg_text}\n"
            kg_rule = "- Use the Knowledge Graph data above to ground your answer with specific values."
            user_msg = f"""Farmer's question: {query}
{kg_section}
Answer the farmer's question, using the Knowledge Graph data where relevant and extending with your agricultural knowledge."""
        else:
            kg_rule = "- Answer from your agricultural knowledge. Be specific and practical."
            user_msg = f"""Farmer's question: {query}

Answer this agricultural question using your expert knowledge. Give specific, practical advice a Tamil Nadu farmer can act on."""

        system_msg = f"""{intent_guidance}

FORMAT YOUR RESPONSE — follow exactly:
1. ONE clear sentence that directly answers the question. DO NOT start with "Yes" or "No" unless the question explicitly asks for yes/no. For "What crop" questions, directly state the crop name. For "Which crop" questions, directly state the crop name. State the recommendation upfront.
2. **Key Points:** 3-5 concise bullet points (use - prefix) covering the most important facts. Each bullet should be one line.
3. **Recommendation:** One actionable sentence the farmer can act on immediately.

FORMATTING RULES — apply to every response, regardless of intent:
- Use **bold** (double asterisks) to label section headings and key terms.
- Use numbered lists for sequential steps; use - bullets for parallel facts.
- Keep the total response under 180 words. Prioritise clarity over completeness.
- Do NOT use emoji.
- NEVER say: "No direct answer", "data not provided", "insufficient data", or similar refusal-style phrases.
- If data is incomplete, still provide the best practical recommendation and clearly state assumptions in one short line.
- {kg_rule}
- NEVER invent numbers; only cite values present in the data or well-known agronomic facts.
- CRITICAL: Be consistent - if you recommend Crop X in the opening sentence, do NOT explain why Crop Y is better in the detailed breakdown. Stick to ONE recommendation throughout.
- CRITICAL: Do NOT start with "Yes" or "No" unless the user's question is explicitly asking for confirmation (e.g., "Is cotton good for black soil?"). For "What crop" or "Which crop" questions, directly state the crop name.
- {lang_instruction}{tamil_hint}"""

        return self._generate_with_system(system_msg, user_msg, max_tokens=450)

    def generate_explanation(self, query: str, kg_data: dict, target_language: str, intent: str = "GENERAL", kg_relevant: bool = True, answer_given: str = None) -> str:
        """
        Second Qwen call — generates the detailed analytical breakdown shown in the Explanation tab.
        More verbose than generate_response(); covers data comparisons, reasoning, and context.
        
        Args:
            answer_given: The answer from generate_response() to ensure consistency
        """
        kg_text = self._format_kg_data(kg_data, intent) if kg_relevant else ""

        _lang_norm = {"english": "en", "en": "en", "tamil": "ta", "ta": "ta", "hindi": "hi", "hi": "hi"}
        lang_code = _lang_norm.get(target_language.lower(), "en")
        lang_instruction = {
            "ta": "Write the entire explanation in Tamil script (தமிழ்).",
            "hi": "Write the entire explanation in Hindi (हिंदी).",
            "en": "Write in clear English.",
        }[lang_code]

        tamil_hint = ""
        if lang_code == "ta" and TAMIL_CONTEXT:
            tamil_hint = f"\nTamil agricultural vocabulary reference:\n{TAMIL_CONTEXT[:800]}\n"

        if kg_relevant and kg_text:
            data_block = f"\nKnowledge Graph data:\n{kg_text}\n"
            data_rule = "- Reference specific values from the KG data to justify each point."
        else:
            data_block = ""
            data_rule = "- Use well-known agronomic knowledge to justify each point."

        # When no KG data, ask Qwen to also emit a compact structured PROPERTIES block
        props_instruction = ""
        if not kg_relevant:
            props_instruction = """

After your explanation, append a structured block EXACTLY as shown (no extra text, no markdown):

---PROPERTIES---
property_key | compact_value
---END---

Rules for the PROPERTIES block:
- Use snake_case keys such as: temperature, ph, water_requirement, duration, yield, season, soil_type, compatibility, cost, growth_period
- Values must be compact: "Crop1: X, Crop2: Y" or a single phrase like "Not compatible" or "Kharif season"
- Only include properties where you have specific known values — do NOT guess
- Maximum 10 properties"""

        system_msg = f"""You are an agricultural data analyst explaining the reasoning behind a recommendation to a Tamil Nadu farmer.

FORMAT YOUR EXPLANATION — follow exactly:
**Why this answer:** One sentence restating the core conclusion. Use the actual crop name, not "Crop X" or placeholders.

**Detailed Breakdown:**
For each relevant factor (e.g. temperature, pH, water, duration, cost), write one bullet:
- **Factor name**: value / range — one-line explanation of what it means for the farmer.

**Limitations / Caveats:** (only if applicable) 1-2 bullet points on conditions where the answer may differ.

FORMATTING RULES:
- Use **bold** for factor names and section headings.
- Use - bullets throughout; no numbered lists here.
- Maximum 220 words. Every line must add value.
- Do NOT use emoji.
- NEVER use refusal-style wording such as "No direct answer" or "data not provided".
- If evidence is partial, explain assumptions and still give a practical recommendation.
- {data_rule}
- NEVER invent numbers.
- CRITICAL: Your explanation MUST support the answer given above. Do NOT contradict it. If the answer recommended Crop X, explain why Crop X is best - do NOT suddenly explain why Crop Y is better.
- CRITICAL: Use actual crop names from the data. Do NOT use placeholders like "Crop X" or "Crop Y". If the answer said "Cotton", use "Cotton" in the explanation. If the answer said "Paddy", use "Paddy".
- {lang_instruction}{tamil_hint}{props_instruction}"""

        user_msg = f"""Farmer's question: {query}{data_block}

You previously answered: "{answer_given if answer_given else '[generating first answer]'}"

CRITICAL INSTRUCTION:
Your explanation MUST explain why the crop mentioned in the answer above is the best choice.
The answer said: "{answer_given}"
Extract the crop name from that answer and use ONLY that crop in your explanation.
Do NOT recommend a different crop. Do NOT say "Crop X" or "Crop Y".

Provide the detailed analytical explanation supporting the answer above."""

        return self._generate_with_system(system_msg, user_msg, max_tokens=500)

    def generate_combined_response(
        self,
        query: str,
        kg_data: dict,
        target_language: str,
        intent: str = "GENERAL",
        kg_relevant: bool = True,
        weak_evidence: bool = False,
        allow_clarification: bool = True,
    ) -> dict:
        """
        Single Qwen call that returns answer + explanation following policy:
        - KG-first when relevant evidence exists
        - Fallback when KG has no relevant evidence
        - Optional clarification when evidence is weak
        """
        kg_text = self._format_kg_data(kg_data, intent) if kg_relevant else ""

        _lang_norm = {
            "english": "en", "en": "en",
            "tamil": "ta", "ta": "ta",
            "hindi": "hi", "hi": "hi",
        }
        lang_code = _lang_norm.get(target_language.lower(), "en")
        lang_instruction = {
            "ta": "Write in Tamil script (தமிழ்).",
            "hi": "Write in Hindi (हिंदी).",
            "en": "Write in clear English.",
        }[lang_code]

        section_labels = {
            "en": {
                "top": "Top Recommendation",
                "points": "Key Points",
                "recommendation": "Recommendation",
                "why": "Why this answer",
                "breakdown": "Detailed Breakdown",
                "caveats": "Limitations / Caveats",
            },
            "ta": {
                "top": "முக்கிய பரிந்துரை",
                "points": "முக்கிய குறிப்புகள்",
                "recommendation": "பரிந்துரை",
                "why": "இந்த பதிலின் காரணம்",
                "breakdown": "விரிவான பகுப்பு",
                "caveats": "வரம்புகள் / கவனிக்க வேண்டியவை",
            },
            "hi": {
                "top": "मुख्य सिफारिश",
                "points": "मुख्य बिंदु",
                "recommendation": "सिफारिश",
                "why": "इस उत्तर का कारण",
                "breakdown": "विस्तृत विश्लेषण",
                "caveats": "सीमाएँ / सावधानियाँ",
            },
        }[lang_code]

        # Determine policy mode hint from upstream signals.
        if kg_relevant and kg_text and "No data retrieved" not in kg_text:
            mode_hint = "kg_answer"
        elif weak_evidence and allow_clarification:
            mode_hint = "clarification"
        else:
            mode_hint = "fallback"

        system_msg = f"""You are an agricultural assistant following strict routing policy.

POLICY:
1) KG-first always.
2) If KG has sufficient relevant evidence, answer only from KG.
3) If KG has no relevant evidence, answer from your agricultural knowledge.
4) If evidence is weak and clarification mode is requested, ask one probing follow-up question instead of giving a final answer.

CURRENT MODE HINT: {mode_hint}

Return ONLY valid JSON (no markdown, no prose outside JSON) with exactly these keys:
{{
  "mode": "kg_answer|clarification|fallback",
  "answer": "string",
  "explanation": "string",
  "follow_up_question": "string"
}}

Rules:
- In mode=clarification, "answer" should repeat the same probing question and "follow_up_question" must be non-empty.
- In mode=kg_answer, ground with KG values and avoid invented numbers.
- In mode=fallback, provide practical guidance from general agricultural knowledge.
- For mode=kg_answer and mode=fallback, the "answer" MUST use this exact section format:
    {section_labels['top']}: <one clear crop/treatment recommendation sentence>
    {section_labels['points']}:
    - <4 to 8 concrete bullets with values when available>
    {section_labels['recommendation']}: <one action-oriented closing line>
- For mode=kg_answer, include numeric values from KG whenever available.
- The "explanation" MUST use this exact section format:
    {section_labels['why']}: <one sentence aligned with {section_labels['top']}>
    {section_labels['breakdown']}:
    - <factor 1>: <value/range + one-line reason>
    - <factor 2>: <value/range + one-line reason>
    - <factor 3>: <value/range + one-line reason>
    {section_labels['caveats']}:
    - <1 to 3 caveats if applicable>
- CRITICAL CONSISTENCY: the main recommendation in "answer" and "explanation" must be the same entity/crop/treatment. Do NOT recommend Sorghum in one section and Cotton in another.
- Do NOT return a minimal 2-3 line response unless mode=clarification.
- {lang_instruction}
"""

        if kg_relevant and kg_text and "No data retrieved" not in kg_text:
            user_msg = f"""Query: {query}
Intent: {intent}
Knowledge Graph data:\n{kg_text}

Apply policy and respond in JSON only."""
        else:
            user_msg = f"""Query: {query}
Intent: {intent}
Knowledge Graph data is unavailable or not relevant.

Apply policy and respond in JSON only."""

        raw = self._generate_with_system(system_msg, user_msg, max_tokens=900)
        parsed = self._parse_combined_json(raw)
        if parsed:
            return parsed

        # Defensive fallback when model does not return valid JSON
        if mode_hint == "clarification":
            q = "Could you share more details (crop, location, season, and symptoms) so I can give an accurate recommendation?"
            return {
                "mode": "clarification",
                "answer": q,
                "explanation": "Insufficient evidence to provide a precise recommendation.",
                "follow_up_question": q,
            }

        return {
            "mode": mode_hint,
            "answer": raw.strip() if raw else "I could not generate a response right now. Please try again.",
            "explanation": raw.strip() if raw else "",
            "follow_up_question": "",
        }

    def _parse_combined_json(self, text: str) -> dict:
        """Parse model JSON output for combined response contract."""
        if not text:
            return {}
        candidate = self._strip_code_fences(text.strip())

        # Try direct JSON first
        try:
            data = json.loads(candidate)
            return self._normalize_combined_payload(data)
        except Exception:
            pass

        # Fallback: extract first JSON object block
        match = re.search(r"\{[\s\S]*\}", candidate)
        if not match:
            return self._parse_combined_json_loose(candidate)
        try:
            data = json.loads(match.group(0))
            return self._normalize_combined_payload(data)
        except Exception:
            return self._parse_combined_json_loose(candidate)

    def _parse_combined_json_loose(self, text: str) -> dict:
        """Best-effort field extraction when strict JSON parsing fails."""
        if not text:
            return {}

        mode_match = re.search(r'"mode"\s*:\s*"?(kg_answer|clarification|fallback)"?', text, re.IGNORECASE)
        mode = (mode_match.group(1).lower() if mode_match else "fallback")

        answer = self._extract_quoted_field(text, "answer")
        explanation = self._extract_quoted_field(text, "explanation")
        follow_up = self._extract_quoted_field(text, "follow_up_question")

        if not (answer or explanation or follow_up):
            return {}

        return self._normalize_combined_payload({
            "mode": mode,
            "answer": answer,
            "explanation": explanation,
            "follow_up_question": follow_up,
        })

    def _extract_quoted_field(self, text: str, key: str) -> str:
        """Extract a quoted JSON field value, tolerating partial/truncated payloads."""
        m = re.search(rf'"{re.escape(key)}"\s*:\s*"', text)
        if not m:
            return ""

        i = m.end()
        buf = []
        escaped = False
        while i < len(text):
            ch = text[i]
            if escaped:
                buf.append(ch)
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                break
            else:
                buf.append(ch)
            i += 1

        raw = "".join(buf)
        if not raw:
            return ""

        # Unescape common JSON escapes without crashing on malformed sequences.
        raw = raw.replace("\\n", "\n").replace("\\t", "\t").replace('\\"', '"').replace("\\/", "/")
        return raw.strip()

    def _strip_code_fences(self, text: str) -> str:
        """Remove markdown code fences around JSON if present."""
        if not text:
            return ""
        stripped = text.strip()
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.IGNORECASE)
        stripped = re.sub(r"\s*```$", "", stripped)
        return stripped.strip()

    def _collapse_repetition(self, text: str, max_repeats: int = 5) -> str:
        """Collapse pathological immediate token repetitions from model loops."""
        if not text:
            return ""

        # Collapse same token repeated many times consecutively (works for Tamil too).
        pattern = re.compile(r"(\S+)(?:\s+\1){" + str(max_repeats) + r",}")
        text = pattern.sub(lambda m: " ".join([m.group(1)] * max_repeats), text)
        return text.strip()

    def _sanitize_combined_text(self, text: str) -> str:
        """Clean combined payload sections before returning downstream."""
        if not text:
            return ""
        cleaned = self._strip_code_fences(str(text).strip())
        cleaned = self._collapse_repetition(cleaned)
        return cleaned.strip()

    def _normalize_combined_payload(self, data: dict) -> dict:
        """Normalize and validate combined response payload."""
        if not isinstance(data, dict):
            return {}
        mode = str(data.get("mode", "fallback")).strip().lower()
        if mode not in {"kg_answer", "clarification", "fallback"}:
            mode = "fallback"
        answer = self._sanitize_combined_text(data.get("answer", ""))
        explanation = self._sanitize_combined_text(data.get("explanation", ""))
        follow_up = self._sanitize_combined_text(data.get("follow_up_question", ""))

        # Some generations nest JSON strings inside answer/explanation. Unwrap once.
        if answer and "\"answer\"" in answer and "\"explanation\"" in answer:
            nested = self._parse_combined_json_loose(answer)
            answer = nested.get("answer", answer)
            explanation = explanation or nested.get("explanation", "")
            follow_up = follow_up or nested.get("follow_up_question", "")

        if explanation and "\"answer\"" in explanation and "\"explanation\"" in explanation:
            nested = self._parse_combined_json_loose(explanation)
            explanation = nested.get("explanation", explanation)

        return {
            "mode": mode,
            "answer": answer,
            "explanation": explanation,
            "follow_up_question": follow_up,
        }

    def _format_kg_data(self, kg_data: dict, intent: str = "GENERAL") -> str:
        """Format KG data for Qwen prompt - handles all 9 unified_data structures."""
        lines = []

        # Helper: strip auto-generated _Var_ID or _ID suffix from node names
        _strip = re.compile(r'(?:_Var)?_\d+$', re.IGNORECASE)
        def _norm(name: str) -> str:
            return _strip.sub('', str(name)).strip()

        # ── DIAGNOSIS / RISK_ASSESSMENT ──────────────────────────────────────────
        if "threats" in kg_data:
            crop_raw = kg_data.get("crop", "the crop")
            crop_name = _norm(crop_raw) if isinstance(crop_raw, str) else str(crop_raw)
            threats = kg_data["threats"]
            diseases = threats.get("diseases", [])
            pests = threats.get("pests", [])
            lines.append(f"Crop: {crop_name}")
            if diseases:
                lines.append(f"Diseases affecting this crop ({len(diseases)} found):")
                for d in diseases[:8]:
                    incidence = d.get("incidence") or 0
                    risk_pct = int(float(incidence) * 100) if incidence else 0
                    sev = d.get("severity_on_crop") or d.get("severity", "Unknown")
                    risk_str = f" | Incidence: {risk_pct}%" if risk_pct else ""
                    lines.append(f"  {_norm(d.get('name',''))} | Type: {d.get('type', 'N/A')} | Severity: {sev}{risk_str}")
            if pests:
                lines.append(f"Pests attacking this crop ({len(pests)} found):")
                for p in pests[:8]:
                    prob = p.get("probability") or 0
                    prob_pct = int(float(prob) * 100) if prob else 0
                    ctrl = p.get("control_method", "")
                    prob_str = f" | Probability: {prob_pct}%" if prob_pct else ""
                    ctrl_str = f" | Control: {ctrl}" if ctrl else ""
                    lines.append(f"  {_norm(p.get('name',''))} | Damage: {p.get('damage_type', 'N/A')}{prob_str}{ctrl_str}")
            if not diseases and not pests:
                lines.append("No disease or pest records found in the Knowledge Graph for this crop.")

        # ── TREATMENT ────────────────────────────────────────────────────────────
        if "disease_treatments" in kg_data:
            dt = kg_data["disease_treatments"]
            treatments = dt.get("treatments", []) if isinstance(dt, dict) else []
            if treatments:
                lines.append(f"Disease treatments ({len(treatments)} options):")
                for t in treatments[:8]:
                    eff = t.get("efficacy") or 0
                    eff_pct = int(float(eff) * 100) if isinstance(eff, float) and eff <= 1.0 else int(eff or 0)
                    rec = t.get("recommendation") or t.get("cost_level", "")
                    eff_str = f" | Efficacy: {eff_pct}%" if eff_pct else ""
                    rec_str = f" | Level: {rec}" if rec else ""
                    lines.append(f"  {_norm(t.get('name',''))} | Type: {t.get('type', 'N/A')}{eff_str}{rec_str}")

        if "pest_treatments" in kg_data:
            pt = kg_data["pest_treatments"]
            treatments = pt.get("treatments", []) if isinstance(pt, dict) else []
            if treatments:
                lines.append(f"Pest control methods ({len(treatments)} options):")
                for t in treatments[:8]:
                    eff = t.get("efficacy") or 0
                    eff_pct = int(float(eff) * 100) if isinstance(eff, float) and eff <= 1.0 else int(eff or 0)
                    eff_str = f" | Efficacy: {eff_pct}%" if eff_pct else ""
                    lines.append(f"  {_norm(t.get('name',''))} | Type: {t.get('type', 'N/A')}{eff_str}")

        # ── SUITABILITY ───────────────────────────────────────────────────────────
        if "suitable_crops" in kg_data:
            crops = kg_data["suitable_crops"]
            soil_info = kg_data.get("soil_info", {})
            if soil_info:
                ph = soil_info.get("soil_ph") or ""
                stype = soil_info.get("soil_type") or ""
                if stype:
                    lines.append(f"Soil type: {stype}")
                if ph:
                    lines.append(f"Soil pH: {ph}")
        
            if crops:
                lines.append(f"Crops suitable for these conditions ({len(crops)} found):")
                for c in crops[:10]:
                    name = _norm(c.get("name", "Unknown"))
                    yield_val = c.get("yield") or c.get("yield_kg_per_hectare", 0)
                    water = c.get("water_requirement", "N/A")
                    cost = c.get("input_cost_level", "N/A")
                    ph_min = c.get("ph_min", "")
                    ph_max = c.get("ph_max", "")
                    suit = c.get("suitability_score")
                    ph_str = f" | pH range: {ph_min}-{ph_max}" if ph_min else ""
                    suit_str = f" | Suitability: {int(float(suit)*100)}%" if suit else ""
                    lines.append(f"  {name} | Yield: {yield_val:,} kg/ha | Water: {water} | Input cost: {cost}{ph_str}{suit_str}")
            else:
                lines.append("No crops found for these conditions in the Knowledge Graph.")

        # ── CONTRASTIVE ───────────────────────────────────────────────────────────
        if "comparison" in kg_data:
            crops = kg_data["comparison"]
            if crops:
                lines.append(f"Crop comparison ({len(crops)} crops):")
                for c in crops:
                    name = _norm(c.get("name", "Unknown"))
                    # _compare_crops uses short keys: yield, msp, duration, water, cost
                    yield_val = c.get("yield") or c.get("yield_kg_per_hectare", "N/A")
                    msp = c.get("msp") or c.get("msp_rs_per_quintal", "N/A")
                    dur = c.get("duration") or c.get("duration_days", "N/A")
                    water = c.get("water") or c.get("water_requirement", "N/A")
                    cost = c.get("cost") or c.get("input_cost_level", "N/A")
                    ph_min = c.get("ph_min", "")
                    ph_max = c.get("ph_max", "")
                    ph_str = f" | pH: {ph_min}-{ph_max}" if ph_min else ""
                    lines.append(f"  {name}: Yield={yield_val} kg/ha | MSP=Rs.{msp}/quintal | Duration={dur} days | Water={water} | Cost={cost}{ph_str}")

        # ── YIELD_QUERY ───────────────────────────────────────────────────────────
        if "crops" in kg_data and "comparison" not in kg_data and "suitable_crops" not in kg_data:
            crops = kg_data["crops"]
            if crops:
                lines.append(f"Crop yield and economic data ({len(crops)} crops):")
                for c in crops[:6]:
                    name = _norm(c.get("name", "Unknown"))
                    yield_val = c.get("yield") or c.get("yield_kg_per_hectare", "N/A")
                    msp = c.get("msp") or c.get("msp_rs_per_quintal", "N/A")
                    dur = c.get("duration") or c.get("duration_days", "N/A")
                    cat = c.get("category", "")
                    cat_str = f" | Category: {cat}" if cat else ""
                    lines.append(f"  {name}: Yield={yield_val} kg/ha | MSP=Rs.{msp}/quintal | Duration={dur} days{cat_str}")

        # ── SCHEME_LOOKUP ─────────────────────────────────────────────────────────
        if "schemes" in kg_data:
            schemes = kg_data["schemes"]
            if schemes:
                lines.append(f"Government schemes applicable ({len(schemes)} found):")
                for s in schemes[:10]:
                    name = _norm(s.get("name", "Unknown"))
                    stype = s.get("type", "N/A")
                    focus = s.get("focus_area", "")
                    desc = s.get("description", "")
                    priority = s.get("priority_level", "")
                    focus_str = f" | Focus: {focus}" if focus else ""
                    priority_str = f" | Priority: {priority}" if priority else ""
                    lines.append(f"  {name} ({stype}){focus_str}{priority_str}")
                    if desc:
                        lines.append(f"    Details: {desc}")
            else:
                lines.append("No government schemes found for these crops in the Knowledge Graph.")

        # ── CROP_CONFLICT ─────────────────────────────────────────────────────────
        if "conflicts" in kg_data:
            conflicts = kg_data["conflicts"]
            if conflicts:
                lines.append(f"Crop rotation conflicts found ({len(conflicts)}):")
                for c in conflicts[:6]:
                    reason = c.get("reason") or c.get("conflict_type", "Unknown reason")
                    sev = c.get("severity", "")
                    sev_str = f" | Severity: {sev}" if sev else ""
                    lines.append(f"  {_norm(c.get('crop1',''))} + {_norm(c.get('crop2',''))} | Reason: {reason}{sev_str}")
            else:
                lines.append("No rotation conflicts found between these crops.")

        # ── COUNTERFACTUAL / WHAT_IF ──────────────────────────────────────────────
        # Crop agent data (used in COUNTERFACTUAL and also for RISK_ASSESSMENT fallback)
        if "crop" in kg_data and isinstance(kg_data["crop"], dict):
            crop_list = kg_data["crop"].get("crops", [])
            if crop_list:
                c = crop_list[0]
                crop_display = re.sub(r'(?:_Var)?_\d+$', '', c.get('name', 'this crop')).strip()
                lines.append(f"Crop requirements for {crop_display}:")
                lines.append(f"  Temperature: {c.get('temp_min_c')}-{c.get('temp_max_c')} degrees C")
                lines.append(f"  pH range: {c.get('ph_min')}-{c.get('ph_max')}")
                lines.append(f"  Water requirement: {c.get('water_requirement')}")
                lines.append(f"  Duration: {c.get('duration_days')} days")
                lines.append(f"  Expected yield: {c.get('yield_kg_per_hectare')} kg/ha")
                lines.append(f"  MSP: Rs.{c.get('msp_rs_per_quintal')} per quintal")

        # ── RISK_ASSESSMENT raw agent keys ────────────────────────────────────────
        # Orchestrator returns raw all_data for RISK_ASSESSMENT (disease_risk + pest keys)
        if "disease_risk" in kg_data:
            dr = kg_data["disease_risk"]
            diseases = dr.get("diseases", []) if isinstance(dr, dict) else []
            total = dr.get("total_count", len(diseases)) if isinstance(dr, dict) else len(diseases)
            if diseases:
                lines.append(f"Diseases affecting this crop ({total} identified):")
                for d in diseases[:8]:
                    raw_name = d.get("name", "Unknown")
                    name_display = re.sub(r'(?:_Var)?_\d+$', '', raw_name).strip()
                    incidence = d.get("incidence") or 0
                    risk_pct = int(float(incidence) * 100) if incidence else 0
                    sev = d.get("severity_on_crop") or d.get("severity", "Unknown")
                    risk_str = f" | Incidence: {risk_pct}%" if risk_pct else ""
                    lines.append(f"  {name_display} | Type: {d.get('type', 'N/A')} | Severity: {sev}{risk_str}")

        if "pest" in kg_data:
            pt = kg_data["pest"]
            pests = pt.get("pests", []) if isinstance(pt, dict) else []
            total_p = pt.get("total_count", len(pests)) if isinstance(pt, dict) else len(pests)
            if pests:
                lines.append(f"Pests attacking this crop ({total_p} identified):")
                for p in pests[:8]:
                    raw_name = p.get("name", "Unknown")
                    name_display = re.sub(r'(?:_Var)?_\d+$', '', raw_name).strip()
                    prob = p.get("probability") or 0
                    prob_pct = int(float(prob) * 100) if prob else 0
                    ctrl = p.get("control_method", "")
                    prob_str = f" | Probability: {prob_pct}%" if prob_pct else ""
                    ctrl_str = f" | Control: {ctrl}" if ctrl else ""
                    lines.append(f"  {name_display} | Damage: {p.get('damage_type', 'N/A')}{prob_str}{ctrl_str}")

        return "\n".join(lines) if lines else "No data retrieved from Knowledge Graph"
    
    def _generate(self, prompt: str, max_tokens: int = 150) -> str:
        """
        Generate text using HuggingFace InferenceClient (chat endpoint)
        
        Args:
            prompt: Input prompt
            max_tokens: Maximum tokens to generate
        
        Returns:
            Generated text
        """
        try:
            messages = [{"role": "user", "content": prompt}]
            return self._generate_via_router(messages, max_tokens=max_tokens, temperature=0.7)
            
        except Exception as e:
            error_msg = str(e)
            
            if "loading" in error_msg.lower():
                return ""
            elif "rate limit" in error_msg.lower():
                return ""
            else:
                logger.error(f"Generation failed: {e}")
                return ""

    def _generate_via_router(self, messages: list, max_tokens: int, temperature: float) -> str:
        timeout = 30.0
        response = httpx.post(
            self.chat_api_url,
            headers={
                "Authorization": f"Bearer {self.hf_token}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": False,
            },
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json() if response.content else {}
        choices = payload.get("choices", []) if isinstance(payload, dict) else []
        if not choices:
            return ""
        message = choices[0].get("message", {}) or {}
        return str(message.get("content", "")).strip()


    def _generate_with_system(self, system_msg: str, user_msg: str, max_tokens: int = 450) -> str:
        """
        Generate text using a system message + user message.
        Uses lower temperature (0.3) for factual, data-grounded responses.
        """
        try:
            messages = [
                {"role": "system", "content": system_msg},
                {"role": "user",   "content": user_msg},
            ]
            return self._generate_via_router(messages, max_tokens=max_tokens, temperature=0.3)
        except Exception as e:
            error_msg = str(e)
            if "loading" in error_msg.lower():
                return ""
            elif "rate limit" in error_msg.lower():
                return ""
            else:
                logger.error(f"Generation failed: {e}")
                return ""


# Global instance
_qwen_service = None


def get_qwen_service(hf_token=None) -> QwenServiceAPI:
    """Get or create QwenServiceAPI singleton"""
    global _qwen_service
    if _qwen_service is None:
        _qwen_service = QwenServiceAPI(hf_token)
    return _qwen_service
