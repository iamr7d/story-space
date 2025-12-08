"""
Extract narrative features for films using a local Ollama model.

Pipeline:
    films.json (CMU merged)  -->  story_features.json

Features per film:
    - beats (valence, tension)
    - structure (num_main_characters, arcs, causal_density)
    - genre_mix
    - complexity, volatility
    - valence_series (length 32)
    - tension_series (length 32)
    - story_vector (fixed-length numeric vector)

This script is:
    - resume-able (skips already-processed films)
    - robust to Ollama / JSON hiccups (retries + validation)
    - easy to tweak via CONFIG section below
"""

import json
import time
import requests
from statistics import mean, variance
from pathlib import Path
from typing import Dict, Any, List, Optional
from tqdm import tqdm

# ======================
# CONFIG
# ======================

CONFIG = {
    "OLLAMA_URL": "http://localhost:11434/api/chat",
    
    # Use the model you have pulled. 'llama3.1' or 'qwen2.5:7b-instruct-q4_K_M'
    "MODEL_NAME": "qwen2.5:7b-instruct-q4_K_M", 

    "FILMS_FILE": "films.json",
    "OUTPUT_FILE": "story_features.json",

    # Process at most this many films (None = all)
    "MAX_FILMS": 500,

    # Skip plots shorter than this (likely garbage/stub data)
    "MIN_PLOT_LENGTH": 500,

    # How many times to retry per film on network / JSON errors
    "MAX_RETRIES": 3,

    # Pause (seconds) between Ollama calls (nice to your GPU/CPU)
    "CALL_DELAY": 0.5,

    # Save intermediate results every N films
    "SAVE_EVERY": 2,

    # Target length of valence/tension series
    "SERIES_LENGTH": 32,
    
    # TIMEOUT SETTINGS
    "REQUEST_TIMEOUT": 900,  # 15 Minutes (Prevents ReadTimeout errors)
    "CONTEXT_WINDOW": 4096,  # 95% of films fit here; speeds up processing
}


SYSTEM_PROMPT = """
You are an expert in film narrative analysis, story structure, and emotion modeling.

Given a film PLOT SUMMARY, your job is to extract structured narrative information and
return STRICT JSON with the following fields:

{
  "beats": [
    {
      "summary": "Short description of this major beat (1–2 sentences)",
      "valence": number between -1.0 and 1.0,   // -1 = very negative, +1 = very positive
      "tension": number between 0.0 and 1.0     // 0 = calm, 1 = maximum suspense
    },
    ...
  ],
  "structure": {
    "num_main_characters": integer between 1 and 8,
    "num_parallel_arcs": integer between 1 and 5,
    "causal_density": number between 0.0 and 1.0
  },
  "genre_mix": {
    "sci-fi": number,
    "drama": number,
    "comedy": number,
    "horror": number,
    "romance": number,
    "thriller": number,
    "animation": number,
    "documentary": number
  },
  "complexity": number between 0.0 and 1.0,
  "volatility": number between 0.0 and 1.0
}

Rules:
- Use between 8 and 15 beats.
- genre_mix values must be >= 0 and should sum APPROXIMATELY to 1.0.
- "complexity" reflects structural complexity (multiple layers, timelines, subplots).
- "volatility" reflects how much emotional / tension states fluctuate across the story.
- Return ONLY valid JSON. No explanations, no markdown, no comments.
"""


# ======================
# HELPERS
# ======================

def load_json(path: Path, default):
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                print(f"[WARN] Could not parse {path}, starting fresh.")
                return default
    return default


def save_json(path: Path, data):
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def normalize_series(values: List[float], target_len: int) -> List[float]:
    """Resample a list of numbers to a fixed length using simple linear interpolation."""
    if not values:
        return [0.0] * target_len

    values = [float(v) for v in values]

    if len(values) == target_len:
        return values

    if len(values) == 1:
        return [values[0]] * target_len

    out = []
    n = len(values)
    for i in range(target_len):
        pos = i * (n - 1) / (target_len - 1)
        j = int(pos)
        frac = pos - j
        if j >= n - 1:
            out.append(values[-1])
        else:
            v = values[j] * (1 - frac) + values[j + 1] * frac
            out.append(v)
    return out


