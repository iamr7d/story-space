
import json
import statistics

def check_plot_lengths(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return

    lengths = [len(f.get('plot', '')) for f in data]
    
    print(f"Total films: {len(lengths)}")
    print(f"Min length: {min(lengths)}")
    print(f"Max length: {max(lengths)}")
    print(f"Average length: {statistics.mean(lengths):.2f}")
    print(f"Median length: {statistics.median(lengths):.2f}")
    
    # Percentiles
    for p in [90, 95, 99]:
         # sort and pick
         sorted_len = sorted(lengths)
         idx = int(len(lengths) * (p/100))
         print(f"{p}th percentile: {sorted_len[idx]}")

if __name__ == "__main__":
    check_plot_lengths('d:/space/films.json')
