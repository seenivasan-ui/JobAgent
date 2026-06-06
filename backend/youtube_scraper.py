"""
╔══════════════════════════════════════════════════════════════════════╗
║         YOUTUBE JOB SCRAPER — ApplyNow v2.0                        ║
║                                                                      ║
║  YouTube videos → description → job links extract →                 ║
║  alive check → ATS score → resume generate → auto apply             ║
╚══════════════════════════════════════════════════════════════════════╝
"""

import os, re, json, asyncio, time
import requests
from datetime import datetime, timedelta
from urllib.parse import urlparse

# ════════════════════════════════════════════════════════════════════
#  CHANNEL CONFIG — Dashboard-ல add/remove பண்ணலாம்
#  MongoDB-ல store ஆகும், UI-ல edit option இருக்கும்
# ════════════════════════════════════════════════════════════════════

DEFAULT_CHANNELS = [
    {
        "name": "HireMePlz",
        "channel_id": "UCnKJeK_r90jn7XnqL9JRfow",    # YouTube channel ID
        "channel_url": "https://www.youtube.com/@HireMePlz",
        "enabled": True,
        "keywords": ["jobs", "hiring", "apply", "opening", "vacancy"],
    },
    {
        "name": "CareerGrowth360",
        "channel_id": "UCxxxxxx_replace_with_real_id",  # Replace with real ID
        "channel_url": "https://www.youtube.com/@CareerGrowth360",
        "enabled": True,
        "keywords": ["jobs", "freshers", "hiring", "apply now", "openings"],
    },
    # ── Add more channels here ──────────────────────────────────────
    # {
    #     "name": "TechJobsIndia",
    #     "channel_id": "UC...",
    #     "channel_url": "https://www.youtube.com/@TechJobsIndia",
    #     "enabled": True,
    #     "keywords": ["jobs", "hiring"],
    # },
]

# Job platform URL patterns — இந்த patterns match ஆனா link valid job link
JOB_URL_PATTERNS = [
    r'https?://(?:www\.)?naukri\.com/job-listings[^\s\)\"\']+',
    r'https?://(?:www\.)?naukri\.com/[^\s\)\"\']*jobs[^\s\)\"\']+',
    r'https?://(?:www\.)?linkedin\.com/jobs/view/[^\s\)\"\']+',
    r'https?://(?:www\.)?linkedin\.com/jobs/collections/[^\s\)\"\']+',
    r'https?://(?:www\.)?indeed\.(?:co\.in|com)/viewjob[^\s\)\"\']+',
    r'https?://(?:www\.)?indeed\.(?:co\.in|com)/rc/clk[^\s\)\"\']+',
    r'https?://(?:www\.)?shine\.com/job-search/[^\s\)\"\']+',
    r'https?://(?:www\.)?instahyre\.com/job/[^\s\)\"\']+',
    r'https?://(?:www\.)?internshala\.com/jobs/detail/[^\s\)\"\']+',
    r'https?://(?:www\.)?wellfound\.com/jobs/[^\s\)\"\']+',
    r'https?://(?:www\.)?unstop\.com/jobs/[^\s\)\"\']+',
    r'https?://(?:www\.)?freshersworld\.com/jobs/[^\s\)\"\']+',
    r'https?://(?:www\.)?hirist\.tech/j/[^\s\)\"\']+',
    r'https?://[a-zA-Z0-9\-]+\.(?:com|in|io|co)/(?:jobs|careers|apply)/[^\s\)\"\']+',
    r'https?://forms\.gle/[^\s\)\"\']+',           # Google Form apply
    r'https?://docs\.google\.com/forms/[^\s\)\"\']+',
]

# ════════════════════════════════════════════════════════════════════
#  STEP 1: YouTube API → Fetch latest videos
# ════════════════════════════════════════════════════════════════════

