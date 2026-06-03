import os
import smtplib
import xml.etree.ElementTree as ET
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from difflib import SequenceMatcher
import httpx
import google.generativeai as genai
from dotenv import load_dotenv

# 1. Initialization & Environment Safety
load_dotenv()
GOOGLE_API_KEY = os.getenv("GEMINI_API_KEY")
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_PASSWORD = os.getenv("GMAIL_PASSWORD") 

if not all([GOOGLE_API_KEY, GMAIL_USER, GMAIL_PASSWORD]):
    raise ValueError("Missing critical environment keys. Verify your GitHub Secrets Setup.")

genai.configure(api_key=GOOGLE_API_KEY)

# 2. Map Specialized Tech and Business RSS Endpoints
PLATFORM_FEEDS = {
    "OpenAI Blog": "https://openai.com",
    "Google DeepMind Blog": "https://deepmind.google",
    "MIT News": "https://mit.edu",
    "KDnuggets": "https://kdnuggets.com",
    "Topbots": "https://topbots.com",
    "Techmeme (Tech Trends)": "https://techmeme.com",
    "Yahoo Finance (Business Intel)": "https://yahoo.com",
    "BBC World News": "http://bbci.co.uk"
}

# 3. Map Targeted Categories via Free Google News Feed Queries
TOPICS = {
    "AI News Ecosystem": "artificial+intelligence+OR+LLM+OR+machine+learning",
    "Nutrition & Dietary Science": "nutrition+science+OR+dietary+health+OR+metabolic",
    "Health & Medicine": "medical+research+OR+clinical+health+OR+breakthrough",
    "General Science": "space+exploration+OR+quantum+physics+OR+evolutionary+science",
    "Local News (Bay Area / East Bay)": "Bay+Area+California+OR+East+Bay+news+OR+Oakland+San+Francisco",
}

def clean_xml_text(text):
    """Safely scrubs HTML strings often embedded inside raw RSS XML data fields."""
    if not text: 
        return ""
    return text.split("<")[0].strip()

def is_duplicate(new_title, existing_titles, threshold=0.6):
    """Deduplication Module: Performs a semantic match across harvested titles."""
    for title in existing_titles:
        similarity = SequenceMatcher(None, new_title.lower(), title.lower()).ratio()
        if similarity >= threshold:
            return True
    return False

def fetch_rss_feed(url, existing_titles, max_items=4):
    """Fetches and extracts clean headline payloads from an RSS source."""
    articles = []
    headers = {"User-Agent": "Mozilla/5.0 NewsAggregator/1.0"}
    try:
        response = httpx.get(url, timeout=10.0, follow_redirects=True, headers=headers)
        if response.status_code != 200: 
            return articles
            
        root = ET.fromstring(response.content)
        for item in root.findall(".//item")[:max_items]:
            title = item.find("title")
            description = item.find("description")
            
            title_text = clean_xml_text(title.text if title is not None else "")
            desc_text = clean_xml_text(description.text if description is not None else "")
            
            if title_text and not is_duplicate(title_text, existing_titles):
                existing_titles.add(title_text)
                articles.append({"title": title_text, "summary": desc_text})
    except Exception as e:
        print(f"   [Warning] Skipping endpoint due to parsing limit: {e}")
    return articles

def gather_all_news_streams():
    """Aggregates text data from corporate blogs, technical feeds, and keywords."""
    aggregated_text = ""
    seen_titles = set() 
    
    print("-> Indexing Corporate, Research & Technical Feeds...")
    for source_name, url in PLATFORM_FEEDS.items():
        articles = fetch_rss_feed(url, seen_titles)
        if articles:
            aggregated_text += f"\n=== PLATFORM SOURCE: {source_name.upper()} ===\n"
            for art in articles:
                aggregated_text += f"Title: {art['title']}\nSummary: {art['summary']}\n\n"

    print("-> Indexing Targeted Topic Keyword Streams...")
    for topic_name, query in TOPICS.items():
        url = f"https://google.com{query}&hl=en-US&gl=US&ceid=US:en"
        articles = fetch_rss_feed(url, seen_titles)
        if articles:
            aggregated_text += f"\n=== TOPIC STREAM: {topic_name.upper()} ===\n"
            for art in articles:
                aggregated_text += f"Title: {art['title']}\nSummary: {art['summary']}\n\n"
                
    print(f"-> Filtered out duplicates. Total unique articles collected: {len(seen_titles)}")
    return aggregated_text

def generate_curated_brief(raw_data):
    """Leverages free-tier Gemini Flash to process raw news and synthesize closed apps."""
    model = genai.GenerativeModel('gemini-2.5-flash')
    master_prompt = (
        "You are an elite, objective, research-focused news editor.\n"
        "Synthesize the raw news data provided below into a highly structured daily briefing document.\n\n"
        "Your output must strictly replicate the editorial logic of these key platforms:\n"
        "1. THE NEURON DAILY & SMARTNEWS Style: Actively analyze the AI updates and organize them into an actionable business framework ('How to use this AI tool/model at work today'). Group local updates (Bay Area / East Bay) separately.\n"
        "2. BRIEFLY Style: General news blocks must use clean, scannable bullet points. Limit major stories to a 3-bullet factual summary.\n"
        "3. PARTICLE & GROUND NEWS Style: Maintain absolute corporate and media literacy. Isolate technical facts from marketing hype.\n\n"
        f"RAW AGGREGATED TEXT DATA:\n{raw_data}"
    )
    return model.generate_content(master_prompt).text

def append_to_archive(brief_content):
    """Appends the day's brief to a localized Markdown log for portfolio building."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    with open("ARCHIVE.md", "a") as f:
        f.write(f"\n\n# News Briefing Archive - {date_str}\n")
        f.write(brief_content)
    print("-> Saved update securely to local ARCHIVE.md")

def send_email_digest(brief_content):
    """Dispatches HTML-wrapped newsletter transmission using Gmail's SMTP systems."""
    date_str = datetime.now().strftime("%B %d, %Y")
    msg = MIMEMultipart()
    msg['From'] = GMAIL_USER
    msg['To'] = GMAIL_USER 
    msg['Subject'] = f"Your Curated AI & Global Briefing - {date_str}"
    
    html_body = f"""
    <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 8px;">
                <h2 style="color: #2c3e50; border-bottom: 2px solid #34495e; padding-bottom: 10px;">Daily Intelligence Brief</h2>
                <div style="white-space: pre-wrap;">{brief_content}</div>
                <footer style="margin-top: 20px; font-size: 0.8em; color: #7f8c8d; border-top: 1px solid #eee; padding-top: 10px;">
                    Automated Data Pipeline Engine via GitHub Actions.
                </footer>
            </div>
        </body>
    </html>
    """
    msg.attach(MIMEText(html_body, 'html'))
    
    with smtplib.SMTP("://gmail.com", 587) as server:
        server.starttls()
        server.login(GMAIL_USER, GMAIL_PASSWORD)
        server.send_message(msg)
    print("-> Daily brief dispatched successfully to your Gmail inbox.")

if __name__ == "__main__":
    raw_payload = gather_all_news_streams()
    if raw_payload.strip():
        final_brief = generate_curated_brief(raw_payload)
        append_to_archive(final_brief)
        send_email_digest(final_brief)
