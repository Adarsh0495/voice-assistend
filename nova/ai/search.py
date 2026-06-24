import httpx
import urllib.parse
import re
import html
import logging

logger = logging.getLogger("nova.ai.search")

def clean_search_query(query: str) -> str:
    """
    Cleans a conversational query to extract the core search terms for DuckDuckGo.
    Strips wake words, greetings, and common polite/filler phrases.
    """
    q = query.lower().strip()
    
    # Strip wake words
    for wake in ["hey nova", "nova", "jarvis", "friday"]:
        if q.startswith(wake):
            q = q[len(wake):].strip(" ,:!?.-")
            
    # Strip common conversational fillers and greetings at the start
    fillers_start = [
        "thank you", "thanks", "please", "could you tell me", "can you tell me", 
        "do you know", "tell me", "so", "i am going to take care", "i'm going to take care",
        "hi", "hello", "hey", "greetings"
    ]
    
    changed = True
    while changed:
        changed = False
        q = q.strip(" ,:!?.-")
        for f in fillers_start:
            if q.startswith(f):
                q = q[len(f):].strip(" ,:!?.-")
                changed = True
                break

    # Strip trailing question marks and punctuation
    q = q.strip(" ,:!?.-")
    return q

async def search_ddg(query: str) -> str:
    """
    Queries DuckDuckGo (instant answer API and HTML scrape) to get real-time search context.
    """
    query = clean_search_query(query)
    if not query.strip():
        return ""
        
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    # 1. Try DuckDuckGo Instant Answer API (Free, no key required)
    try:
        url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1"
        async with httpx.AsyncClient(headers=headers, trust_env=False) as client:
            res = await client.get(url, timeout=4.0)
            if res.status_code == 200:
                data = res.json()
                abstract = data.get("AbstractText", "")
                if abstract:
                    logger.info("DDG Instant Answer found relevant search context.")
                    return abstract
    except Exception as e:
        logger.warning(f"DDG Instant Answer API failed: {e}")

    # 2. Fall back to scraping duckduckgo HTML search results
    try:
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
        async with httpx.AsyncClient(headers=headers, trust_env=False) as client:
            res = await client.get(url, timeout=4.0)
            if res.status_code == 200:
                page_html = res.text
                # Find result snippets
                snippets = re.findall(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', page_html, re.DOTALL)
                if snippets:
                    clean_snippets = []
                    for s in snippets[:3]:  # limit to top 3 snippets
                        clean = re.sub(r'<[^>]+>', '', s)
                        clean = html.unescape(clean).strip().replace("\n", " ")
                        clean_snippets.append(clean)
                    logger.info("DDG HTML scrape found search results.")
                    return "\n".join(clean_snippets)
    except Exception as e:
        logger.warning(f"DDG HTML scrape failed: {e}")
        
    return ""


async def fetch_url_content(url: str) -> str:
    """
    Fetches the content of a URL, strips HTML structure (scripts, style, nav, headers, footers),
    and returns a clean text representation of the webpage.
    """
    if not url.strip():
        return ""

    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        async with httpx.AsyncClient(headers=headers, trust_env=False) as client:
            res = await client.get(url, timeout=8.0, follow_redirects=True)
            if res.status_code != 200:
                logger.warning(f"Failed to fetch URL {url}, status code: {res.status_code}")
                return ""
            
            html_content = res.text
            
            # Extract title
            title_match = re.search(r"<title>(.*?)</title>", html_content, re.IGNORECASE | re.DOTALL)
            title = title_match.group(1).strip() if title_match else ""
            
            # Strip scripts, styles, noscript, nav, header, footer
            html_content = re.sub(
                r"<(script|style|noscript|nav|header|footer)[^>]*>.*?</\1>", 
                "", 
                html_content, 
                flags=re.DOTALL | re.IGNORECASE
            )
            
            # Strip remaining HTML tags
            text = re.sub(r"<[^>]*>", "", html_content)
            
            # Unescape html entities
            text = html.unescape(text)
            
            # Compress whitespace
            text = re.sub(r"\s+", " ", text).strip()
            
            # Truncate to first 2500 characters
            truncated = text[:2500]
            
            result = f"Webpage Title: {title}\n" if title else ""
            result += f"Webpage Text Content:\n{truncated}"
            return result
            
    except Exception as e:
        logger.error(f"Error fetching URL content for {url}: {e}")
        return ""
