import re
from typing import List, Dict

KEYWORDS = [
    "bluetooth", "wifi", "volume", "brightness", "reboot", 
    "shutdown", "open", "close", "minimize", "system", 
    "status", "slowness", "mute", "unmute", "history", "clear",
    "remember", "project", "window", "application"
]

SPLIT_REPLACEMENTS = {
    "blue tooth": "bluetooth",
    "wi fi": "wifi",
    "wi - fi": "wifi",
    "shut down": "shutdown",
    "shut off": "shutdown",
    "wake word": "wakeword",
    "play list": "playlist"
}

def levenshtein_distance(s1: str, s2: str) -> int:
    """Calculates the minimum edit distance between s1 and s2."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

def correct_word(word: str) -> str:
    """Corrects a single word if it is within a small edit distance of an assistant keyword."""
    word_lower = word.lower()
    if word_lower in KEYWORDS:
        return word_lower
        
    best_match = None
    min_dist = float('inf')
    
    for kw in KEYWORDS:
        dist = levenshtein_distance(word_lower, kw)
        if dist < min_dist:
            min_dist = dist
            best_match = kw
            
    # Set threshold based on keyword or word length to avoid overcorrection
    if best_match:
        limit = 1 if (len(word_lower) <= 4 or len(best_match) <= 4) else 2
        if min_dist <= limit:
            # Preserve casing styles (e.g. UPPERCASE or Capitalized)
            if word.isupper():
                return best_match.upper()
            elif word[0].isupper():
                return best_match.capitalize()
            return best_match
            
    return word

def correct_query_spelling(query: str) -> str:
    """Corrects split words and typos within the user query sentence."""
    if not query:
        return query
        
    # 1. Normalize common multi-word expressions
    corrected = query
    for split_phrase, replacement in SPLIT_REPLACEMENTS.items():
        # Case insensitive regex match with word boundaries
        pattern = re.compile(r"\b" + re.escape(split_phrase) + r"\b", re.IGNORECASE)
        corrected = pattern.sub(replacement, corrected)
        
    # 2. Correct spelling of individual words while retaining spaces/punctuation
    parts = re.split(r"(\b[a-zA-Z']+\b)", corrected)
    corrected_parts = []
    for part in parts:
        if part.isalpha():
            corrected_parts.append(correct_word(part))
        else:
            corrected_parts.append(part)
            
    return "".join(corrected_parts)