def normalize_genre_mix(genre_mix: Dict[str, Any]) -> Dict[str, float]:
    """Ensure genre_mix has all expected keys and roughly sums to 1."""
    keys = ["sci-fi", "drama", "comedy", "horror", "romance",
            "thriller", "animation", "documentary"]
    # Fill missing keys with 0
    clean = {k: float(genre_mix.get(k, 0.0) or 0.0) for k in keys}

    total = sum(clean.values())
    if total <= 0:
        # fallback: give equal weight or all zeros
        return clean

    # Normalize to sum ≈ 1
    for k in keys:
        clean[k] = clean[k] / total
    return clean


def validate_structure(struct: Dict[str, Any]) -> Dict[str, Any]:
    """Clamp structure fields into valid ranges."""
    n_chars = int(struct.get("num_main_characters", 1) or 1)
    n_arcs = int(struct.get("num_parallel_arcs", 1) or 1)
    density = float(struct.get("causal_density", 0.5) or 0.5)

    n_chars = max(1, min(8, n_chars))
    n_arcs = max(1, min(5, n_arcs))
    density = max(0.0, min(1.0, density))

    return {
        "num_main_characters": n_chars,
        "num_parallel_arcs": n_arcs,
        "causal_density": density,
    }


def safe_variance(values: List[float]) -> float:
    if len(values) <= 1:
        return 0.0
    try:
        return float(variance(values))
    except Exception:
        return 0.0


def call_ollama_once(plot_text: str) -> Dict[str, Any]:
    """Single call to Ollama, no retries."""
    
    # Safety: Truncate massively long plots to avoid OOM or context crash
    safe_plot = plot_text[:25000] 

    payload = {
        "model": CONFIG["MODEL_NAME"],
        "stream": False,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Film plot:\n\n{safe_plot}\n\nReturn JSON now."}
        ],
        "options": {
            "temperature": 0.2,
            "num_ctx": CONFIG["CONTEXT_WINDOW"] 
        }
    }

    try:
        # TIMEOUT FIX IS HERE
        resp = requests.post(
            CONFIG["OLLAMA_URL"], 
            json=payload, 
            timeout=CONFIG["REQUEST_TIMEOUT"]
        )
        resp.raise_for_status()
        content = resp.json()["message"]["content"].strip()
    except requests.exceptions.RequestException as e:
        raise ValueError(f"Ollama request failed: {e}")

    # Try direct JSON parse; if that fails, try to strip wrapping text.
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1:
            snippet = content[start:end + 1]
            data = json.loads(snippet)
        else:
            raise ValueError("Model did not return valid JSON:\n" + content)

    return data


def call_ollama_with_retries(plot_text: str, title: str) -> Optional[Dict[str, Any]]:
    """Call Ollama with retries and basic backoff."""
    for attempt in range(1, CONFIG["MAX_RETRIES"] + 1):
        try:
            return call_ollama_once(plot_text)
        except Exception as e:
            tqdm.write(f"[WARN] Error on '{title}' (try {attempt}): {e}")
            if attempt == CONFIG["MAX_RETRIES"]:
                tqdm.write(f"[ERROR] Giving up on '{title}'.")
                return None
            time.sleep(2.0 * attempt)
    return None


