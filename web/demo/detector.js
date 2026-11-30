// Gözcü browser detector: the first stage of the cascade (TF-IDF features + linear SVM,
// Platt calibrated), re-implemented in plain JavaScript so it runs without a server.
// Feature extraction mirrors scikit-learn's TfidfVectorizer exactly:
//   word  analyzer: lowercase, tokens = runs of letters/digits/underscore of length >= 2, 1-2 grams
//   char  analyzer: "char_wb", 2-5 grams inside word boundaries padded with one space
//   both: sublinear tf (1 + ln tf), idf weighting, L2 normalisation per block.

const WORD_RE = /[\p{L}\p{N}_]+/gu;

function wordFeatures(text) {
  const tokens = [];
  for (const m of text.toLowerCase().matchAll(WORD_RE)) {
    if (Array.from(m[0]).length >= 2) tokens.push(m[0]);
  }
  const out = tokens.slice();
  for (let i = 0; i + 1 < tokens.length; i++) out.push(tokens[i] + " " + tokens[i + 1]);
  return out;
}

function charWbFeatures(text) {
  const doc = text.toLowerCase().replace(/\s\s+/gu, " ");
  const out = [];
  for (const word of doc.split(/\s+/u)) {
    if (!word) continue;
    const w = Array.from(" " + word + " ");
    for (let n = 2; n <= 5; n++) {
      let offset = 0;
      out.push(w.slice(offset, offset + n).join(""));
      while (offset + n < w.length) {
        offset += 1;
        out.push(w.slice(offset, offset + n).join(""));
      }
      if (offset === 0) break; // short word counted once, as scikit-learn does
    }
  }
  return out;
}

class Block {
  constructor(spec) {
    this.index = new Map(spec.terms.map((t, i) => [t, i]));
    this.idf = spec.idf;
    this.w = spec.w;
  }
  // returns { dot: w·x, hits: [{term, weight, contribution}] } for an L2-normalised tf-idf vector
  score(features) {
    const counts = new Map();
    for (const f of features) {
      const i = this.index.get(f);
      if (i !== undefined) counts.set(i, (counts.get(i) || 0) + 1);
    }
    let norm = 0;
    const vals = [];
    for (const [i, tf] of counts) {
      const v = (1 + Math.log(tf)) * this.idf[i];
      vals.push([i, v]);
      norm += v * v;
    }
    norm = Math.sqrt(norm) || 1;
    let dot = 0;
    const hits = [];
    for (const [i, v] of vals) {
      const c = (v / norm) * this.w[i];
      dot += c;
      hits.push([i, c]);
    }
    return { dot, hits };
  }
}

export class Detector {
  constructor(model) {
    this.model = model;
    this.word = new Block(model.word);
    this.char = new Block(model.char);
    this.wordTerms = model.word.terms;
    this.charTerms = model.char.terms;
  }

  static async load(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`model ${res.status}`);
    return new Detector(await res.json());
  }

  detect(text) {
    const t0 = (globalThis.performance || Date).now();
    const ws = this.word.score(wordFeatures(text));
    const cs = this.char.score(charWbFeatures(text));
    const margin = ws.dot + cs.dot + this.model.intercept;
    const [a, b] = this.model.platt;
    const score = 1 / (1 + Math.exp(-(a * margin + b)));
    const threshold = this.model.threshold;
    // strongest word-level evidence, for the explanation panel
    const words = ws.hits
      .map(([i, c]) => ({ term: this.wordTerms[i], c }))
      .sort((x, y) => Math.abs(y.c) - Math.abs(x.c))
      .slice(0, 8);
    return {
      label: score >= threshold ? "attack" : "benign",
      score,
      threshold,
      margin,
      evidence: words,
      latency_ms: (globalThis.performance || Date).now() - t0,
      model_version: this.model.version,
    };
  }
}

export const _internals = { wordFeatures, charWbFeatures };
