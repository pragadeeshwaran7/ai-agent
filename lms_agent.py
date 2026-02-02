"""
VIT LMS Assignment Agent
Automates checking assignments, tracking deadlines, and notifying about pending work.
"""

import time
import json
import os
import re
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import warnings
warnings.filterwarnings('ignore')

try:
    from webdriver_manager.chrome import ChromeDriverManager
    USE_WEBDRIVER_MANAGER = True
except ImportError:
    USE_WEBDRIVER_MANAGER = False

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

import requests


class AIAssistant:
    def __init__(self, api_key: str = None, provider: str = "openai", model: str = None, base_url: str = None):
        self.api_key = api_key
        self.provider = provider.lower() if provider else "none"
        self.base_url = base_url
        self.model = model or self._get_default_model()
        self.enabled = self.provider != "none" and api_key is not None
        
        if self.enabled and self.provider == "openai" and OPENAI_AVAILABLE:
            openai.api_key = api_key
        elif self.enabled and self.provider == "anthropic" and ANTHROPIC_AVAILABLE:
            self.client = anthropic.Anthropic(api_key=api_key)
    
    def _get_default_model(self) -> str:
        defaults = {
            "openai": "gpt-3.5-turbo",
            "anthropic": "claude-3-haiku-20240307",
            "ollama": "llama2"
        }
        return defaults.get(self.provider, "gpt-3.5-turbo")
    
    def analyze_assignment(self, assignment: Dict) -> Dict:
        if not self.enabled:
            return {"summary": None, "suggestions": None, "estimated_time": None}
        
        description = assignment.get('description', '')
        name = assignment.get('name', 'Unknown')
        course = assignment.get('course', 'Unknown')
        due_date = assignment.get('due_date', 'Not specified')
        days_remaining = assignment.get('days_remaining')
        
        prompt = f"""Analyze this assignment and provide helpful insights:

Assignment: {name}
Course: {course}
Due Date: {due_date}
Days Remaining: {days_remaining} days
Description: {description[:1000] if description else 'No description available'}

Please provide:
1. A brief summary of what the assignment requires
2. Key tasks or steps needed to complete it
3. Estimated time to complete (in hours)
4. Priority level (High/Medium/Low) based on deadline
5. Any helpful tips or suggestions

Format your response as JSON with keys: summary, tasks, estimated_time_hours, priority, tips"""
        
        try:
            response = self._call_ai(prompt)
            return self._parse_ai_response(response)
        except Exception as e:
            print(f"      AI analysis error: {e}")
            return {"summary": None, "suggestions": None, "estimated_time": None}
    
    def analyze_all_assignments(self, assignments: List[Dict]) -> Dict:
        if not self.enabled or not assignments:
            return {"prioritization": None, "workload": None, "recommendations": None}
        
        urgent = [a for a in assignments if a.get('days_remaining', 999) < 7 and a.get('days_remaining') is not None]
        overdue = [a for a in assignments if a.get('days_remaining', 0) < 0]
        
        assignment_summary = "\n".join([
            f"- {a.get('name')} ({a.get('course')}): Due in {a.get('days_remaining', '?')} days"
            for a in assignments[:10]
        ])
        
        prompt = f"""Analyze these assignments and provide strategic insights:

Total Assignments: {len(assignments)}
Urgent (due < 7 days): {len(urgent)}
Overdue: {len(overdue)}

Assignments:
{assignment_summary}

Please provide:
1. Prioritization order (which assignments to do first)
2. Estimated total workload (hours)
3. Daily schedule recommendations
4. Risk assessment (which assignments are at risk)
5. General study/work strategy

Format as JSON with keys: prioritization, total_hours, daily_schedule, risks, strategy"""
        
        try:
            response = self._call_ai(prompt)
            return self._parse_ai_response(response)
        except Exception as e:
            print(f"  AI analysis error: {e}")
            return {"prioritization": None, "workload": None, "recommendations": None}
    
    def answer_question(self, question: str, assignments: List[Dict]) -> str:
        if not self.enabled:
            return "AI is not enabled. Please configure AI in config.json to use this feature."
        
        today = datetime.now()
        today_str = today.strftime('%d/%m/%Y')
        tomorrow = today + timedelta(days=1)
        tomorrow_str = tomorrow.strftime('%d/%m/%Y')
        
        assignment_context = "\n".join([
            f"- {a.get('name')} ({a.get('course')}): Due {a.get('due_date', 'N/A')}, "
            f"{a.get('days_remaining', '?')} days remaining, Status: {a.get('status', 'Unknown')}"
            for a in assignments[:15]
        ])
        
        prompt = f"""You are a helpful assistant helping a student manage their assignments. 
IMPORTANT: Today's date is {today_str} (DD/MM/YYYY format). Tomorrow is {tomorrow_str}.

Answer their question based on the following assignment information:

Assignments:
{assignment_context}

User Question: {question}

Provide a helpful, clear, and concise answer. If the question is about specific assignments, refer to them by name. 
When answering questions about dates like "tomorrow" or "today", use the actual dates provided above."""
        
        try:
            response = self._call_ai(prompt)
            return response
        except Exception as e:
            return f"Error getting AI response: {e}"
    
    def _call_ai(self, prompt: str) -> str:
        if self.provider == "openai" and OPENAI_AVAILABLE:
            if self.base_url:
                response = requests.post(
                    f"{self.base_url}/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.7
                    },
                    timeout=30
                )
                return response.json()["choices"][0]["message"]["content"]
            else:
                response = openai.ChatCompletion.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.7
                )
                return response.choices[0].message.content
        
        elif self.provider == "anthropic" and ANTHROPIC_AVAILABLE:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=1000,
                messages=[{"role": "user", "content": prompt}]
            )
            return message.content[0].text
        
        elif self.provider == "ollama":
            url = f"{self.base_url or 'http://localhost:11434'}/api/generate"
            response = requests.post(
                url,
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=60
            )
            return response.json().get("response", "")
        
        else:
            raise Exception(f"AI provider {self.provider} not available or not configured")
    
    def _parse_ai_response(self, response: str) -> Dict:
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        return {"raw_response": response}


