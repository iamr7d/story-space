
import json

def check_duplicates(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: File not found at {file_path}")
        return
    except json.JSONDecodeError:
        print(f"Error: Invalid JSON in {file_path}")
        return

    id_counts = {}
    title_year_counts = {}
    title_counts = {}

    duplicates_by_id = []
    duplicates_by_title_year = []
    duplicates_by_title = []

    for entry in data:
        entry_id = entry.get('id')
        title = entry.get('title')
        year = entry.get('year')
        
        # Check by ID
        if entry_id:
            if entry_id in id_counts:
                duplicates_by_id.append(entry)
                id_counts[entry_id] += 1
            else:
                id_counts[entry_id] = 1
        
        # Check by Title + Year
        if title and year:
            key = (title, year)
            if key in title_year_counts:
                duplicates_by_title_year.append(entry)
                title_year_counts[key] += 1
            else:
                title_year_counts[key] = 1

        # Check by Title only
        if title:
            if title in title_counts:
                duplicates_by_title.append(entry)
                title_counts[title] += 1
            else:
                title_counts[title] = 1

    print(f"Total entries: {len(data)}")
    
    if duplicates_by_id:
        print(f"\nFound {len(duplicates_by_id)} duplicates by ID.")
    else:
         print("\nNo duplicates found by ID.")

    if duplicates_by_title_year:
        print(f"\nFound {len(duplicates_by_title_year)} duplicates by Title + Year.")
    else:
        print("\nNo duplicates found by Title + Year.")

    if duplicates_by_title:
        print(f"\nFound {len(duplicates_by_title)} duplicates by Title (same title, potentially different year):")
        seen_titles = set()
        for entry in duplicates_by_title:
             t = entry.get('title')
             if t not in seen_titles:
                 print(f"  Title: {t}")
                 seen_titles.add(t)
    else:
        print("\nNo duplicates found by Title.")

if __name__ == "__main__":
    check_duplicates('d:/space/story_features.json')
