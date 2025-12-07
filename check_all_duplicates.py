
import json
import os
import re

def load_js_data(file_path):
    """Loads data from a JS file that exports a JSON-like object."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Strip the variable declaration
        # Looking for 'export const MOVIE_DATA = [' ...
        match = re.search(r'=\s*(\[.*\])', content, re.DOTALL)
        if match:
            json_str = match.group(1)
            # Try to handle trailing commas if any (simple regex approach, might not be perfect for all cases but usually enough for generated files)
            # json_str = re.sub(r',\s*\]', ']', json_str) 
            # The files seem well-formed JSON inside the JS assignment based on previous view_file
            return json.loads(json_str)
        else:
             # Fallback: maybe it's just the array?
            try:
                return json.loads(content)
            except:
                print(f"Could not extract JSON from {file_path}")
                return None
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return None

def check_duplicates_in_data(data, source_name):
    print(f"\n--- Checking {source_name} ---")
    if not data:
        print("No data found.")
        return

    id_map = {}
    title_year_map = {}
    
    duplicates_by_id = {}
    duplicates_by_title_year = {}

    for i, entry in enumerate(data):
        # ID Check
        entry_id = str(entry.get('id', ''))
        if entry_id:
            if entry_id in id_map:
                if entry_id not in duplicates_by_id:
                    duplicates_by_id[entry_id] = [id_map[entry_id]]
                duplicates_by_id[entry_id].append(i)
            else:
                id_map[entry_id] = i
        
        # Title + Year Check
        title = entry.get('title', '').strip()
        year = entry.get('year')
        if title and year:
            key = (title, year)
            if key in title_year_map:
                if key not in duplicates_by_title_year:
                    duplicates_by_title_year[key] = [title_year_map[key]]
                duplicates_by_title_year[key].append(i)
            else:
                title_year_map[key] = i

    print(f"Total entries: {len(data)}")
    
    if duplicates_by_id:
        print(f"Found {len(duplicates_by_id)} ID duplicates:")
        for eid, indices in list(duplicates_by_id.items())[:10]: # Show first 10
            print(f"  ID {eid}: appeared at indices {indices}")
        if len(duplicates_by_id) > 10:
            print(f"  ... and {len(duplicates_by_id) - 10} more.")
    else:
        print("No ID duplicates found.")

    if duplicates_by_title_year:
        print(f"Found {len(duplicates_by_title_year)} Title+Year duplicates:")
        for key, indices in list(duplicates_by_title_year.items())[:10]:
            print(f"  '{key[0]}' ({key[1]}): appeared at indices {indices}")
        if len(duplicates_by_title_year) > 10:
             print(f"  ... and {len(duplicates_by_title_year) - 10} more.")
    else:
        print("No Title+Year duplicates found.")

def main():
    # 1. Check story_features.json
    json_path = 'd:/space/story_features.json'
    print(f"Loading {json_path}...")
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            story_data = json.load(f)
        check_duplicates_in_data(story_data, "story_features.json")
    except Exception as e:
        print(f"Failed to load {json_path}: {e}")

    # 2. Check galaxy_data.js
    js_path = 'd:/space/galaxy_data.js'
    print(f"\nLoading {js_path}...")
    galaxy_data = load_js_data(js_path)
    if galaxy_data:
        check_duplicates_in_data(galaxy_data, "galaxy_data.js")

if __name__ == "__main__":
    main()
