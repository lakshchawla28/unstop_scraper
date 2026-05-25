import requests
import json
import time
import csv

def write_csv(filename, opportunities):
    with open(filename, "w", newline='', encoding="utf-8") as csvfile:
        fieldnames = ['Score', 'Matched Skills', 'Type', 'Location', 'Stipend', 'Time Left', 'Title', 'Link']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        for opp in opportunities:
            writer.writerow({
                'Score': opp['score'],
                'Matched Skills': opp['matched_skills'],
                'Type': opp['type'],
                'Location': opp['location'],
                'Stipend': opp['stipend'],
                'Time Left': opp['time_left'],
                'Title': opp['title'],
                'Link': opp['link']
            })

def scrape_unstop_opportunities():
    """
    Scrapes Hackathons and Internships from Unstop's public API.
    Version 3.0: Accurate WFH/Delhi filtering and Paid/Unpaid Stipend detection.
    """
    
    MAX_PAGES = 50
    core_skills = ["python", "data engineer", "machine learning", "ai", "ml", "software", "developer", "react", "fastapi", "pandas", "data science"]
    blacklist = ["marketing", "hr", "human resources", "sales", "content", "interior", "designer", "business development", "bda", "finance", "accounting", "seo", "campus ambassador", "ambassador"]
    
    # Strictly Approved Cities
    approved_cities = ["new delhi", "delhi", "ncr", "noida", "gurugram", "gurgaon"]
    
    # Banned Cities (to reject fake WFH listings)
    banned_cities = ["meerut", "merrut", "ahmedabad", "mumbai", "bangalore", "bengaluru", "pune", "hyderabad", "chennai", "kolkata", "jaipur", "chandigarh", "indore", "surat"]
    
    endpoints = {
        "Hackathons": "https://unstop.com/api/public/opportunity/search-result?opportunity=hackathons",
        "Internships": "https://unstop.com/api/public/opportunity/search-result?opportunity=internships"
    }
    
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json"
    }
    
    matched_opportunities = []

    print(f"Starting Unstop Scraper v3.0 (Fast Scan: {MAX_PAGES} pages)...\n")

    for category, base_url in endpoints.items():
        print(f"--- Scanning {category} ---")
        
        for page in range(1, MAX_PAGES + 1):
            url = f"{base_url}&page={page}"
            
            try:
                response = requests.get(url, headers=headers)
                if response.status_code != 200:
                    break
                    
                data = response.json()
                opportunities_list = data.get('data', {}).get('data', [])
                
                if not opportunities_list:
                    break
                    
                print(f"  [Page {page}] Analyzing {len(opportunities_list)} items...")
                
                for item in opportunities_list:
                    if item.get('status') != 'LIVE':
                        continue
                        
                    reg_req = item.get('regnRequirements', {})
                    remain_days = reg_req.get('remain_days', 'Active')
                    if "Ended" in remain_days or "ago" in remain_days or "0 days" in remain_days:
                        continue
                        
                    title = item.get('title', '').lower()
                    details = item.get('details', '').lower()
                    region = item.get('region', '').lower()
                    
                    # EXTRACT JOB DETAILS (For Internships mostly)
                    job_detail = item.get('jobDetail', {})
                    job_type = job_detail.get('type', 'unknown').lower() # wfh, in_office, etc.
                    paid_status = job_detail.get('paid_unpaid', 'unknown').lower()
                    min_sal = job_detail.get('min_salary')
                    max_sal = job_detail.get('max_salary')
                    
                    stipend_str = "Unpaid"
                    if paid_status == 'paid':
                        stipend_str = f"Paid ({min_sal}-{max_sal})" if min_sal else "Paid"

                    # SUPER STRICT LOCATION WHITELIST
                    actual_locations = []
                    if region: 
                        actual_locations.append(region.lower())
                    for l in job_detail.get('locations', []):
                        if isinstance(l, dict) and l.get('location'): 
                            actual_locations.append(l.get('location').lower())
                        elif isinstance(l, str) and l:
                            actual_locations.append(l.lower())
                            
                    # If it says "wfh" but has NO locations listed, we assume it's purely remote
                    if "wfh" in job_type and not actual_locations:
                        actual_locations.append("remote")
                        
                    valid_locs = ["online", "remote", "new delhi", "delhi", "ncr", "noida", "gurugram", "gurgaon", "india", "multiple", "anywhere", "work from home", "pan india", "virtual"]
                    
                    is_location_safe = True
                    for loc in actual_locations:
                        # If ANY location attached to this job doesn't contain a valid word, REJECT IT!
                        if not any(v in loc for v in valid_locs):
                            is_location_safe = False
                            break
                            
                    if not is_location_safe:
                        continue
                        
                    is_wfh = "wfh" in job_type or "remote" in actual_locations or "online" in actual_locations

                    # SCORING SYSTEM
                    score = 0
                    is_blacklisted = any(bad_word in title for bad_word in blacklist)
                    
                    if is_blacklisted:
                        continue
                        
                    matched_skills_list = []
                    for skill in core_skills:
                        if skill in title:
                            score += 20 # Priority
                            matched_skills_list.append(skill)
                        elif skill in details:
                            score += 2
                            matched_skills_list.append(skill)
                            
                    # STIPEND SCORING
                    if paid_status == 'paid' or min_sal:
                        score += 30 # Massive priority for PAID internships!
                        
                    if score > 0:
                        public_url = item.get('public_url', '')
                        matched_skills_list = list(set(matched_skills_list))
                        
                        # Show all locations extracted, capitalized
                        location_display = " / ".join([l.title() for l in actual_locations]) if actual_locations else "Unspecified"
                        
                        matched_opportunities.append({
                            "category": category,
                            "title": item.get('title', 'Unknown Title'),
                            "score": score,
                            "matched_skills": ", ".join(matched_skills_list).upper(),
                            "type": "WFH" if is_wfh else "In-Office",
                            "location": location_display,
                            "stipend": stipend_str,
                            "time_left": remain_days,
                            "link": f"https://unstop.com/{public_url}"
                        })
                        
            except Exception as e:
                print(f"  [Page {page}] Error: {e}")
                
            time.sleep(0.1)
            
    print(f"\nScanning complete! Found {len(matched_opportunities)} perfect matches.")
    
    matched_opportunities = sorted(matched_opportunities, key=lambda x: x['score'], reverse=True)
    
    hackathons = [opp for opp in matched_opportunities if opp['category'] == 'Hackathons']
    internships = [opp for opp in matched_opportunities if opp['category'] == 'Internships']
    
    write_csv("d:/web scraping/unstop_scraper/my_hackathons.csv", hackathons)
    write_csv("d:/web scraping/unstop_scraper/my_internships.csv", internships)

    print("Successfully separated results!")
    print(f"1. Saved {len(hackathons)} Hackathons to my_hackathons.csv")
    print(f"2. Saved {len(internships)} Internships to my_internships.csv")

if __name__ == "__main__":
    scrape_unstop_opportunities()
