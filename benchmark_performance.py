
import time
import json
from pathlib import Path
import extract_story_features_ollama as extractor

def benchmark():
    print("Loading data...")
    films_path = Path(extractor.CONFIG["FILMS_FILE"])
    out_path = Path(extractor.CONFIG["OUTPUT_FILE"])

    films = extractor.load_json(films_path, [])
    existing = extractor.load_json(out_path, [])
    processed_ids = {f["id"] for f in existing}

    # Find first unprocessed film
    target_film = None
    for film in films:
        if film["id"] not in processed_ids:
            target_film = film
            break
    
    if not target_film:
        print("All films already processed!")
        return

    print(f"Benchmarking on film: {target_film['title']} (ID: {target_film['id']})")
    print(f"Plot length: {len(target_film['plot'])} characters")

    start_time = time.time()
    
    # Run the actual LLM call
    raw = extractor.call_ollama_with_retries(target_film['plot'], target_film['title'])
    
    if raw:
        # Also time the feature building part (usually negligible but good to include)
        _ = extractor.build_story_features(raw)
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"\nTime taken: {duration:.2f} seconds")
        print(f"Estimated time for 1000 films: {(duration * 1000) / 60:.2f} minutes")
        print(f"Estimated time for 42000 films: {(duration * 42000) / 3600:.2f} hours")
    else:
        print("Extraction failed.")

if __name__ == "__main__":
    benchmark()
