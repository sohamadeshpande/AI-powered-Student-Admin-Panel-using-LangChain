"""
Streamlit UI for Dumroo AI Admin Panel
Frontend for querying student data using LangChain with Role-Based Access Control
"""

import streamlit as st
import json
import pandas as pd
import os
from langchain_service import LangChainQueryService, AdminAuthService
from dotenv import load_dotenv

load_dotenv()

# Check if API key is set
if not (os.getenv('GEMINI_API_KEY') or os.getenv('API_KEY')):
    st.error("❌ ERROR: GEMINI_API_KEY not found in .env file!")
    st.warning("Please add your API key to the .env file:")
    st.code('GEMINI_API_KEY="your_key_here"')
    st.stop()

# Configure Streamlit page
st.set_page_config(
    page_title="Dumroo AI Admin Panel",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'service' not in st.session_state:
    st.session_state.service = LangChainQueryService()
if 'auth_service' not in st.session_state:
    st.session_state.auth_service = AdminAuthService()
if 'authenticated' not in st.session_state:
    st.session_state.authenticated = False
if 'admin_data' not in st.session_state:
    st.session_state.admin_data = None
if 'admin_scope' not in st.session_state:
    st.session_state.admin_scope = None
if 'query_results' not in st.session_state:
    st.session_state.query_results = []

# Custom CSS for better styling
st.markdown("""
<style>
    .main { padding: 20px; }
    .stTitle { color: #2c3e50; font-size: 2.5rem; }
    .metric-container { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                        color: white; padding: 20px; border-radius: 10px; margin: 10px 0; }
    .student-card { background: #f8f9fa; padding: 15px; border-left: 4px solid #667eea; 
                    border-radius: 5px; margin: 10px 0; }
    .scope-badge { background: #e8f5e9; color: #2e7d32; padding: 10px; border-radius: 5px; 
                   margin: 10px 0; font-weight: bold; }
</style>
""", unsafe_allow_html=True)


def show_login_page():
    """Display admin login page"""
    st.title("🔐 Dumroo AI Admin Panel - Login")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("### Admin Authentication")
        
        username = st.text_input("Username", placeholder="e.g., admin_grade8")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        
        if st.button("🔓 Login", use_container_width=True):
            auth_service = st.session_state.auth_service
            is_authenticated, admin_data = auth_service.authenticate(username, password)
            
            if is_authenticated:
                st.session_state.authenticated = True
                st.session_state.admin_data = admin_data
                st.session_state.admin_scope = admin_data['scope']
                st.success(f"✅ Welcome, {admin_data['fullName']}!")
                st.balloons()
                st.rerun()
            else:
                st.error("❌ Invalid username or password!")
        
        # Demo credentials
        st.markdown("---")
        st.info("**� Demo Credentials:**")
        st.markdown("""
        - **Grade 8 Class A**: admin_grade8 / grade8pass123
        - **Grade 9 Class A**: admin_grade9 / grade9pass123
        - **North Region**: admin_north / northpass123
        - **South Region**: admin_south / southpass123
        """)
    
    with col2:
        st.markdown("### 🎯 Admin Types")
        st.markdown("""
        **Class Admins**
        - View specific class
        - Grade + Class scope
        
        **Region Admins**
        - View entire region
        - Region scope only
        """)


def show_dashboard():
    """Display main dashboard with role-based data"""
    st.title("📊 Dumroo AI Admin Dashboard")
    
    # Sidebar - Admin Info and Scope
    with st.sidebar:
        st.markdown("### 👤 Admin Profile")
        admin_data = st.session_state.admin_data
        
        col1, col2 = st.sidebar.columns([1, 2])
        with col1:
            st.write("**Role:**")
        with col2:
            st.write(f"`{admin_data['role']}`")
        
        st.markdown("### 🔐 Your Access Scope")
        scope = st.session_state.admin_scope
        
        scope_display = ""
        if 'grade' in scope and 'class' in scope:
            scope_display = f"Grade {scope['grade']} - Class {scope['class']}"
        elif 'grade' in scope:
            scope_display = f"Grade {scope['grade']}"
        elif 'region' in scope:
            scope_display = f"Region: {scope['region']}"
        
        st.markdown(f"**{scope_display}**")
        
        st.warning("""
        ⚠️ **Security Notice:**
        You can only view data within your assigned scope.
        Attempts to access data outside your scope are logged.
        """)
        
        if st.button("🔴 Logout"):
            st.session_state.authenticated = False
            st.session_state.admin_data = None
            st.session_state.admin_scope = None
            st.session_state.query_results = []
            st.rerun()
    
    # Main content
    st.markdown(f"### Welcome, {admin_data['fullName']}")
    
    # Query section
    st.markdown("## 🔍 Student Query Interface")
    
    query = st.text_area(
        "Enter your query about students in your scope:",
        placeholder="e.g., Show all students with pending submissions",
        height=100
    )
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        search_clicked = st.button("� Search", use_container_width=True)
    with col2:
        clear_clicked = st.button("� Clear", use_container_width=True)
    with col3:
        suggestions_clicked = st.button("💡 Suggestions", use_container_width=True)
    
    # Handle search
    if search_clicked and query.strip():
        try:
            with st.spinner("🔄 Parsing query with AI..."):
                results = st.session_state.service.run_query(query, st.session_state.admin_scope)
                st.session_state.query_results = results
                
                if len(results) == 0:
                    # Check if this was a security rejection
                    if "North" in query or "South" in query or "East" in query or "West" in query or "Grade" in query or "Class" in query:
                        st.warning("⚠️ **Access Denied!** This query requests data outside your assigned scope. You can only view data within your scope.")
                    else:
                        st.info("✅ Query processed, but no students match your criteria within your scope.")
                else:
                    st.success(f"✅ Found {len(results)} student(s) matching your criteria")
        except Exception as e:
            st.error(f"❌ Error processing query: {str(e)}")
    
    # Handle clear
    if clear_clicked:
        st.session_state.query_results = []
        st.rerun()
    
    # Handle suggestions
    if suggestions_clicked:
        suggestions = st.session_state.service.get_suggested_queries(st.session_state.admin_scope)
        st.info("**Suggested Queries:**")
        for i, suggestion in enumerate(suggestions, 1):
            st.markdown(f"{i}. {suggestion}")
    
    # Display results
    if st.session_state.query_results:
        st.markdown("---")
        st.markdown("## 📋 Query Results")
        
        results = st.session_state.query_results
        
        # Metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Students", len(results))
        
        with col2:
            submitted = sum(1 for r in results if r.get('submissionStatus') == 'submitted')
            st.metric("Submitted", submitted)
        
        with col3:
            pending = sum(1 for r in results if r.get('submissionStatus') == 'pending')
            st.metric("Pending", pending)
        
        with col4:
            avg_score = sum(r.get('lastWeekPerformance', 0) for r in results) / len(results) if results else 0
            st.metric("Avg Score", f"{avg_score:.1f}")
        
        # Display student cards
        st.markdown("### 👥 Students")
        
        for student in results:
            with st.expander(f"� {student.get('name', 'Unknown')} (ID: {student.get('studentId', 'N/A')})"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write(f"**Grade:** {student.get('grade', 'N/A')}")
                    st.write(f"**Class:** {student.get('class', 'N/A')}")
                    st.write(f"**Region:** {student.get('region', 'N/A')}")
                
                with col2:
                    st.write(f"**Submission Status:** {student.get('submissionStatus', 'N/A')}")
                    st.write(f"**Performance:** {student.get('lastWeekPerformance', 'N/A')}")
                    st.write(f"**Upcoming Quiz:** {student.get('upcomingQuizDate', 'N/A')}")
        
        # Export functionality
        st.markdown("---")
        st.markdown("### 📥 Export Data")
        
        col1, col2 = st.columns(2)
        
        with col1:
            csv_data = pd.DataFrame(results).to_csv(index=False)
            st.download_button(
                "📊 Download as CSV",
                csv_data,
                "students_export.csv",
                "text/csv"
            )
        
        with col2:
            json_data = json.dumps(results, indent=2)
            st.download_button(
                "� Download as JSON",
                json_data,
                "students_export.json",
                "application/json"
            )


# Main app logic
if not st.session_state.authenticated:
    show_login_page()
else:
    show_dashboard()

