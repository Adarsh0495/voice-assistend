import webbrowser
import urllib.parse
import urllib.request
import httpx
import re
import html as html_lib
from typing import Dict, Any
from nova.plugins.base import BasePlugin

class BrowserPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "browser"

    @property
    def description(self) -> str:
        return "Web browsing automation, local searches, and background web scraping queries"

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "search_web": {
                "description": "Searches the web in the background to fetch matching snippets and text results for information retrieval",
                "security_level": 1,
                "parameters": {
                    "query": {"type": "str", "required": True, "description": "The search query to scrape"}
                }
            },
            "search_web_in_browser": {
                "description": "Opens a search engine query directly in a default web browser window tab",
                "security_level": 1,
                "parameters": {
                    "query": {"type": "str", "required": True, "description": "The search term to view in Chrome/Firefox"}
                }
            },
            "open_link": {
                "description": "Opens a specific URL in the default web browser",
                "security_level": 1,
                "parameters": {
                    "url": {"type": "str", "required": True, "description": "The absolute URL to open"}
                }
            },
            "play_youtube": {
                "description": "Opens YouTube in the default browser and plays a specific song, video, or playlist",
                "security_level": 1,
                "parameters": {
                    "search_query": {"type": "str", "required": True, "description": "The song name, artist, or video title to play on YouTube"}
                }
            }
        }

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action_name == "search_web":
            query = parameters.get("query")
            if not query:
                return {"success": False, "output": "", "error": "Query parameter is required"}
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.get(url, headers=headers, timeout=10.0)
                    if response.status_code != 200:
                        return {"success": False, "output": "", "error": f"Search request failed with status {response.status_code}"}
                    
                    html = response.text
                    
                    snippets = re.findall(r'<a class="result__snippet"[^>]*>(.*?)</a>', html, re.DOTALL)
                    if not snippets:
                        snippets = re.findall(r'<span class="result__snippet"[^>]*>(.*?)</span>', html, re.DOTALL)
                    if not snippets:
                        snippets = re.findall(r'<div class="result__snippet"[^>]*>(.*?)</div>', html, re.DOTALL)
                    if not snippets:
                        snippets = re.findall(r'<td class="result-snippet"[^>]*>(.*?)</td>', html, re.DOTALL)
                        
                    if not snippets:
                        return {"success": True, "output": "No textual search result snippets found on the page.", "error": ""}
                        
                    clean_results = []
                    for i, snip in enumerate(snippets[:4], 1):
                        clean_snip = re.sub(r'<[^>]+>', '', snip).strip()
                        clean_snip = html_lib.unescape(clean_snip)
                        clean_results.append(f"Source {i}: {clean_snip}")
                        
                    combined = "\n\n".join(clean_results)
                    return {"success": True, "output": combined, "error": ""}
            except Exception as e:
                return {"success": False, "output": "", "error": f"Error performing background search: {str(e)}"}

        elif action_name == "search_web_in_browser":
            query = parameters.get("query")
            if not query:
                return {"success": False, "output": "", "error": "Query parameter is required"}
            encoded_query = urllib.parse.quote(query)
            url = f"https://www.google.com/search?q={encoded_query}"
            webbrowser.open(url)
            return {"success": True, "output": f"Opened browser search for: '{query}'", "error": ""}

        elif action_name == "open_link":
            url = parameters.get("url")
            if not url:
                return {"success": False, "output": "", "error": "URL parameter is required"}
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            webbrowser.open(url)
            return {"success": True, "output": f"Opened link: {url}", "error": ""}

        elif action_name == "play_youtube":
            search_query = parameters.get("search_query")
            if not search_query:
                return {"success": False, "output": "", "error": "search_query parameter is required"}
            
            try:
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
                url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(search_query)}"
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=5.0) as response:
                    html_content = response.read().decode('utf-8')
                video_ids = re.findall(r'/watch\?v=[a-zA-Z0-9_-]{11}', html_content)
                if video_ids:
                    video_url = f"https://www.youtube.com{video_ids[0]}"
                    webbrowser.open(video_url)
                    return {"success": True, "output": f"Playing '{search_query}' on YouTube: {video_url}", "error": ""}
            except Exception as e:
                # Fallback to search results page
                pass
            
            url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(search_query)}"
            webbrowser.open(url)
            return {"success": True, "output": f"Opened YouTube search results for: '{search_query}'", "error": ""}

        return {"success": False, "output": "", "error": f"Action '{action_name}' not supported by BrowserPlugin."}

