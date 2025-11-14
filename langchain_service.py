"""
LangChain-backed Query Service
Uses LangChain with ChatGoogleGenerativeAI to parse natural language queries
and retrieve relevant student data from student-data.json
"""

import json
import os
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()


class AdminAuthService:
    """Service for admin authentication and role-based access control"""
    
    def __init__(self):
        self.admins: List[Dict[str, Any]] = []
        self.load_admins()
    
    def load_admins(self) -> List[Dict[str, Any]]:
        """Load admin credentials from admins.json"""
        try:
            with open('admins.json', 'r') as f:
                self.admins = json.load(f)
            return self.admins
        except FileNotFoundError:
            print("ERROR: admins.json not found")
            return []
        except json.JSONDecodeError:
            print("ERROR: Failed to parse admins.json")
            return []
    
    def authenticate(self, username: str, password: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Authenticate admin user
        Returns: (is_authenticated, admin_data)
        """
        for admin in self.admins:
            if admin['username'] == username and admin['password'] == password:
                # Return admin data WITHOUT password
                admin_safe = {k: v for k, v in admin.items() if k != 'password'}
                return True, admin_safe
        return False, None
    
    def get_admin_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get admin data by username (without password)"""
        for admin in self.admins:
            if admin['username'] == username:
                return {k: v for k, v in admin.items() if k != 'password'}
        return None
    
    def verify_scope_access(self, admin_scope: Dict[str, Any], requested_scope: Dict[str, Any]) -> bool:
        """
        Verify that admin cannot access data outside their scope
        Returns True only if requested_scope is within or equal to admin_scope
        """
        # Admin can only access data that matches their full scope
        for key, value in admin_scope.items():
            if key in requested_scope and requested_scope[key] != value:
                return False
        return True


class LangChainQueryService:
    """Service for parsing natural language queries into structured filters using LangChain"""
    
    def __init__(self):
        api_key = os.getenv('GEMINI_API_KEY') or os.getenv('API_KEY') or ''
        if not api_key:
            print("WARNING: GEMINI_API_KEY/API_KEY not set. Model calls may fail without a key.")
        
        self.model = ChatGoogleGenerativeAI(
            model='gemini-2.5-flash',
            temperature=0,
            api_key=api_key if api_key else None
        )
        self.student_data: List[Dict[str, Any]] = []
    
    def load_student_data(self) -> List[Dict[str, Any]]:
        """Load student data from student-data.json"""
        try:
            with open('student-data.json', 'r') as f:
                self.student_data = json.load(f)
            return self.student_data
        except FileNotFoundError:
            print("ERROR: student-data.json not found")
            return []
        except json.JSONDecodeError:
            print("ERROR: Failed to parse student-data.json")
            return []
    
    def ensure_student_data(self):
        """Load student data if not already loaded"""
        if not self.student_data:
            self.load_student_data()
    
    def get_data_context_summary(self) -> str:
        """Extract available data context for LLM"""
        grades = sorted(set(s.get('grade') for s in self.student_data if s.get('grade')))
        classes = sorted(set(s.get('class') for s in self.student_data if s.get('class')))
        regions = sorted(set(s.get('region') for s in self.student_data if s.get('region')))
        
        return f"""Available Data Context:
- Grades: {', '.join(map(str, grades)) if grades else 'none'}
- Classes: {', '.join(map(str, classes)) if classes else 'none'}
- Regions: {', '.join(regions) if regions else 'none'}
- Submission Status: submitted, pending
- Performance metrics available
- Upcoming quiz dates available"""
    
    def parse_query(self, query: str, admin_scope: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Parse natural language query into structured QueryFilters using LangChain
        
        Args:
            query: Natural language question
            admin_scope: Admin's access scope (grade, region, class)
        
        Returns:
            Dictionary of parsed filters
        """
        self.ensure_student_data()
        
        admin_scope = admin_scope or {}
        admin_scope_json = json.dumps(admin_scope)
        data_context = self.get_data_context_summary()
        
        # Build the complete prompt WITHOUT using PromptTemplate to avoid brace parsing issues
        system_message = (
            "You are an assistant that converts a user question into a JSON object of filters.\n\n"
            "Rules:\n"
            "- Return ONLY a valid JSON object (no markdown, no explanations).\n"
            "- DO NOT include the admin scope in the response; the system will merge it.\n"
            "- If the question requests data outside the admin's scope, return empty object.\n\n"
            "Allowed keys: grade, class, region, submissionStatus, performanceTrend, quizSchedule\n\n"
            "Valid values:\n"
            "- grade: number (e.g., 8)\n"
            "- class: string (e.g., \"A\")\n"
            "- region: \"North\" | \"South\" | \"East\" | \"West\"\n"
            "- submissionStatus: \"submitted\" | \"pending\"\n"
            "- performanceTrend: \"improving\" | \"stable\" | \"declining\"\n"
            "- quizSchedule: \"this_week\" | \"next_week\"\n\n"
        )
        
        user_message = (
            f"Admin scope: {admin_scope_json}\n\n"
            f"{data_context}\n\n"
            f"User query: {query}\n\n"
            "Return a JSON object with matched filters. If no filters apply, return an empty object."
        )
        
        try:
            # Call model directly without PromptTemplate
            from langchain_core.messages import SystemMessage, HumanMessage
            messages = [
                SystemMessage(content=system_message),
                HumanMessage(content=user_message)
            ]
            result = self.model.invoke(messages)
            raw_output = result.content if hasattr(result, 'content') else str(result)
        except Exception as err:
            print(f"LangChain model error: {err}")
            print(f"Error type: {type(err).__name__}")
            print(f"API Key present: {'Yes' if os.getenv('GEMINI_API_KEY') or os.getenv('API_KEY') else 'No'}")
            raise Exception(f"Failed to parse query via LangChain. Error: {str(err)}")
        
        # Extract JSON from output
        import re
        json_match = re.search(r'\{[\s\S]*\}', raw_output)
        if not json_match:
            print(f"WARNING: No JSON found in model output. Raw output: {raw_output}")
            return {}
        
        try:
            parsed = json.loads(json_match.group(0))
        except json.JSONDecodeError as err:
            print(f"ERROR: Failed to parse JSON from model output: {err}")
            return {}
        
        validated = self.validate_filters(parsed)
        return validated
    
    def validate_filters(self, filters: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and sanitize parsed filters"""
        if not isinstance(filters, dict):
            return {}
        
        validated = {}
        
        # Validate grade
        if 'grade' in filters:
            if isinstance(filters['grade'], (int, float)):
                validated['grade'] = int(filters['grade'])
            elif isinstance(filters['grade'], str) and filters['grade'].isdigit():
                validated['grade'] = int(filters['grade'])
        
        # Validate class
        if 'class' in filters and isinstance(filters['class'], str):
            validated['class'] = filters['class']
        
        # Validate region
        if 'region' in filters and filters['region'] in ['North', 'South', 'East', 'West']:
            validated['region'] = filters['region']
        
        # Validate submissionStatus
        if 'submissionStatus' in filters and filters['submissionStatus'] in ['submitted', 'pending']:
            validated['submissionStatus'] = filters['submissionStatus']
        
        # Validate performanceTrend
        if 'performanceTrend' in filters and filters['performanceTrend'] in ['improving', 'stable', 'declining']:
            validated['performanceTrend'] = filters['performanceTrend']
        
        # Validate quizSchedule
        if 'quizSchedule' in filters and filters['quizSchedule'] in ['this_week', 'next_week']:
            validated['quizSchedule'] = filters['quizSchedule']
        
        return validated
    
    def run_query(self, query: str, admin_scope: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Parse query, apply admin scope, and return matching students
        IMPORTANT: Admin scope acts as a mandatory filter that cannot be bypassed
        
        Args:
            query: Natural language question
            admin_scope: Admin's access scope (grade, region, class) - MANDATORY filter
        
        Returns:
            List of matching student records (filtered by admin scope)
        """
        self.ensure_student_data()

        if not admin_scope:
            print("WARNING: Query executed without admin scope. No data will be returned for security.")
            return []

        parsed_filters = self.parse_query(query, admin_scope)

        # --- Strict region enforcement ---
        import re
        regions = ['North', 'South', 'East', 'West']
        admin_region = admin_scope.get('region')
        found_regions = [r for r in regions if re.search(rf'\\b{r}\\b', query, re.IGNORECASE)]
        # If query requests a region and it does not match admin's region, block
        if found_regions:
            if not admin_region or any(r != admin_region for r in found_regions):
                print(f"SECURITY: Access Denied! Query requests region(s) {found_regions} but admin scope is region={admin_region}")
                return []
        # If parsed_filters contains region and it does not match admin's region, block
        if 'region' in parsed_filters:
            if not admin_region or parsed_filters['region'] != admin_region:
                print(f"SECURITY: Access Denied! Parsed filters request region={parsed_filters['region']} but admin scope is region={admin_region}")
                return []

        # SECURITY CHECK: If parsed filters explicitly request values outside admin scope, block and return empty
        for key, value in parsed_filters.items():
            if key in admin_scope and admin_scope[key] != value:
                print(f"SECURITY: Access Denied! Attempted to access {key}={value} but admin scope is {key}={admin_scope[key]}")
                return []

        effective_filters: Dict[str, Any] = dict(admin_scope)
        for key, value in parsed_filters.items():
            if key not in admin_scope:
                effective_filters[key] = value

        results = self.filter_students(effective_filters)
        return results
    
    def filter_students(self, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Filter students based on criteria"""
        results = []
        
        for student in self.student_data:
            if self.matches_filters(student, filters):
                results.append(student)
        
        return results
    
    def matches_filters(self, student: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        """Check if student matches all filter criteria"""
        if not filters:
            return True
        
        # Check grade
        if 'grade' in filters and student.get('grade') != filters['grade']:
            return False
        
        # Check class
        if 'class' in filters:
            if str(student.get('class', '')).lower() != str(filters['class']).lower():
                return False
        
        # Check region
        if 'region' in filters and student.get('region') != filters['region']:
            return False
        
        # Check submission status
        if 'submissionStatus' in filters and student.get('submissionStatus') != filters['submissionStatus']:
            return False
        
        # Check performance trend
        if 'performanceTrend' in filters:
            if student.get('performanceTrend') != filters['performanceTrend']:
                return False
        
        # Check quiz schedule
        if 'quizSchedule' in filters:
            quiz_date_raw = student.get('nextQuizDate')
            if not quiz_date_raw:
                return False
            
            quiz_date = datetime.fromisoformat(quiz_date_raw.replace('Z', '+00:00'))
            
            if filters['quizSchedule'] == 'this_week':
                if not self.is_date_in_this_week(quiz_date):
                    return False
            elif filters['quizSchedule'] == 'next_week':
                if not self.is_date_in_next_week(quiz_date):
                    return False
        
        return True
    
    @staticmethod
    def start_of_week(d: datetime) -> datetime:
        """Get Monday of the week for given date"""
        return d - timedelta(days=d.weekday())
    
    @staticmethod
    def is_date_in_this_week(d: datetime) -> bool:
        """Check if date is in current week"""
        now = datetime.now()
        start = LangChainQueryService.start_of_week(now)
        end = start + timedelta(days=6)
        return start <= d <= end
    
    @staticmethod
    def is_date_in_next_week(d: datetime) -> bool:
        """Check if date is in next week"""
        now = datetime.now()
        start = LangChainQueryService.start_of_week(now) + timedelta(days=7)
        end = start + timedelta(days=6)
        return start <= d <= end
    
    def explain_query(self, query: str, filters: Dict[str, Any]) -> str:
        """Generate explanation of what query will retrieve"""
        prompt = f"""Explain in 1-2 sentences what this query will retrieve.
Query: "{query}"
Parsed filters: {json.dumps(filters)}"""
        
        try:
            result = self.model.invoke(prompt)
            return result.content if hasattr(result, 'content') else str(result)
        except Exception as err:
            print(f"Error generating explanation: {err}")
            return "Could not generate explanation."
    
    def get_suggested_queries(self, admin_scope: Optional[Dict[str, Any]] = None) -> List[str]:
        """Get suggested queries based on admin scope and available data"""
        self.ensure_student_data()
        admin_scope = admin_scope or {}
        suggestions = []
        
        if 'grade' in admin_scope:
            grade = admin_scope['grade']
            suggestions.append(f"Show all students in Grade {grade}")
            suggestions.append(f"Which students in Grade {grade} haven't submitted?")
            suggestions.append(f"Grade {grade} students with declining performance")
        
        if 'region' in admin_scope:
            region = admin_scope['region']
            suggestions.append(f"List all students in the {region} region")
            suggestions.append(f"{region} region students with upcoming quizzes")
        
        if not suggestions:
            suggestions = [
                "Show students with pending submissions",
                "Which students have upcoming quizzes this week?",
                "List high-performing students"
            ]
        
        return suggestions


# Create singleton instance
langchain_service = LangChainQueryService()
