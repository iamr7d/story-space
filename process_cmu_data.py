import json
import os
import ast

# Paths
metadata_file = r"D:\space\DATA\CMU DATASET\movie.metadata.tsv"
plots_file = r"D:\space\DATA\CMU DATASET\plot_summaries.txt"
output_file = r"D:\space\films.json"

def main():
    print("Starting processing...")
    
    # 1. Load metadata
    print(f"Loading metadata from {metadata_file}...")
    metadata = {}
    
    if not os.path.exists(metadata_file):
        print(f"Error: File not found: {metadata_file}")
        return

    count = 0
    with open(metadata_file, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 8:
                continue

            movie_id = parts[0]
            title = parts[2]
            year = parts[3]
            genres_raw = parts[7]  # genre JSON from CMU dataset

            genres = []
            if genres_raw and genres_raw != "\\N":
                try:
                    # Using ast.literal_eval for safety
                    # The dataset has genres in format {"/m/id": "Genre Name"}
                    # We extract the values (Genre Names) for a more useful list
                    genre_dict = ast.literal_eval(genres_raw)
                    if isinstance(genre_dict, dict):
                        genres = list(genre_dict.values())
                    else:
                        genres = []
                except Exception as e:
                    # Fallback or ignore malformed genres
                    genres = []

            metadata[movie_id] = {
                "title": title,
                "year": int(year) if year.isdigit() else None,
                "genres": genres
            }
            count += 1
    
    print(f"Loaded metadata for {len(metadata)} movies.")

    # 2. Load plot summaries
    print(f"Loading plot summaries from {plots_file}...")
    films = []
    if not os.path.exists(plots_file):
        print(f"Error: File not found: {plots_file}")
        return

    plot_count = 0
    with open(plots_file, "r", encoding="utf-8") as f:
        for line in f:
            try:
                # CMU plot summaries are movie_id \t plot
                parts = line.split("\t", 1)
                if len(parts) < 2:
                    continue
                movie_id, plot = parts
                
                if movie_id in metadata:
                    entry = metadata[movie_id]
                    films.append({
                        "id": movie_id,
                        "title": entry["title"],
                        "year": entry["year"],
                        "genres": entry["genres"],
                        "plot": plot.strip()
                    })
                    plot_count += 1
            except ValueError:
                continue

    print(f"Matched {len(films)} plots to metadata.")

    # 3. Save combined dataset
    print(f"Saving to {output_file}...")
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(films, f, indent=2)

    print(f"Successfully saved {len(films)} films to {output_file}")

if __name__ == "__main__":
    main()