class LMSAgent:
    def __init__(self, username: str, password: str, headless: bool = True, excluded_courses: List[str] = None, ai_assistant: AIAssistant = None):
        self.username = username
        self.password = password
        self.base_url = "https://lms.vit.ac.in"
        self.driver = None
        self.assignments = []
        self.events = []
        self.excluded_courses = excluded_courses or []
        self.ai_assistant = ai_assistant
        self.setup_driver(headless)
    
    def setup_driver(self, headless: bool):
        chrome_options = Options()
        if headless:
            chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            if USE_WEBDRIVER_MANAGER:
                service = Service(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            else:
                self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.maximize_window()
        except Exception as e:
            print(f"Error setting up Chrome driver: {e}")
            print("Make sure ChromeDriver is installed and in PATH")
            print("Or install webdriver-manager: pip install webdriver-manager")
            raise
    
    def login(self) -> bool:
        try:
            print("Navigating to VIT LMS...")
            self.driver.get(self.base_url)
            time.sleep(2)
            
            wait = WebDriverWait(self.driver, 10)
            
            try:
                username_field = wait.until(EC.presence_of_element_located((By.ID, "username")))
                username_field.clear()
                username_field.send_keys(self.username)
                print("Username entered")
            except TimeoutException:
                username_field = self.driver.find_element(By.NAME, "username")
                username_field.clear()
                username_field.send_keys(self.username)
                print("Username entered (alternative selector)")
            
            try:
                password_field = self.driver.find_element(By.ID, "password")
            except NoSuchElementException:
                password_field = self.driver.find_element(By.NAME, "password")
            
            password_field.clear()
            password_field.send_keys(self.password)
            print("Password entered")
            
            try:
                login_button = self.driver.find_element(By.ID, "loginbtn")
            except NoSuchElementException:
                try:
                    login_button = self.driver.find_element(By.XPATH, "//button[contains(text(), 'Login')]")
                except NoSuchElementException:
                    login_button = self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
            
            login_button.click()
            print("Login button clicked")
            time.sleep(5)
            
            current_url = self.driver.current_url
            if "login" not in current_url.lower():
                print("✓ Login successful!")
                return True
            else:
                print("✗ Login failed - still on login page")
                return False
                
        except Exception as e:
            print(f"✗ Error during login: {e}")
            return False
    
    def find_courses(self) -> List[Dict]:
        courses = []
        try:
            dashboard_url = f"{self.base_url}/my"
            print(f"Navigating to dashboard: {dashboard_url}")
            self.driver.get(dashboard_url)
            time.sleep(4)
            
            course_selectors = [
                "//a[contains(@href, '/course/view.php')]",
                "//a[contains(@href, 'course/view')]"
            ]
            
            course_links = []
            for selector in course_selectors:
                try:
                    links = self.driver.find_elements(By.XPATH, selector)
                    if links:
                        course_links = links
                        break
                except:
                    continue
            
            if not course_links:
                all_links = self.driver.find_elements(By.TAG_NAME, "a")
                course_links = [link for link in all_links 
                              if link.get_attribute('href') and 'course/view' in link.get_attribute('href')]
            
            print(f"Found {len(course_links)} courses")
            
            for idx, course_link in enumerate(course_links):
                try:
                    course_url = course_link.get_attribute('href')
                    if not course_url or 'course/view' not in course_url:
                        continue
                    
                    course_name = course_link.text.strip()
                    if not course_name or len(course_name) < 2:
                        course_name = (course_link.get_attribute('title') or 
                                     course_link.get_attribute('aria-label') or 
                                     f"Course {idx+1}")
                    
                    if self._should_exclude_course(course_name):
                        continue
                    
                    courses.append({
                        'name': course_name,
                        'url': course_url
                    })
                except:
                    continue
            
        except Exception as e:
            print(f"Error finding courses: {e}")
        
        return courses
    
    def find_assignments(self) -> List[Dict]:
        assignments = []
        seen_urls = set()
        
        try:
            print("\nSearching for assignments...")
            courses = self.find_courses()
            
            for idx, course in enumerate(courses):
                try:
                    print(f"\n[{idx+1}/{len(courses)}] Checking course: {course['name']}")
                    
                    self.driver.execute_script(f"window.open('{course['url']}', '_blank');")
                    self.driver.switch_to.window(self.driver.window_handles[-1])
                    time.sleep(3)
                    
                    course_assignments = self._extract_assignments_from_course(course['name'])
                    
                    for assignment in course_assignments:
                        url = assignment.get('url', '')
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            assignments.append(assignment)
                    
                    self.driver.close()
                    if len(self.driver.window_handles) > 0:
                        self.driver.switch_to.window(self.driver.window_handles[0])
                    time.sleep(1)
                    
                except Exception as e:
                    print(f"  Error checking course: {e}")
                    if len(self.driver.window_handles) > 1:
                        self.driver.close()
                        if len(self.driver.window_handles) > 0:
                            self.driver.switch_to.window(self.driver.window_handles[0])
                    continue
            
            try:
                print("\nTrying direct assignment index page...")
                assignment_page_url = f"{self.base_url}/mod/assign/index.php"
                self.driver.get(assignment_page_url)
                time.sleep(3)
                page_assignments = self._extract_assignments_from_page()
                for assignment in page_assignments:
                    url = assignment.get('url', '')
                    if url and url not in seen_urls:
                        seen_urls.add(url)
                        assignments.append(assignment)
            except Exception as e:
                print(f"Could not access direct assignment page: {e}")
            
            print(f"\nGetting detailed information for {len(assignments)} assignments...")
            detailed_assignments = []
            
            for i, assignment in enumerate(assignments):
                if assignment.get('url'):
                    print(f"  [{i+1}/{len(assignments)}] Fetching details: {assignment.get('name', 'Unknown')[:50]}")
                    assignment = self.get_assignment_details(assignment)
                    
                    if self.ai_assistant and self.ai_assistant.enabled:
                        print(f"      🤖 AI analyzing assignment...")
                        ai_analysis = self.ai_assistant.analyze_assignment(assignment)
                        assignment['ai_analysis'] = ai_analysis
                    
                    detailed_assignments.append(assignment)
                    time.sleep(1)
            
            filtered_assignments = self._filter_assignments(detailed_assignments)
            
            filtered_out = len(detailed_assignments) - len(filtered_assignments)
            completed_count = sum(1 for a in detailed_assignments if a.get('status') == 'Submitted')
            
            self.assignments = filtered_assignments
            print(f"\n{'='*60}")
            print(f"Assignment Summary:")
            print(f"  Total found: {len(detailed_assignments)}")
            print(f"  Completed/Submitted: {completed_count}")
            print(f"  Filtered out (old): {filtered_out - completed_count}")
            print(f"  Active assignments: {len(filtered_assignments)}")
            print(f"{'='*60}")
            return filtered_assignments
            
        except Exception as e:
            print(f"Error finding assignments: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def find_calendar_events(self) -> List[Dict]:
        events = []
        try:
            print("\nSearching for calendar events...")
            
            calendar_urls = [
                f"{self.base_url}/calendar/view.php",
                f"{self.base_url}/calendar",
                f"{self.base_url}/my"
            ]
            
            for url in calendar_urls:
                try:
                    self.driver.get(url)
                    time.sleep(3)
                    
                    event_selectors = [
                        "//a[contains(@href, 'calendar')]",
                        "//div[contains(@class, 'event')]",
                        "//li[contains(@class, 'event')]",
                        "//*[contains(@class, 'calendar')]//a"
                    ]
                    
                    for selector in event_selectors:
                        try:
                            elements = self.driver.find_elements(By.XPATH, selector)
                            for elem in elements:
                                try:
                                    event_text = elem.text.strip()
                                    if event_text and len(event_text) > 3:
                                        event_url = elem.get_attribute('href')
                                        events.append({
                                            'name': event_text,
                                            'url': event_url,
                                            'type': 'calendar'
                                        })
                                except:
                                    continue
                        except:
                            continue
                    
                    if events:
                        break
                except:
                    continue
            
        except Exception as e:
            print(f"Error finding calendar events: {e}")
        
        return events
    
    def find_timeline_events(self) -> List[Dict]:
        events = []
        try:
            print("\nSearching for timeline events...")
            
            timeline_urls = [
                f"{self.base_url}/my",
                f"{self.base_url}/calendar/view.php?view=upcoming"
            ]
            
            for url in timeline_urls:
                try:
                    self.driver.get(url)
                    time.sleep(3)
                    
                    timeline_selectors = [
                        "//div[contains(@class, 'timeline')]//a",
                        "//div[contains(@class, 'upcoming')]//a",
                        "//*[contains(text(), 'Upcoming')]/following::*//a",
                        "//*[contains(@data-region, 'timeline')]//a"
                    ]
                    
                    for selector in timeline_selectors:
                        try:
                            elements = self.driver.find_elements(By.XPATH, selector)
                            for elem in elements:
                                try:
                                    event_text = elem.text.strip()
                                    if event_text and len(event_text) > 3:
                                        event_url = elem.get_attribute('href')
                                        events.append({
                                            'name': event_text,
                                            'url': event_url,
                                            'type': 'timeline'
                                        })
                                except:
                                    continue
                        except:
                            continue
                    
                    if events:
                        break
                except:
                    continue
            
        except Exception as e:
            print(f"Error finding timeline events: {e}")
        
        return events
    
    def find_upcoming_events(self) -> List[Dict]:
        events = []
        try:
            print("\nSearching for upcoming events...")
            
            upcoming_urls = [
                f"{self.base_url}/my",
                f"{self.base_url}/calendar/view.php?view=upcoming",
                f"{self.base_url}/blocks/myoverview/view.php"
            ]
            
            for url in upcoming_urls:
                try:
                    self.driver.get(url)
                    time.sleep(3)
                    
                    upcoming_selectors = [
                        "//*[contains(text(), 'Upcoming')]/following::*//a",
                        "//div[contains(@class, 'upcoming')]//a",
                        "//*[contains(@data-region, 'upcoming')]//a",
                        "//h3[contains(text(), 'Upcoming')]/following::*//a"
                    ]
                    
                    for selector in upcoming_selectors:
                        try:
                            elements = self.driver.find_elements(By.XPATH, selector)
                            for elem in elements:
                                try:
                                    event_text = elem.text.strip()
                                    if event_text and len(event_text) > 3:
                                        event_url = elem.get_attribute('href')
                                        events.append({
                                            'name': event_text,
                                            'url': event_url,
                                            'type': 'upcoming'
                                        })
                                except:
                                    continue
                        except:
                            continue
                    
                    if events:
                        break
                except:
                    continue
            
        except Exception as e:
            print(f"Error finding upcoming events: {e}")
        
        return events
    
    def _should_exclude_course(self, course_name: str) -> bool:
        if not self.excluded_courses:
            return False
        
        course_name_lower = course_name.lower()
        for excluded_pattern in self.excluded_courses:
            excluded_lower = excluded_pattern.lower()
            if excluded_lower in course_name_lower or course_name_lower in excluded_lower:
                return True
        
        return False
    
    def _extract_assignments_from_course(self, course_name: str) -> List[Dict]:
        assignments = []
        
        try:
            assignment_selectors = [
                "//a[contains(@href, '/mod/assign/view.php')]",
                "//a[contains(@href, 'assign')]",
                "//a[contains(@href, 'assignment')]",
                "//li[contains(@class, 'assign')]//a",
                "//div[contains(@class, 'assign')]//a"
            ]
            
            assignment_elements = []
            for selector in assignment_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if elements:
                        assignment_elements.extend(elements)
                except:
                    continue
            
            seen_urls = set()
            unique_elements = []
            for elem in assignment_elements:
                try:
                    url = elem.get_attribute('href')
                    if url and url not in seen_urls and '/mod/assign/' in url:
                        seen_urls.add(url)
                        unique_elements.append(elem)
                except:
                    continue
            
            print(f"    Found {len(unique_elements)} assignment link(s)")
            
            for elem in unique_elements:
                try:
                    assignment_name = elem.text.strip()
                    if not assignment_name:
                        assignment_name = (elem.get_attribute('title') or 
                                         elem.get_attribute('aria-label') or 
                                         'Unnamed Assignment')
                    
                    assignment_url = elem.get_attribute('href')
                    if not assignment_url:
                        continue
                    
                    assignment = {
                        'course': course_name,
                        'name': assignment_name,
                        'url': assignment_url,
                        'due_date': None,
                        'status': 'Unknown'
                    }
                    assignments.append(assignment)
                    
                except Exception as e:
                    continue
            
        except Exception as e:
            print(f"    Error extracting assignments from course: {e}")
        
        return assignments
    
    def _extract_assignments_from_page(self) -> List[Dict]:
        assignments = []
        
        try:
            assignment_rows = self.driver.find_elements(
                By.XPATH,
                "//tr[contains(@class, 'assignment')] | //div[contains(@class, 'assignment')] | //li[contains(@class, 'assignment')]"
            )
            
            for row in assignment_rows:
                try:
                    assignment_name = row.text.strip()
                    if not assignment_name or len(assignment_name) < 5:
                        continue
                    
                    try:
                        link = row.find_element(By.TAG_NAME, "a")
                        assignment_url = link.get_attribute('href')
                    except:
                        assignment_url = None
                    
                    assignment = {
                        'course': 'Unknown',
                        'name': assignment_name[:100],
                        'url': assignment_url,
                        'due_date': None,
                        'status': 'Unknown'
                    }
                    assignments.append(assignment)
                except:
                    continue
                    
        except Exception as e:
            print(f"Error extracting assignments from page: {e}")
        
        return assignments
    
    def _parse_due_date(self, text: str) -> Optional[str]:
        if not text:
            return None
        
        date_patterns = [
            (r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', '%d/%m/%Y'),
            (r'(\d{1,2})[/-](\d{1,2})[/-](\d{2})\b', '%d/%m/%y'),
            (r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})', '%Y-%m-%d'),
            (r'(\d{1,2})\s+(\w+)\s+(\d{4})', '%d %B %Y'),
            (r'(\d{1,2})\s+(\w{3})\s+(\d{4})', '%d %b %Y'),
            (r'(\w+)\s+(\d{1,2}),\s+(\d{4})', '%B %d, %Y'),
        ]
        
        for pattern, date_format in date_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    date_str = match.group(0)
                    parsed_date = datetime.strptime(date_str, date_format)
                    return parsed_date.strftime('%d/%m/%Y')
                except ValueError:
                    continue
        
        keyword_patterns = [
            r'(?:Due|Deadline|Closes|Submit by)[:\s]+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'(?:Due|Deadline|Closes|Submit by)[:\s]+(\d{1,2}\s+\w+\s+\d{4})',
        ]
        
        for pattern in keyword_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1)
                for p, fmt in date_patterns:
                    try:
                        parsed_date = datetime.strptime(date_str, fmt)
                        return parsed_date.strftime('%d/%m/%Y')
                    except:
                        continue
                return date_str
        
        return None
    
    def _parse_date_to_datetime(self, date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        
        date_formats = [
            '%d/%m/%Y',
            '%d-%m-%Y',
            '%Y-%m-%d',
            '%d/%m/%y',
            '%d %B %Y',
            '%d %b %Y',
            '%B %d, %Y',
            '%Y/%m/%d'
        ]
        
        for fmt in date_formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        
        return None
    
    def _calculate_days_remaining(self, due_date_str: str) -> Optional[int]:
        if not due_date_str:
            return None
        
        due_date = self._parse_date_to_datetime(due_date_str)
        if not due_date:
            return None
        
        today = datetime.now()
        days_left = (due_date - today).days
        
        return days_left
    
    def _filter_assignments(self, assignments: List[Dict]) -> List[Dict]:
        today = datetime.now()
        ten_days_ago = today - timedelta(days=10)
        
        filtered = []
        
        for assignment in assignments:
            status = assignment.get('status', 'Unknown')
            if status == 'Submitted':
                continue
            
            due_date_str = assignment.get('due_date')
            if due_date_str:
                due_date = self._parse_date_to_datetime(due_date_str)
                if due_date:
                    days_remaining = (due_date - today).days
                    assignment['days_remaining'] = days_remaining
                    
                    if due_date < (today - timedelta(days=90)):
                        continue
                else:
                    assignment['days_remaining'] = None
            else:
                available_from = assignment.get('available_from')
                if available_from:
                    available_date = self._parse_date_to_datetime(available_from)
                    if available_date and available_date < ten_days_ago:
                        continue
                assignment['days_remaining'] = None
            
            filtered.append(assignment)
        
        return filtered
    
    def get_assignment_details(self, assignment: Dict) -> Dict:
        if not assignment.get('url'):
            return assignment
        
        try:
            self.driver.get(assignment['url'])
            time.sleep(2)
            
            try:
                description_selectors = [
                    "//div[contains(@class, 'no-overflow')]",
                    "//div[contains(@class, 'description')]",
                    "//div[@id='intro']"
                ]
                for selector in description_selectors:
                    try:
                        desc_elem = self.driver.find_element(By.XPATH, selector)
                        description = desc_elem.text.strip()
                        if description:
                            assignment['description'] = description[:500]
                            break
                    except:
                        continue
            except:
                pass
            
            due_date = None
            
            due_date_selectors = [
                "//*[contains(text(), 'Due date') or contains(text(), 'Due Date')]",
                "//*[contains(text(), 'Deadline')]",
                "//*[contains(text(), 'Submission deadline')]",
                "//*[contains(text(), 'Closes')]",
                "//dt[contains(text(), 'Due')]",
                "//dt[contains(text(), 'Deadline')]"
            ]
            
            for selector in due_date_selectors:
                try:
                    due_elem = self.driver.find_elements(By.XPATH, selector)
                    for elem in due_elem:
                        try:
                            parent = elem.find_element(By.XPATH, "./..")
                            text = parent.text
                            due_date = self._parse_due_date(text)
                            if due_date:
                                break
                            
                            try:
                                sibling = elem.find_element(By.XPATH, "./following-sibling::*")
                                text = sibling.text
                                due_date = self._parse_due_date(text)
                                if due_date:
                                    break
                            except:
                                pass
                            
                            try:
                                next_td = elem.find_element(By.XPATH, "./following-sibling::td")
                                text = next_td.text
                                due_date = self._parse_due_date(text)
                                if due_date:
                                    break
                            except:
                                pass
                        except:
                            continue
                    if due_date:
                        break
                except:
                    continue
            
            if not due_date:
                try:
                    page_text = self.driver.find_element(By.TAG_NAME, "body").text
                    due_date = self._parse_due_date(page_text)
                except:
                    pass
            
            if not due_date:
                try:
                    time_elems = self.driver.find_elements(By.TAG_NAME, "time")
                    for time_elem in time_elems:
                        datetime_attr = time_elem.get_attribute('datetime')
                        if datetime_attr:
                            iso_date = datetime_attr.split('T')[0]
                            parsed = self._parse_date_to_datetime(iso_date)
                            if parsed:
                                due_date = parsed.strftime('%d/%m/%Y')
                            else:
                                due_date = iso_date
                            break
                except:
                    pass
            
            if due_date:
                assignment['due_date'] = due_date
                days = self._calculate_days_remaining(due_date)
                if days is not None:
                    assignment['days_remaining'] = days
            
            assignment['status'] = self._check_submission_status()
            
            try:
                available_from = self._get_available_from_date()
                if available_from:
                    assignment['available_from'] = available_from
            except:
                pass
            
        except Exception as e:
            print(f"      Error getting details: {e}")
        
        return assignment
    
    def _check_submission_status(self) -> str:
        try:
            submitted_indicators = [
                "//*[contains(text(), 'Submitted') and contains(text(), 'on')]",
                "//*[contains(text(), 'Submission status: Submitted')]",
                "//*[contains(text(), 'Status: Submitted')]",
                "//div[contains(@class, 'submissionstatussubmitted')]",
                "//span[contains(@class, 'badge-success')]",
                "//*[contains(text(), 'You have submitted')]",
                "//*[contains(text(), 'Graded')]"
            ]
            
            for selector in submitted_indicators:
                try:
                    if self.driver.find_elements(By.XPATH, selector):
                        return 'Submitted'
                except:
                    continue
            
            submit_selectors = [
                "//button[contains(text(), 'Submit')]",
                "//a[contains(text(), 'Submit')]",
                "//input[@value='Submit']",
                "//button[contains(text(), 'Add submission')]",
                "//a[contains(text(), 'Add submission')]"
            ]
            
            for selector in submit_selectors:
                try:
                    submit_elem = self.driver.find_element(By.XPATH, selector)
                    if submit_elem.is_displayed() and submit_elem.is_enabled():
                        return 'Not Submitted'
                except:
                    continue
            
            return 'Unknown'
        except:
            return 'Unknown'
    
    def _get_available_from_date(self) -> Optional[str]:
        try:
            available_selectors = [
                "//*[contains(text(), 'Available from')]",
                "//*[contains(text(), 'Opens')]",
                "//*[contains(text(), 'Start date')]",
                "//dt[contains(text(), 'Available')]"
            ]
            
            for selector in available_selectors:
                try:
                    elem = self.driver.find_elements(By.XPATH, selector)
                    for e in elem:
                        try:
                            parent = e.find_element(By.XPATH, "./..")
                            text = parent.text
                            date = self._parse_due_date(text)
                            if date:
                                return date
                            
                            try:
                                sibling = e.find_element(By.XPATH, "./following-sibling::*")
                                text = sibling.text
                                date = self._parse_due_date(text)
                                if date:
                                    return date
                            except:
                                pass
                        except:
                            continue
                except:
                    continue
        except:
            pass
        
        return None
    
    def check_deadlines(self) -> List[Dict]:
        upcoming = list(self.assignments)
        upcoming.sort(key=lambda x: (
            x.get('days_remaining') is None,
            x.get('days_remaining', 999) if x.get('days_remaining') is not None else 999
        ))
        return upcoming
    
    def display_assignments(self):
        if not self.assignments:
            print("\n✗ No active assignments found")
            print("   (All assignments are either completed or older than 10 days)")
            return
        
        print(f"\n{'='*60}")
        print(f"Active Assignments: {len(self.assignments)}")
        print(f"(Filtered: Only showing incomplete assignments from last 10 days)")
        print(f"{'='*60}\n")
        
        for i, assignment in enumerate(self.assignments, 1):
            print(f"{i}. {assignment.get('name', 'Unknown')}")
            print(f"   Course: {assignment.get('course', 'Unknown')}")
            if assignment.get('due_date'):
                print(f"   Due Date: {assignment.get('due_date')}")
                if assignment.get('days_remaining') is not None:
                    days = assignment['days_remaining']
                    if days < 0:
                        print(f"   ⚠️  OVERDUE by {abs(days)} day(s)!")
                    elif days == 0:
                        print(f"   ⚠️  DUE TODAY!")
                    elif days < 7:
                        print(f"   ⚠️  Due in {days} day(s) - URGENT!")
                    else:
                        print(f"   Due in {days} day(s)")
                else:
                    print(f"   (Date format not recognized)")
            else:
                print(f"   Due Date: Not specified")
            print(f"   Status: {assignment.get('status', 'Unknown')}")
            
            ai_analysis = assignment.get('ai_analysis', {})
            if ai_analysis and ai_analysis.get('summary'):
                print(f"   🤖 AI Summary: {ai_analysis.get('summary', '')[:100]}")
                if ai_analysis.get('estimated_time_hours'):
                    print(f"   ⏱️  Estimated Time: {ai_analysis.get('estimated_time_hours')} hours")
                if ai_analysis.get('priority'):
                    print(f"   📊 Priority: {ai_analysis.get('priority')}")
            
            if assignment.get('url'):
                print(f"   URL: {assignment.get('url')}")
            print()
    
    def display_deadlines(self):
        upcoming = self.check_deadlines()
        
        if not upcoming:
            print("\n✓ No upcoming deadlines found (or no dates available)")
            return
        
        print(f"\n{'='*60}")
        print(f"⚠️  DEADLINE ALERTS - {len(upcoming)} Assignment(s)")
        print(f"{'='*60}\n")
        
        urgent = [a for a in upcoming if a.get('days_remaining') is not None and a.get('days_remaining', 999) < 7]
        overdue = [a for a in upcoming if a.get('days_remaining') is not None and a.get('days_remaining', 0) < 0]
        
        if overdue:
            print("🚨 OVERDUE ASSIGNMENTS:\n")
            for assignment in overdue:
                days = assignment.get('days_remaining', 0)
                print(f"  • {assignment.get('name', 'Unknown')}")
                print(f"    Course: {assignment.get('course', 'Unknown')}")
                print(f"    ⚠️  OVERDUE by {abs(days)} day(s)!")
                if assignment.get('due_date'):
                    print(f"    Due Date: {assignment.get('due_date')}")
                if assignment.get('url'):
                    print(f"    Link: {assignment.get('url')}")
                print()
        
        if urgent:
            print("🚨 URGENT DEADLINES (< 7 days):\n")
            for assignment in urgent:
                days = assignment.get('days_remaining', '?')
                print(f"  • {assignment.get('name', 'Unknown')}")
                print(f"    Course: {assignment.get('course', 'Unknown')}")
                print(f"    Due in: {days} day(s)")
                if assignment.get('due_date'):
                    print(f"    Due Date: {assignment.get('due_date')}")
                if assignment.get('url'):
                    print(f"    Link: {assignment.get('url')}")
                print()
    
    def display_events(self):
        if not self.events:
            print("\n✓ No calendar/timeline events found")
            return
        
        print(f"\n{'='*60}")
        print(f"📅 Events Found: {len(self.events)}")
        print(f"{'='*60}\n")
        
        for event in self.events:
            print(f"• {event.get('name', 'Unknown')}")
            print(f"  Type: {event.get('type', 'Unknown')}")
            if event.get('url'):
                print(f"  URL: {event.get('url')}")
            print()
    
    def open_assignments_in_browser(self, urgent_only: bool = True):
        assignments_to_open = []
        
        if urgent_only:
            upcoming = self.check_deadlines()
            assignments_to_open = [a for a in upcoming if a.get('days_remaining', 999) < 7]
        else:
            assignments_to_open = [a for a in self.assignments if a.get('url')]
        
        if not assignments_to_open:
            print("\nNo assignments to open")
            return
        
        print(f"\nOpening {len(assignments_to_open)} assignment(s) in browser...")
        for assignment in assignments_to_open:
            url = assignment.get('url')
            if url:
                try:
                    self.driver.execute_script(f"window.open('{url}', '_blank');")
                    time.sleep(1)
                    print(f"  ✓ Opened: {assignment.get('name', 'Unknown')}")
                except Exception as e:
                    print(f"  ✗ Failed to open {assignment.get('name', 'Unknown')}: {e}")
    
    def save_assignments_to_file(self, filename: str = "assignments.json"):
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.assignments, f, indent=2, ensure_ascii=False)
            print(f"\n✓ Assignments saved to {filename}")
        except Exception as e:
            print(f"✗ Error saving assignments: {e}")
    
    def close(self):
        if self.driver:
            self.driver.quit()
            print("\nBrowser closed")


def main():
    print("="*60)
    print("VIT LMS Assignment Agent")
    print("="*60)
    
    config_file = "config.json"
    excluded_courses = []
    ai_config = {}
    
    if os.path.exists(config_file):
        with open(config_file, 'r') as f:
            config = json.load(f)
            username = config.get('username')
            password = config.get('password')
            headless = config.get('headless', True)
            excluded_courses = config.get('excluded_courses', [])
            ai_config = config.get('ai', {})
    else:
        print("\nConfig file not found. Please enter credentials:")
        username = input("Username: ").strip()
        password = input("Password: ").strip()
        headless = input("Run in headless mode? (Y/n): ").strip().lower() != 'n'
        exclude_input = input("Enter courses to exclude (comma-separated, or press Enter for none): ").strip()
        if exclude_input:
            excluded_courses = [c.strip() for c in exclude_input.split(',')]
        
        use_ai = input("Enable AI analysis? (y/n): ").strip().lower() == 'y'
        if use_ai:
            ai_provider = input("AI Provider (openai/anthropic/ollama/none): ").strip().lower() or "none"
            ai_key = input("API Key (or press Enter to skip): ").strip()
            ai_config = {"provider": ai_provider, "api_key": ai_key if ai_key else None}
    
    if not username or not password:
        print("✗ Username and password are required!")
        return
    
    ai_assistant = None
    if ai_config.get('provider') and ai_config.get('provider') != 'none':
        ai_assistant = AIAssistant(
            api_key=ai_config.get('api_key') or os.getenv('OPENAI_API_KEY') or os.getenv('ANTHROPIC_API_KEY'),
            provider=ai_config.get('provider', 'openai'),
            model=ai_config.get('model'),
            base_url=ai_config.get('base_url')
        )
        if ai_assistant.enabled:
            print(f"\n🤖 AI Assistant enabled: {ai_config.get('provider')} ({ai_assistant.model})")
        else:
            print(f"\n⚠️  AI Assistant configured but API key not found. Continuing without AI...")
    
    agent = LMSAgent(username, password, headless=headless, excluded_courses=excluded_courses, ai_assistant=ai_assistant)
    
    if excluded_courses:
        print(f"\n📋 Excluding {len(excluded_courses)} course(s): {', '.join(excluded_courses)}")
    
    try:
        if not agent.login():
            print("✗ Failed to login. Please check your credentials.")
            return
        
        assignments = agent.find_assignments()
        
        calendar_events = agent.find_calendar_events()
        timeline_events = agent.find_timeline_events()
        upcoming_events = agent.find_upcoming_events()
        
        agent.events = calendar_events + timeline_events + upcoming_events
        
        if assignments:
            agent.display_assignments()
            agent.display_deadlines()
            
            if agent.events:
                agent.display_events()
            
            if agent.ai_assistant and agent.ai_assistant.enabled:
                print(f"\n{'='*60}")
                print("🤖 AI Overall Analysis")
                print(f"{'='*60}")
                try:
                    overall_analysis = agent.ai_assistant.analyze_all_assignments(assignments)
                    if overall_analysis.get('prioritization'):
                        print("\n📋 Prioritization Order:")
                        print(overall_analysis.get('prioritization', 'N/A'))
                    if overall_analysis.get('total_hours'):
                        print(f"\n⏱️  Total Estimated Workload: {overall_analysis.get('total_hours')} hours")
                    if overall_analysis.get('strategy'):
                        print(f"\n💡 Strategy: {overall_analysis.get('strategy', 'N/A')}")
                except Exception as e:
                    print(f"  AI analysis error: {e}")
            
            agent.save_assignments_to_file()
            
            open_assignments = input("\nWould you like to open urgent assignments in browser? (y/n): ").strip().lower()
            if open_assignments == 'y':
                agent.open_assignments_in_browser(urgent_only=True)
            
            if agent.ai_assistant and agent.ai_assistant.enabled:
                print(f"\n{'='*60}")
                print("💬 Interactive Q&A - Ask me anything about your assignments!")
                print("Type 'exit' or 'quit' to stop asking questions")
                print(f"{'='*60}\n")
                
                while True:
                    question = input("Your question: ").strip()
                    if not question or question.lower() in ['exit', 'quit', 'q']:
                        print("Exiting Q&A mode...\n")
                        break
                    
                    print("\n🤖 AI: ", end="", flush=True)
                    try:
                        answer = agent.ai_assistant.answer_question(question, assignments)
                        print(answer)
                    except Exception as e:
                        print(f"Error: {e}")
                    print()
        else:
            print("\n✗ No assignments found. The LMS structure might be different.")
            print("You may need to manually navigate to assignments after login.")
            print("\nBrowser will stay open for manual navigation...")
        
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    except Exception as e:
        print(f"\n✗ Error: {e}")
    finally:
        input("\nPress Enter to close the browser...")
        agent.close()


if __name__ == "__main__":
    main()