def fetch_youtube_videos(channel_id: str, channel_name: str, max_results: int = 10) -> list:
    """
    YouTube Data API v3 use பண்ணி latest videos fetch பண்றோம்
    
    API Key எப்படி get பண்றது:
    1. console.cloud.google.com போங்க
    2. APIs & Services → Enable APIs → YouTube Data API v3
    3. Credentials → Create API Key
    4. .env-ல YOUTUBE_API_KEY=AIza... add பண்ணுங்க
    """
    api_key = os.getenv("YOUTUBE_API_KEY")
    videos = []
    
    if not api_key:
        print(f"⚠️ YOUTUBE_API_KEY missing — using RSS fallback for {channel_name}")
        return fetch_youtube_via_rss(channel_id, channel_name, max_results)
    
    try:
        # Step 1: Get uploads playlist ID
        url = "https://www.googleapis.com/youtube/v3/channels"
        params = {
            "part": "contentDetails,snippet",
            "id": channel_id,
            "key": api_key,
        }
        r = requests.get(url, params=params, timeout=15)
        data = r.json()
        
        if not data.get("items"):
            print(f"Channel {channel_name} not found, trying RSS...")
            return fetch_youtube_via_rss(channel_id, channel_name, max_results)
        
        uploads_playlist = data["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        
        # Step 2: Get recent videos from uploads playlist
        url2 = "https://www.googleapis.com/youtube/v3/playlistItems"
        params2 = {
            "part": "snippet",
            "playlistId": uploads_playlist,
            "maxResults": max_results,
            "key": api_key,
        }
        r2 = requests.get(url2, params=params2, timeout=15)
        data2 = r2.json()
        
        for item in data2.get("items", []):
            snippet = item["snippet"]
            video_id = snippet["resourceId"]["videoId"]
            published = snippet.get("publishedAt", "")
            
            # Only last 3 days videos — older ones jobs expire ஆகிடும்
            pub_date = datetime.fromisoformat(published.replace("Z", "+00:00"))
            if datetime.now(pub_date.tzinfo) - pub_date > timedelta(days=3):
                continue
            
            videos.append({
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "description": snippet.get("description", ""),
                "published_at": published,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "channel": channel_name,
                "thumbnail": snippet.get("thumbnails", {}).get("medium", {}).get("url", ""),
            })
        
        print(f"✅ {channel_name}: {len(videos)} recent videos fetched via API")
        
    except Exception as e:
        print(f"YouTube API error for {channel_name}: {e}")
        return fetch_youtube_via_rss(channel_id, channel_name, max_results)
    
    return videos


def fetch_youtube_via_rss(channel_id: str, channel_name: str, max_results: int = 10) -> list:
    """
    Fallback: YouTube RSS feed — No API key needed!
    Free, no quota limit
    """
    videos = []
    try:
        rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
        r = requests.get(rss_url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        
        from xml.etree import ElementTree as ET
        root = ET.fromstring(r.text)
        ns = {
            'atom': 'http://www.w3.org/2005/Atom',
            'yt': 'http://www.youtube.com/xml/schemas/2015',
            'media': 'http://search.yahoo.com/mrss/',
        }
        
        entries = root.findall('atom:entry', ns)[:max_results]
        for entry in entries:
            video_id = entry.find('yt:videoId', ns)
            title = entry.find('atom:title', ns)
            published = entry.find('atom:published', ns)
            
            # Get full description (RSS only has partial — need to fetch video page)
            vid_id = video_id.text if video_id is not None else ""
            pub_str = published.text if published is not None else ""
            
            # Only last 3 days
            if pub_str:
                try:
                    pub_date = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                    if datetime.now(pub_date.tzinfo) - pub_date > timedelta(days=3):
                        continue
                except:
                    pass
            
            # Fetch full description from video page
            description = fetch_video_description(vid_id)
            
            videos.append({
                "video_id": vid_id,
                "title": title.text if title is not None else "",
                "description": description,
                "published_at": pub_str,
                "url": f"https://www.youtube.com/watch?v={vid_id}",
                "channel": channel_name,
            })
            
            time.sleep(0.5)  # Respectful delay
        
        print(f"✅ {channel_name}: {len(videos)} recent videos via RSS")
        
    except Exception as e:
        print(f"RSS error for {channel_name}: {e}")
    
    return videos


def fetch_video_description(video_id: str) -> str:
    """
    Video page-ல இருந்து full description extract பண்றோம்
    YouTube API இல்லாம கூட work ஆகும்
    """
    try:
        url = f"https://www.youtube.com/watch?v={video_id}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        r = requests.get(url, headers=headers, timeout=15)
        
        # Description is in the ytInitialData JSON
        match = re.search(r'"description":{"runs":\[{"text":"(.*?)"\}\]', r.text, re.DOTALL)
        if match:
            desc = match.group(1)
            desc = desc.encode().decode('unicode_escape')  # Unescape \n, \u etc
            return desc
        
        # Fallback: simpleText format
        match2 = re.search(r'"shortDescription":"(.*?)"(?:,"isCrawlable")', r.text, re.DOTALL)
        if match2:
            desc = match2.group(1)
            desc = desc.replace('\\n', '\n').replace('\\"', '"')
            return desc
            
    except Exception as e:
        pass
    
    return ""


# ════════════════════════════════════════════════════════════════════
#  STEP 2: Description → Job Links Extract
# ════════════════════════════════════════════════════════════════════

def extract_job_links(description: str, video_title: str) -> list:
    """
    Description-ல இருக்க job links extract பண்றோம்
    
    Example description:
    "Apply here: https://naukri.com/job/react-developer-xyz
     LinkedIn: https://linkedin.com/jobs/view/12345
     Form: https://forms.gle/abcde"
    """
    found_links = []
    
    # Pattern 1: Known job platform URLs
    for pattern in JOB_URL_PATTERNS:
        matches = re.findall(pattern, description, re.IGNORECASE)
        for url in matches:
            url = url.rstrip('.,;)')  # Clean trailing punctuation
            if url not in [l["url"] for l in found_links]:
                found_links.append({
                    "url": url,
                    "platform": detect_platform(url),
                    "apply_type": detect_apply_type(url),
                    "source_title": video_title[:80],
                })
    
    # Pattern 2: bit.ly / shortened URLs (need to resolve)
    short_urls = re.findall(r'https?://(?:bit\.ly|tinyurl\.com|t\.co|rb\.gy)/[^\s\)\"\']+', description)
    for short_url in short_urls:
        resolved = resolve_short_url(short_url)
        if resolved and is_job_url(resolved):
            found_links.append({
                "url": resolved,
                "platform": detect_platform(resolved),
                "apply_type": detect_apply_type(resolved),
                "source_title": video_title[:80],
                "original_short": short_url,
            })
    
    # Pattern 3: "Apply here:", "Job link:", "Link in description:" keywords near URLs
    keyword_patterns = [
        r'(?:apply|job link|link|apply here|apply now|click here)[:\s]+\n?(https?://[^\s\n]+)',
        r'(https?://[^\s\n]+)(?:\s*←\s*apply)',
    ]
    for pat in keyword_patterns:
        matches = re.findall(pat, description, re.IGNORECASE)
        for url in matches:
            url = url.rstrip('.,;)')
            if url not in [l["url"] for l in found_links] and is_job_url(url):
                found_links.append({
                    "url": url,
                    "platform": detect_platform(url),
                    "apply_type": detect_apply_type(url),
                    "source_title": video_title[:80],
                })
    
    return found_links


def detect_platform(url: str) -> str:
    """URL-ல இருந்து platform name detect பண்றோம்"""
    url_lower = url.lower()
    if "naukri.com" in url_lower:       return "Naukri"
    if "linkedin.com" in url_lower:     return "LinkedIn"
    if "indeed.com" in url_lower:       return "Indeed"
    if "shine.com" in url_lower:        return "Shine"
    if "internshala.com" in url_lower:  return "Internshala"
    if "instahyre.com" in url_lower:    return "Instahyre"
    if "wellfound.com" in url_lower:    return "Wellfound"
    if "unstop.com" in url_lower:       return "Unstop"
    if "freshersworld.com" in url_lower:return "Freshersworld"
    if "hirist.tech" in url_lower:      return "Hirist"
    if "forms.gle" in url_lower:        return "GoogleForm"
    if "docs.google.com/forms" in url_lower: return "GoogleForm"
    return "CompanySite"


def detect_apply_type(url: str) -> str:
    """
    Apply type detect பண்றோம்:
    - form: Google Form / direct form
    - resume: Resume upload required
    - easy_apply: LinkedIn Easy Apply
    - login: Login required
    """
    url_lower = url.lower()
    if "forms.gle" in url_lower or "docs.google.com/forms" in url_lower:
        return "google_form"
    if "linkedin.com/jobs" in url_lower:
        return "linkedin_easy_apply"
    if "naukri.com" in url_lower:
        return "naukri_apply"
    if "internshala.com" in url_lower:
        return "internshala_apply"
    return "direct_apply"


def is_job_url(url: str) -> bool:
    """URL job-related-ஆ இருக்கா check பண்றோம்"""
    job_keywords = ["job", "career", "hiring", "apply", "vacancy", "opening", "recruit", "forms.gle"]
    url_lower = url.lower()
    return any(kw in url_lower for kw in job_keywords)


def resolve_short_url(short_url: str) -> str:
    """bit.ly போன்ற shortened URLs-ஐ resolve பண்றோம்"""
    try:
        r = requests.head(short_url, allow_redirects=True, timeout=10)
        return r.url
    except:
        return ""


# ════════════════════════════════════════════════════════════════════
#  STEP 3: Link Alive Check
# ════════════════════════════════════════════════════════════════════

def check_link_status(url: str) -> dict:
    """
    Job link alive-ஆ இருக்கா check பண்றோம்
    
    Returns:
    {
        "status": "alive" | "expired" | "login_required" | "unknown",
        "http_code": 200,
        "message": "Job is active",
        "final_url": "actual url after redirects"
    }
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        }
        
        r = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        final_url = r.url
        code = r.status_code
        content = r.text.lower()
        
        # Expired indicators
        expired_phrases = [
            "job no longer available",
            "this job has expired",
            "job has been closed",
            "position has been filled",
            "no longer accepting",
            "job listing removed",
            "this posting has expired",
            "application closed",
            "deadline has passed",
            "இந்த job expire ஆகிவிட்டது",  # Tamil sites
        ]
        
        # Login required indicators
        login_phrases = [
            "please login",
            "sign in to apply",
            "create account to apply",
            "login to continue",
        ]
        
        if code == 404 or code == 410:
            return {"status": "expired", "http_code": code, "message": "Page not found — job removed", "final_url": final_url}
        
        if code == 403:
            return {"status": "login_required", "http_code": code, "message": "Login required to view", "final_url": final_url}
        
        if any(phrase in content for phrase in expired_phrases):
            return {"status": "expired", "http_code": code, "message": "Job marked as closed on page", "final_url": final_url}
        
        if any(phrase in content for phrase in login_phrases):
            return {"status": "login_required", "http_code": code, "message": "Must log in to apply", "final_url": final_url}
        
        if code == 200:
            return {"status": "alive", "http_code": code, "message": "Job is active ✅", "final_url": final_url}
        
        return {"status": "unknown", "http_code": code, "message": f"HTTP {code}", "final_url": final_url}
        
    except requests.exceptions.ConnectionError:
        return {"status": "expired", "http_code": 0, "message": "Site unreachable", "final_url": url}
    except requests.exceptions.Timeout:
        return {"status": "unknown", "http_code": 0, "message": "Timeout — try again later", "final_url": url}
    except Exception as e:
        return {"status": "unknown", "http_code": 0, "message": str(e), "final_url": url}


# ════════════════════════════════════════════════════════════════════
#  STEP 4: Job Details Extract from alive page
# ════════════════════════════════════════════════════════════════════

def extract_job_details(url: str, platform: str) -> dict:
    """
    Alive job page-ல இருந்து title, company, description extract
    ATS scoring-க்கு இந்த details use ஆகும்
    """
    details = {
        "title": "Unknown Role",
        "company": "Unknown Company",
        "location": "India",
        "description": "",
        "experience": "",
        "salary": "",
    }
    
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        r = requests.get(url, headers=headers, timeout=15)
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(r.text, "html.parser")
        
        if platform == "Naukri":
            title_el = soup.find("h1", class_="jd-header-title") or soup.find("h1")
            comp_el = soup.find("div", class_="jd-header-comp-name") or soup.find("a", class_="comp-name")
            loc_el = soup.find("a", class_="loc") or soup.find("span", class_="location")
            desc_el = soup.find("div", class_="job-desc") or soup.find("section", class_="job-desc")
            exp_el = soup.find("div", class_="exp") or soup.find("span", class_="expwdth")
            sal_el = soup.find("div", class_="salary-detail")
            
            if title_el: details["title"] = title_el.text.strip()
            if comp_el: details["company"] = comp_el.text.strip()
            if loc_el: details["location"] = loc_el.text.strip()
            if desc_el: details["description"] = desc_el.text.strip()[:1000]
            if exp_el: details["experience"] = exp_el.text.strip()
            if sal_el: details["salary"] = sal_el.text.strip()
        
        elif platform == "LinkedIn":
            title_el = soup.find("h1", class_="top-card-layout__title")
            comp_el = soup.find("a", class_="topcard__org-name-link") or soup.find("span", class_="topcard__flavor")
            loc_el = soup.find("span", class_="topcard__flavor--bullet")
            desc_el = soup.find("div", class_="show-more-less-html__markup")
            
            if title_el: details["title"] = title_el.text.strip()
            if comp_el: details["company"] = comp_el.text.strip()
            if loc_el: details["location"] = loc_el.text.strip()
            if desc_el: details["description"] = desc_el.text.strip()[:1000]
        
        elif platform == "GoogleForm":
            # Google Form — title only, no job description
            title_el = soup.find("div", class_="freebirdFormviewerViewHeaderTitle")
            if title_el: details["title"] = title_el.text.strip()
            details["description"] = "Application form — auto-fill with profile details"
        
        else:
            # Generic extraction for any site
            title_el = soup.find("h1")
            if title_el: details["title"] = title_el.text.strip()
            
            # Meta description often has job summary
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc: details["description"] = meta_desc.get("content", "")[:500]
            
            # Try to find company from common patterns
            og_site = soup.find("meta", property="og:site_name")
            if og_site: details["company"] = og_site.get("content", "")
    
    except Exception as e:
        print(f"Extract details error for {url}: {e}")
    
    return details


# ════════════════════════════════════════════════════════════════════
#  STEP 5: Auto Apply (Resume attach + form fill)
# ════════════════════════════════════════════════════════════════════

async def auto_apply_youtube_job(job: dict, profile: dict, resume_text: str) -> dict:
    """
    Job type-ஐ பொறுத்து different apply methods use பண்றோம்
    """
    apply_type = job.get("apply_type", "direct_apply")
    url = job.get("apply_url", "")
    
    result = {"success": False, "method": apply_type, "message": ""}
    
    try:
        if apply_type == "google_form":
            result = await apply_google_form(url, profile, resume_text)
        
        elif apply_type == "linkedin_easy_apply":
            result = await apply_linkedin(url, profile, resume_text)
        
        elif apply_type == "naukri_apply":
            result = await apply_naukri(url, profile, resume_text)
        
        else:
            # Generic Playwright apply
            result = await apply_generic(url, profile, resume_text)
    
    except Exception as e:
        result["message"] = str(e)
    
    return result


async def apply_google_form(url: str, profile: dict, resume_text: str) -> dict:
    """
    Google Form-ஐ auto-fill பண்றோம்
    Name, Email, Phone, College, Skills போன்றவை fill ஆகும்
    """
    from playwright.async_api import async_playwright
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(url, timeout=30000)
            await page.wait_for_timeout(2000)
            
            # Google Form field filling
            # Text inputs
            text_inputs = await page.query_selector_all('input[type="text"], input[type="email"]')
            
            for inp in text_inputs:
                label = await inp.get_attribute("aria-label") or ""
                placeholder = await inp.get_attribute("placeholder") or ""
                hint = (label + " " + placeholder).lower()
                
                value = ""
                if any(w in hint for w in ["name", "பெயர்"]):
                    value = profile.get("name", "")
                elif any(w in hint for w in ["email", "mail", "மின்னஞ்சல்"]):
                    value = profile.get("email", "")
                elif any(w in hint for w in ["phone", "mobile", "number", "தொலைபேசி"]):
                    value = profile.get("phone", "")
                elif any(w in hint for w in ["college", "university", "institution", "கல்லூரி"]):
                    edu = profile.get("education", [{}])
                    value = edu[0].get("institution", "") if edu else ""
                elif any(w in hint for w in ["degree", "qualification"]):
                    edu = profile.get("education", [{}])
                    value = edu[0].get("degree", "") if edu else ""
                elif any(w in hint for w in ["year", "graduation", "பாஸ்"]):
                    edu = profile.get("education", [{}])
                    value = edu[0].get("year", "") if edu else ""
                elif any(w in hint for w in ["skill", "technology", "tech stack"]):
                    value = ", ".join(profile.get("skills", [])[:8])
                elif any(w in hint for w in ["experience", "exp", "years"]):
                    value = profile.get("experience_level", "0-1 years")
                elif any(w in hint for w in ["linkedin"]):
                    value = profile.get("linkedin", "")
                elif any(w in hint for w in ["github", "portfolio"]):
                    value = profile.get("github", "")
                elif any(w in hint for w in ["location", "city", "place"]):
                    value = profile.get("location", "Coimbatore, Tamil Nadu")
                elif any(w in hint for w in ["salary", "ctc", "expected"]):
                    value = profile.get("expected_salary", "3-6 LPA")
                
                if value:
                    await inp.fill(str(value))
            
            # Textarea (cover letter, message, about yourself)
            textareas = await page.query_selector_all('textarea')
            for ta in textareas:
                label = await ta.get_attribute("aria-label") or ""
                if any(w in label.lower() for w in ["cover", "about", "message", "yourself", "why", "reason"]):
                    cover = f"""Hello,

I am {profile.get('name', 'Candidate')}, a Full Stack Developer from {profile.get('location', 'Coimbatore, Tamil Nadu')}.

{profile.get('summary', '')}

Key Skills: {', '.join(profile.get('skills', [])[:10])}

I am excited about this opportunity and believe my skills align well with the requirements.

Best regards,
{profile.get('name', '')}
{profile.get('email', '')}
{profile.get('phone', '')}"""
                    await ta.fill(cover)
            
            # Submit button
            submit_btns = await page.query_selector_all(
                'div[role="button"]:has-text("Submit"), '
                'span:has-text("Submit"), '
                'button:has-text("Submit")'
            )
            
            if submit_btns:
                await submit_btns[0].click()
                await page.wait_for_timeout(2000)
                
                # Check success
                content = await page.content()
                if any(w in content.lower() for w in ["response recorded", "submitted", "thank you", "received"]):
                    await browser.close()
                    return {"success": True, "method": "google_form", "message": "Form submitted ✅"}
            
            await browser.close()
            return {"success": False, "method": "google_form", "message": "Submit button not found"}
    
    except Exception as e:
        return {"success": False, "method": "google_form", "message": str(e)}


async def apply_linkedin(url: str, profile: dict, resume_text: str) -> dict:
    """LinkedIn Easy Apply automation"""
    from playwright.async_api import async_playwright
    
    email = os.getenv("LINKEDIN_EMAIL")
    password = os.getenv("LINKEDIN_PASSWORD")
    
    if not email or not password:
        return {"success": False, "method": "linkedin", "message": "LinkedIn credentials missing"}
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            ctx = await browser.new_context()
            page = await ctx.new_page()
            
            # Login
            await page.goto("https://www.linkedin.com/login", timeout=30000)
            await page.fill('#username', email)
            await page.fill('#password', password)
            await page.click('button[type="submit"]')
            await page.wait_for_load_state("networkidle", timeout=15000)
            
            # Go to job page
            await page.goto(url, timeout=30000)
            await page.wait_for_timeout(2000)
            
            # CAPTCHA check
            if "checkpoint" in page.url or "captcha" in (await page.content()).lower():
                await browser.close()
                return {"success": False, "method": "linkedin", "message": "CAPTCHA detected — marked as pending"}
            
            # Click Easy Apply
            easy_apply_btn = await page.query_selector('button.jobs-apply-button, button:has-text("Easy Apply")')
            if not easy_apply_btn:
                await browser.close()
                return {"success": False, "method": "linkedin", "message": "No Easy Apply button found"}
            
            await easy_apply_btn.click()
            await page.wait_for_timeout(2000)
            
            # Fill form fields in modal
            for _ in range(5):  # Max 5 pages in Easy Apply
                # Phone field
                phone_input = await page.query_selector('input[id*="phoneNumber"]')
                if phone_input:
                    await phone_input.fill(profile.get("phone", ""))
                
                # Next/Submit
                next_btn = await page.query_selector('button[aria-label="Continue to next step"], button:has-text("Next")')
                submit_btn = await page.query_selector('button[aria-label="Submit application"], button:has-text("Submit application")')
                
                if submit_btn:
                    await submit_btn.click()
                    await browser.close()
                    return {"success": True, "method": "linkedin_easy_apply", "message": "Applied via LinkedIn Easy Apply ✅"}
                elif next_btn:
                    await next_btn.click()
                    await page.wait_for_timeout(1500)
                else:
                    break
            
            await browser.close()
            return {"success": False, "method": "linkedin", "message": "Could not complete multi-step form"}
    
    except Exception as e:
        return {"success": False, "method": "linkedin", "message": str(e)}


async def apply_naukri(url: str, profile: dict, resume_text: str) -> dict:
    """Naukri apply with profile"""
    from playwright.async_api import async_playwright
    
    email = os.getenv("NAUKRI_EMAIL")
    password = os.getenv("NAUKRI_PASSWORD")
    
    if not email or not password:
        return {"success": False, "method": "naukri", "message": "Naukri credentials missing"}
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            # Login
            await page.goto("https://www.naukri.com/nlogin/login", timeout=30000)
            await page.fill('#usernameField', email)
            await page.fill('#passwordField', password)
            await page.click('button[type="submit"]')
            await page.wait_for_load_state("networkidle", timeout=15000)
            
            # Go to job
            await page.goto(url, timeout=30000)
            await page.wait_for_timeout(2000)
            
            if "captcha" in (await page.content()).lower():
                await browser.close()
                return {"success": False, "method": "naukri", "message": "CAPTCHA — marked as pending"}
            
            # Apply button
            apply_btn = await page.query_selector('button#apply-button, button.apply-button, button:has-text("Apply")')
            if apply_btn:
                await apply_btn.click()
                await page.wait_for_timeout(2000)
                await browser.close()
                return {"success": True, "method": "naukri_apply", "message": "Applied on Naukri ✅"}
            
            await browser.close()
            return {"success": False, "method": "naukri", "message": "Apply button not found"}
    
    except Exception as e:
        return {"success": False, "method": "naukri", "message": str(e)}


async def apply_generic(url: str, profile: dict, resume_text: str) -> dict:
    """Generic apply for company websites"""
    from playwright.async_api import async_playwright
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(url, timeout=30000)
            await page.wait_for_timeout(2000)
            
            if "captcha" in (await page.content()).lower():
                await browser.close()
                return {"success": False, "method": "generic", "message": "CAPTCHA — marked pending"}
            
            # Fill common fields
            field_map = {
                'input[name*="name"], input[placeholder*="name"]': profile.get("name", ""),
                'input[type="email"], input[name*="email"]': profile.get("email", ""),
                'input[type="tel"], input[name*="phone"]': profile.get("phone", ""),
                'input[name*="linkedin"]': profile.get("linkedin", ""),
                'input[name*="github"]': profile.get("github", ""),
            }
            for selector, value in field_map.items():
                try:
                    el = await page.query_selector(selector)
                    if el and value:
                        await el.fill(value)
                except:
                    pass
            
            # Try submit
            submit = await page.query_selector(
                'button[type="submit"], input[type="submit"], button:has-text("Apply"), button:has-text("Submit")'
            )
            if submit:
                await submit.click()
                await page.wait_for_timeout(2000)
                await browser.close()
                return {"success": True, "method": "generic", "message": "Applied ✅"}
            
            await browser.close()
            return {"success": False, "method": "generic", "message": "No submit button found — marked pending"}
    
    except Exception as e:
        return {"success": False, "method": "generic", "message": str(e)}


# ════════════════════════════════════════════════════════════════════
#  MAIN ORCHESTRATOR — main.py-ல இதை call பண்றோம்
# ════════════════════════════════════════════════════════════════════

async def run_youtube_job_hunt(profile: dict, db, log_fn=print) -> dict:
    """
    Full YouTube job hunting pipeline
    main.py → scrape_all_platforms() -ல இதை call பண்றோம்
    """
    stats = {"videos_checked": 0, "links_found": 0, "alive": 0, "applied": 0, "expired": 0, "pending": 0}
    
    # Load channels from DB (UI-ல add பண்ணவை) or use defaults
    channels = DEFAULT_CHANNELS
    if db:
        db_channels = list(db.yt_channels.find({"enabled": True}, {"_id": 0}))
        if db_channels:
            channels = db_channels
    
    log_fn(f"📺 YouTube: Checking {len(channels)} channels...")
    
    for channel in channels:
        if not channel.get("enabled", True):
            continue
        
        log_fn(f"  📡 Fetching: {channel['name']}")
        videos = fetch_youtube_videos(
            channel["channel_id"],
            channel["name"],
            max_results=5
        )
        stats["videos_checked"] += len(videos)
        
        for video in videos:
            log_fn(f"  🎬 Video: {video['title'][:50]}")
            
            # Extract job links from description
            links = extract_job_links(video["description"], video["title"])
            log_fn(f"    🔗 Found {len(links)} job links")
            stats["links_found"] += len(links)
            
            for link_info in links:
                url = link_info["url"]
                
                # Skip already processed
                if db and db.jobs.find_one({"apply_url": url}):
                    continue
                
                # Check if link is alive
                log_fn(f"    🔍 Checking: {url[:60]}...")
                status = check_link_status(url)
                
                if status["status"] == "expired":
                    stats["expired"] += 1
                    log_fn(f"    ❌ Expired: {url[:50]}")
                    # Save as expired so we don't check again
                    if db:
                        db.jobs.insert_one({
                            "title": link_info.get("source_title", "Unknown"),
                            "company": "Unknown",
                            "apply_url": url,
                            "platform": f"YouTube-{channel['name']}",
                            "status": "expired",
                            "source": "youtube",
                            "video_title": video["title"],
                            "created_at": datetime.now(),
                        })
                    continue
                
                # Alive or login_required — extract details
                log_fn(f"    ✅ Alive! Extracting details...")
                stats["alive"] += 1
                
                job_details = extract_job_details(url, link_info["platform"])
                
                # Build job object
                job = {
                    "title": job_details["title"],
                    "company": job_details["company"],
                    "location": job_details.get("location", "India"),
                    "apply_url": url,
                    "description": job_details["description"],
                    "platform": f"YouTube-{channel['name']}",
                    "apply_type": link_info["apply_type"],
                    "source": "youtube",
                    "video_title": video["title"],
                    "video_url": video["url"],
                    "channel_name": channel["name"],
                    "status": "found",
                    "ats_score": 0,
                    "created_at": datetime.now(),
                    "link_status": status["status"],
                }
                
                # ATS Score
                try:
                    import anthropic
                    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
                    skills = profile.get("skills", [])
                    msg = client.messages.create(
                        model="claude-sonnet-4-20250514",
                        max_tokens=200,
                        messages=[{
                            "role": "user",
                            "content": f"""Score job match (0-100) for candidate with skills: {', '.join(skills[:10])}.
Job: {job['title']} at {job['company']}.
Description: {job_details['description'][:300]}
Reply ONLY JSON: {{"score": 75, "verdict": "Good Match", "matched": ["React"], "missing": ["Docker"]}}"""
                        }]
                    )
                    text = msg.content[0].text
                    text = text[text.find("{"):text.rfind("}")+1]
                    result = json.loads(text)
                    job["ats_score"] = result.get("score", 50)
                    job["verdict"] = result.get("verdict", "")
                    job["matched_skills"] = result.get("matched", [])
                    job["missing_skills"] = result.get("missing", [])
                except:
                    job["ats_score"] = 50
                
                # Save to DB
                if db:
                    db.jobs.insert_one({**job})
                
                # Auto Apply if score >= threshold
                min_score = int(os.getenv("MIN_ATS_SCORE", 60))
                if job["ats_score"] >= min_score:
                    log_fn(f"    🚀 Auto-applying: {job['title']} (ATS: {job['ats_score']}%)")
                    
                    # Generate tailored resume
                    try:
                        import anthropic
                        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
                        resume_msg = client.messages.create(
                            model="claude-sonnet-4-20250514",
                            max_tokens=800,
                            messages=[{
                                "role": "user",
                                "content": f"""Write a tailored resume summary for:
Candidate: {profile.get('name')}
Skills: {', '.join(profile.get('skills', [])[:12])}
Experience: {json.dumps(profile.get('experience', [])[:2])}
Target: {job['title']} at {job['company']}
Job Description: {job_details['description'][:400]}
Write 3 focused paragraphs, ATS-optimized."""
                            }]
                        )
                        resume_text = resume_msg.content[0].text
                    except:
                        resume_text = profile.get("summary", "")
                    
                    # Apply
                    apply_result = await auto_apply_youtube_job(job, profile, resume_text)
                    
                    new_status = "applied" if apply_result["success"] else "pending"
                    stats["applied" if apply_result["success"] else "pending"] += 1
                    
                    if db:
                        db.jobs.update_one(
                            {"apply_url": url},
                            {"$set": {
                                "status": new_status,
                                "apply_result": apply_result["message"],
                                "generated_resume": resume_text[:500],
                                "applied_at": datetime.now() if apply_result["success"] else None,
                            }}
                        )
                    
                    log_fn(f"    {'✅ Applied!' if apply_result['success'] else '⏳ Pending: ' + apply_result['message']}")
                
                await asyncio.sleep(2)  # Respectful delay between jobs
    
    log_fn(f"📺 YouTube Hunt Complete: {stats}")
    return stats


# ════════════════════════════════════════════════════════════════════
#  CHANNEL MANAGEMENT — UI-ல add/remove பண்ண API endpoints
#  main.py-ல இந்த routes add பண்ணணும்
# ════════════════════════════════════════════════════════════════════
"""
# main.py-ல இந்த routes add பண்ணுங்க:

from youtube_scraper import run_youtube_job_hunt, DEFAULT_CHANNELS

@app.get("/api/yt-channels")
def get_yt_channels():
    db = get_db()
    channels = list(db.yt_channels.find({}, {"_id": 0})) if db else DEFAULT_CHANNELS
    return {"channels": channels or DEFAULT_CHANNELS}

@app.post("/api/yt-channels")
def add_yt_channel(channel: dict):
    db = get_db()
    if db:
        db.yt_channels.update_one(
            {"channel_id": channel["channel_id"]},
            {"$set": {**channel, "enabled": True}},
            upsert=True
        )
    return {"success": True}

@app.patch("/api/yt-channels/{channel_id}")
def toggle_yt_channel(channel_id: str, data: dict):
    db = get_db()
    if db:
        db.yt_channels.update_one({"channel_id": channel_id}, {"$set": data})
    return {"success": True}

@app.delete("/api/yt-channels/{channel_id}")
def delete_yt_channel(channel_id: str):
    db = get_db()
    if db:
        db.yt_channels.delete_one({"channel_id": channel_id})
    return {"success": True}

# scrape_all_platforms()-ல இந்த line add பண்ணுங்க:
# yt_stats = await run_youtube_job_hunt(profile, db, log)
"""