def build_story_features(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Convert raw LLM output into final features (series + numeric vector)."""
    beats = raw.get("beats", [])
    if not beats:
        raise ValueError("No beats found in LLM output.")

    struct = validate_structure(raw.get("structure", {}))
    genre_mix = normalize_genre_mix(raw.get("genre_mix", {}))
    complexity = float(raw.get("complexity", 0.5) or 0.5)
    volatility = float(raw.get("volatility", 0.5) or 0.5)

    complexity = max(0.0, min(1.0, complexity))
    volatility = max(0.0, min(1.0, volatility))

    valences = []
    tensions = []
    for b in beats:
        valences.append(float(b.get("valence", 0.0) or 0.0))
        tensions.append(float(b.get("tension", 0.5) or 0.5))

    val_series = normalize_series(valences, CONFIG["SERIES_LENGTH"])
    ten_series = normalize_series(tensions, CONFIG["SERIES_LENGTH"])

    avg_val = mean(val_series)
    var_val = safe_variance(val_series)
    avg_ten = mean(ten_series)
    var_ten = safe_variance(ten_series)
    max_ten = max(ten_series)

    val_slope = val_series[-1] - val_series[0]

    num_turns = 0
    for i in range(1, len(val_series) - 1):
        prev = val_series[i - 1]
        curr = val_series[i]
        nxt = val_series[i + 1]
        if (curr - prev) * (nxt - curr) < 0:
            num_turns += 1

    num_spikes = sum(1 for t in ten_series if t > 0.8)

    gv = genre_mix 

    story_vector = [
        float(struct["causal_density"]),                 # 0
        struct["num_parallel_arcs"] / 5.0,               # 1
        struct["num_main_characters"] / 8.0,             # 2
        complexity,                                      # 3
        volatility,                                      # 4
        avg_val,                                         # 5
        var_val,                                         # 6
        val_slope,                                       # 7
        avg_ten,                                         # 8
        var_ten,                                         # 9
        max_ten,                                         # 10
        num_turns / 10.0,                                # 11
        num_spikes / 10.0,                               # 12
        gv["sci-fi"],                                    # 13
        gv["drama"],                                     # 14
        gv["comedy"],                                    # 15
        gv["horror"],                                    # 16
        gv["romance"],                                   # 17
        gv["thriller"],                                  # 18
        gv["animation"],                                 # 19
        gv["documentary"],                               # 20
    ]

    return {
        "complexity": complexity,
        "volatility": volatility,
        "length": len(beats),
        "valence_series": val_series,
        "tension_series": ten_series,
        "story_vector": story_vector,
        "genre_mix": genre_mix,
        "structure": struct,
    }


# ======================
# MAIN
# ======================

def main():
    films_path = Path(CONFIG["FILMS_FILE"])
    out_path = Path(CONFIG["OUTPUT_FILE"])

    films = load_json(films_path, [])
    if not films:
        print(f"[ERROR] No films found in {films_path}")
        return

    if CONFIG["MAX_FILMS"] is not None:
        films = films[:CONFIG["MAX_FILMS"]]

    existing = load_json(out_path, [])
    processed_ids = {f["id"] for f in existing}
    results = existing 

    print(f"Loaded {len(films)} films from {films_path}")
    print(f"Found {len(processed_ids)} already processed entries (resume mode).")

    to_process = [f for f in films if f["id"] not in processed_ids]
    total = len(to_process)

    print(f"Will process {total} new films.")

    count_since_save = 0

    try:
        pbar = tqdm(to_process, desc="Extracting features")
        for film in pbar:
            title = film["title"]
            pbar.set_description(f"Active: {title[:25]:<25}")
            
            plot = film["plot"]

            if len(plot) < CONFIG.get("MIN_PLOT_LENGTH", 0):
                # Optionally log: tqdm.write(f"Skipping '{title}' - plot too short ({len(plot)} chars)")
                continue

            raw = call_ollama_with_retries(plot, title)
            if raw is None:
                continue

            try:
                features = build_story_features(raw)
            except Exception as e:
                tqdm.write(f"  [ERROR] Failed features for '{title}': {e}")
                continue

            results.append({
                "id": film["id"],
                "title": title,
                "year": film.get("year"),
                "genres": film.get("genres", []),
                "genre_mix": features["genre_mix"],
                "complexity": features["complexity"],
                "volatility": features["volatility"],
                "length": features["length"],
                "valence_series": features["valence_series"],
                "tension_series": features["tension_series"],
                "story_vector": features["story_vector"],
                "structure": features["structure"],
            })

            processed_ids.add(film["id"])
            count_since_save += 1

            if count_since_save >= CONFIG["SAVE_EVERY"]:
                save_json(out_path, results)
                count_since_save = 0

            time.sleep(CONFIG["CALL_DELAY"])

    except KeyboardInterrupt:
        print("\n[WARN] Interrupted by user. Saving progress...")
    
    print("\n[INFO] Final save.")
    save_json(out_path, results)
    print(f"[DONE] Total films in {CONFIG['OUTPUT_FILE']}: {len(results)}")


if __name__ == "__main__":
    main()