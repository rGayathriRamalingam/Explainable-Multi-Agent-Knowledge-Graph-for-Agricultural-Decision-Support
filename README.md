

IT3811 · Final Year Project · April 2026**

---

# What We Built and Why

We're Bhavin, Rithika, and Zainab — three IT students from MSEC, Kodambakkam. This is our final year project, and honestly it's the thing we're most proud of from four years of engineering.

The idea came from a simple observation: farmers in Tamil Nadu have to juggle so much information — which crop suits which soil, what pests are active this season, which diseases to watch out for, whether there's a government scheme they qualify for. And all of that information exists somewhere, but it's scattered, hard to find, and even harder to trust.

We wanted to build something that could actually reason across all of that at once, give a proper answer, and — most importantly — explain *why* it's saying what it's saying. Not just a black box that spits out a recommendation.

So we built one.



 What the System Actually Does

You type a question — in English or Tamil, by text or voice. Something like:

*"My paddy field has clay soil in Thanjavur. What pests should I worry about this Kharif season and what treatment is available?"*

The system figures out what you're asking (intent classification), pulls out the important words like "paddy", "clay soil", "Thanjavur", "Kharif" (named entity recognition), links those to nodes in our knowledge graph (entity linking via FAISS), and then fires off seven specialized agents in parallel — one each for crops, pests, diseases, soil, weather, treatment, and yield.

Each agent runs its own graph queries. The results come back, get merged, and then a language model (Qwen2.5, 7 billion parameters) writes a proper answer in natural language.

And then — the part we're most proud of — the explainability module shows you every step: which agents ran, what graph paths they followed, what entities connected to what. You can see exactly why the system said what it said.

It supports English and Tamil. It covers over 186,000 nodes and roughly 400,000 relationships across crops, pests, diseases, soil types, seasons, treatments, and government schemes.

---

## The Numbers

- 186,045 nodes in the knowledge graph
- ~400,000 relationships
- 87% query accuracy
- 0.89 F1 score
- 7 active agents
- 11 entity types, 10 relationship types
- 2 languages

Response time is about 22 seconds, which is slower than the 8-second conventional systems. That's the cost of doing multi-agent reasoning with a full explainability trace. We think it's worth it.

---

## What We Used

Neo4j for the graph database. FastAPI for the backend. React and TypeScript for the frontend. PyTorch, HuggingFace Transformers, BERT-base-multilingual-cased for intent classification. XLM-RoBERTa-base for NER. Sentence-Transformers and FAISS for entity linking. Qwen2.5-7B-Instruct for response generation. Cypher for graph queries. ThreadPoolExecutor for running agents in parallel.

Python on the backend. JavaScript on the front. Neo4j underneath everything.

---

## Running It

You'll need at least an i5, 16 GB RAM, 50 GB of storage, and a stable internet connection to download the models.

1. `pip install -r requirements.txt`
2. Set up Neo4j and fill in your `.env` file with the URI, username, and password
3. `python scripts/build_kg.py` to load the knowledge graph
4. `uvicorn main:app --reload --port 8000` for the backend
5. `cd frontend && npm install && npm start` for the frontend
6. Open `http://localhost:3000`, register, and start asking questions

---

## On Originality

The Copyleaks scan run on 30 March 2026 came back 0% plagiarism, 100% human text across 41 pages and 10,119 words. We cite 20 papers in the literature survey — all from 2025–2026 research — and every one of them is properly attributed.

Everything else is ours.

---

*We're three students who care about the farmers of Tamil Nadu. We hope this actually helps someone someday.*

— Bhavin, Rithika & Zainab
MSEC, Chennai · April 2026
