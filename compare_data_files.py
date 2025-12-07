
import json
import os
import re
import sys
import math

def load_js_data(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        match = re.search(r'=\s*(\[.*\])', content, re.DOTALL)
        if match:
            json_str = match.group(1)
            return json.loads(json_str)
        else:
            return json.loads(content)
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return None

def are_floats_equal(a, b, failed_msg=None):
    if a == b: return True
    if a is None or b is None: return False
    try:
        # Allow small floating point difference
        if abs(float(a) - float(b)) < 1e-9:
            return True
    except:
        pass
    if failed_msg:
        print(f"{failed_msg}: {a} != {b}")
    return False

def compare_lists(l1, l2, name):
    if not l1 and not l2: return True
    if not l1 or not l2: 
        # print(f"  Mismatch in {name}: One list is empty/None")
        return False
    if len(l1) != len(l2):
        # print(f"  Mismatch in {name}: Lengths differ ({len(l1)} vs {len(l2)})")
        return False
    for i, (v1, v2) in enumerate(zip(l1, l2)):
        if not are_floats_equal(v1, v2):
             # print(f"  Mismatch in {name} at index {i}: {v1} vs {v2}")
             return False
    return True

def compare_dicts(d1, d2, name):
    if d1 == d2: return True
    k1 = set(d1.keys())
    k2 = set(d2.keys())
    if k1 != k2:
        return False
    for k in k1:
        if not are_floats_equal(d1[k], d2[k]):
            return False
    return True

def check_field_consistency(story_data, galaxy_data):
    print("\n--- Checking Field Values (Story vs Galaxy) ---")
    
    # Map by ID
    story_map = {str(item['id']): item for item in story_data if 'id' in item}
    galaxy_map = {str(item['id']): item for item in galaxy_data if 'id' in item}

    shared_ids = set(story_map.keys()).intersection(galaxy_map.keys())
    print(f"Checking {len(shared_ids)} shared items for detailed consistency...")

    mismatches = {
        'year': [],
        'complexity': [],
        'genre_mix': [],
        'valence': [], # story: valence_series, galaxy: valence
        'tension': []  # story: tension_series, galaxy: tension
    }

    for eid in shared_ids:
        s = story_map[eid]
        g = galaxy_map[eid]

        # Year
        if str(s.get('year')) != str(g.get('year')):
            mismatches['year'].append(eid)
        
        # Complexity
        if not are_floats_equal(s.get('complexity'), g.get('complexity')):
             mismatches['complexity'].append(eid)

        # Genre Mix
        if not compare_dicts(s.get('genre_mix', {}), g.get('genre_mix', {}), "genre_mix"):
            mismatches['genre_mix'].append(eid)
        
        # Valence
        if not compare_lists(s.get('valence_series'), g.get('valence'), "valence"):
             mismatches['valence'].append(eid)

        # Tension
        if not compare_lists(s.get('tension_series'), g.get('tension'), "tension"):
             mismatches['tension'].append(eid)

    # Report
    total_checks = len(shared_ids)
    all_clean = True
    for field, bad_ids in mismatches.items():
        if bad_ids:
            all_clean = False
            print(f"Field '{field}': {len(bad_ids)} mismatches.")
            print(f"  Sample IDs: {bad_ids[:5]}")
        else:
            print(f"Field '{field}': OK")
    
    if all_clean:
         print(f"\nSUCCESS: All {total_checks} items match perfectly on tested fields.")

def main():
    root = 'd:/space'
    story_path = os.path.join(root, 'story_features.json')
    galaxy_path = os.path.join(root, 'galaxy_data.js')

    print(f"Loading {story_path}...")
    try:
        with open(story_path, 'r', encoding='utf-8') as f:
            story_data = json.load(f)
    except Exception as e:
        print(f"Failed to load story_features.json: {e}")
        return

    print(f"Loading {galaxy_path}...")
    galaxy_data = load_js_data(galaxy_path)

    if story_data and galaxy_data:
        check_field_consistency(story_data, galaxy_data)

if __name__ == "__main__":
    main()
