import json
import time
import os
import numpy as np
from pathlib import Path
from sklearn.preprocessing import StandardScaler, MinMaxScaler

# ==========================================
# CONFIGURATION
# ==========================================
# We use a raw string (r"...") to handle Windows backslashes correctly
INPUT_FILE = r"D:\space\story_features.json"
OUTPUT_JS_FILE = "galaxy_data.js" 
POLL_INTERVAL = 2  # Seconds between checks

def process_galaxy():
    path = Path(INPUT_FILE)
    if not path.exists():
        print(f"[WAITING] File not found: {INPUT_FILE}")
        return False

    try:
        with open(path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
    except json.JSONDecodeError:
        print("[WARN] JSON incomplete (writing in progress?), skipping this cycle.")
        return False
    except Exception as e:
        print(f"[ERROR] Failed to read JSON: {e}")
        return False

    if not raw_data:
        print("[WARN] JSON file is empty.")
        return False

    count = len(raw_data)
    print(f" > Processing {count} films...", end="\r")

    # 1. Extract Vectors for Projection
    vectors = []
    valid_indices = []
    revenues = []

    for i, film in enumerate(raw_data):
        # Ensure we have the story vector
        if "story_vector" in film and len(film["story_vector"]) > 0:
            vectors.append(film["story_vector"])
            valid_indices.append(i)
            # Default to 0 if revenue missing
            revenues.append(film.get("revenue", 0))
    
    if len(vectors) < 3:
        # Create dummy 3D coords from first 3 dims if dataset is too small
        coords = np.array([[v[0]*10, v[1]*10, v[2]*10] for v in vectors])
    else:
        # 2. Standardize Data (Critical for high-dimensional distance metrics)
        scaler = StandardScaler()
        v_scaled = scaler.fit_transform(vectors)
        
        # 3. Dimensionality Reduction (SIGGRAPH QUALITY: UMAP)
        # Try to use UMAP for manifold learning (better clusters), fallback to PCA
        try:
            import umap
            # Silent mode for UMAP to avoid console spam in loop
            reducer = umap.UMAP(n_components=3, n_neighbors=15, min_dist=0.1, metric='cosine', random_state=42, verbose=False)
            coords = reducer.fit_transform(v_scaled)
        except ImportError:
            from sklearn.decomposition import PCA
            pca = PCA(n_components=3)
            coords = pca.fit_transform(v_scaled)
        
        # 4. Normalize to VR World Scale
        # Scale coordinates to fit nicely inside a -50 to +50 box
        min_max_scaler = MinMaxScaler(feature_range=(-50, 50))
        coords = min_max_scaler.fit_transform(coords)

    # 5. Calculate Size based on Revenue (Logarithmic Scale)
    # Avoid log(0) errors
    np_rev = np.array(revenues)
    np_rev = np.maximum(np_rev, 1000) # Floor at 1000 to avoid issues
    log_rev = np.log10(np_rev)
    
    # Normalize size between 0.5 (tiny) and 4.0 (huge)
    if len(log_rev) > 0 and np.max(log_rev) > np.min(log_rev):
        sizes = 0.5 + 3.5 * (log_rev - np.min(log_rev)) / (np.max(log_rev) - np.min(log_rev))
    else:
        sizes = [1.0] * len(vectors)

    # 6. Format Data for Web
    export_data = []
    
    for idx, real_idx in enumerate(valid_indices):
        film = raw_data[real_idx]
        x, y, z = coords[idx]
        size = float(sizes[idx])
        
        # Determine Dominant Genre
        genres = film.get("genre_mix", {})
        active_genres = {k: v for k, v in genres.items() if v > 0}
        primary_genre = max(active_genres, key=active_genres.get) if active_genres else "unknown"
        
        node = {
            "id": film.get("id"),
            "title": film.get("title"),
            "year": film.get("year"),
            "x": round(float(x), 2),
            "y": round(float(y), 2),
            "z": round(float(z), 2),
            "size": round(size, 2), # New Visual Metric
            "status": film.get("success_status", "Unknown"),
            "genre": primary_genre,
            # Narrative DNA
            "valence": film.get("valence_series", []),
            "tension": film.get("tension_series", []),
            "complexity": film.get("complexity", 0.5),
            "genre_mix": film.get("genre_mix", {})
        }
        export_data.append(node)

    # 7. Write as a JavaScript Module
    js_content = f"export const MOVIE_DATA = {json.dumps(export_data, indent=2)};"
    
    try:
        with open(OUTPUT_JS_FILE, "w", encoding="utf-8") as f:
            f.write(js_content)
        print(f" [UPDATED] {count} films written to {OUTPUT_JS_FILE}   ")
    except Exception as e:
        print(f"[ERROR] Writing JS file: {e}")

    return True

def main():
    print(f"--- REAL-TIME WATCHER STARTED ---")
    print(f"Target: {INPUT_FILE}")
    print(f"Output: {OUTPUT_JS_FILE}")
    print("Press Ctrl+C to stop.")
    
    last_mod_time = 0
    
    try:
        while True:
            if os.path.exists(INPUT_FILE):
                mod_time = os.path.getmtime(INPUT_FILE)
                if mod_time > last_mod_time:
                    # File has changed
                    success = process_galaxy()
                    if success:
                        last_mod_time = mod_time
            
            time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        print("\n[STOPPED] Watcher stopped.")

if __name__ == "__main__":
    main()
