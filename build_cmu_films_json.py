import json
import ast
import re
import os

metadata_file = r"D:\space\DATA\CMU DATASET\movie.metadata.tsv"
plots_file = r"D:\space\DATA\CMU DATASET\plot_summaries.txt"
output_file = r"D:\space\films.json"


def extract_year(date_str: str):
    """Extract a 4-digit year from the CMU release_date field."""
    if not date_str or date_str == r"\N":
        return None
    m = re.search(r"\b(\d{4})\b", date_str)
    if m:
        year = int(m.group(1))
        # sanity check
        if 1880 <= year <= 2100:
            return year
    return None


def main():
    print("Starting correct processing...")
    
    # 1. Load metadata: id -> {title, year, genres}
    metadata = {}
    
    if not os.path.exists(metadata_file):
        print(f"Error: Metadata file not found at {metadata_file}")
        return

    print(f"Loading metadata from {metadata_file}...")
    with open(metadata_file, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 9:
                continue

            movie_id = parts[0]
            title = parts[2]
            release_date = parts[3]
            # Column 8 is genres (0-indexed)
            genres_raw = parts[8]

            year = extract_year(release_date)

            # Parse genres: CMU stores them as localized dicts: {"/m/id": "Genre Name"}
            genres = []
            if genres_raw and genres_raw not in (r"\N", "", None):
                try:
                    parsed = ast.literal_eval(genres_raw)
                    if isinstance(parsed, dict):
                        genres = list(parsed.values())
                    elif isinstance(parsed, list):
                        # Fallback if format differs
                        for g in parsed:
                            if isinstance(g, dict):
                                genres.append(g.get("name"))
                except Exception:
                    genres = []

            metadata[movie_id] = {
                "title": title,
                "year": year,
                "genres": genres
            }

    print(f"Loaded metadata for {len(metadata)} movies.")


    # 2. Load plot summaries and join with metadata
    print(f"Loading plots from {plots_file}...")
    films = []
    
    if os.path.exists(plots_file):
        with open(plots_file, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    parts = line.split("\t", 1)
                    if len(parts) < 2:
                        continue
                    movie_id, plot = parts
                    movie_id = movie_id.strip()
                    plot = plot.strip()

                    if movie_id in metadata:
                        entry = metadata[movie_id]
                        if plot:
                            films.append({
                                "id": movie_id,
                                "title": entry["title"],
                                "year": entry["year"],
                                "genres": entry["genres"],
                                "plot": plot
                            })
                except ValueError:
                    continue

    print(f"Combined {len(films)} films with plots.")


    # 3. Save combined dataset
    print(f"Saving to {output_file}...")
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(films, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(films)} films to {output_file}")

if __name__ == "__main__":
    main()
