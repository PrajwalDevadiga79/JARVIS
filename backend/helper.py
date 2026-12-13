import re


def extract_search_term(command):
    cleaned = re.sub(r"\bjarvis\b", "", command, flags=re.IGNORECASE).strip()
    pattern = r"^(?:(?:play|search|watch|open|find)\s+)?(.+?)\s+on\s+youtube\b"
    match = re.search(pattern, cleaned, re.IGNORECASE)
    if match:
        term = match.group(1).strip()
        return term if term else None
    return None


def remove_words(input_string, words_to_remove):
    words_set = {w.lower() for w in words_to_remove}
    words = input_string.split()
    filtered_words = [word for word in words if word.lower() not in words_set]
    return " ".join(filtered_words)
