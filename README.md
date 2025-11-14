

# 📊 Dumroo AI Admin Panel

A Streamlit admin dashboard that uses a LangChain LLM (Google Gemini) to answer natural language queries about student data, enforced with strict Role-Based Access Control (RBAC).

## ✨ Core Features

  * **Natural Language Query:** Ask questions in plain English (e.g., "show all students with pending submissions").
  * **AI-Powered Filtering:** Uses Google's Gemini model via LangChain to parse user queries into structured data filters.
  * **Strict RBAC (Role-Based Access Control):** This is the project's key security feature. Admins can **only** see data within their pre-defined "scope" (e.g., a specific grade, class, or region). The system blocks any attempt to query data outside this scope.
  * **Dynamic UI:** A responsive login page and dashboard built with Streamlit.
  * **Data Export:** Export query results to CSV or JSON.

## 🚀 How It Works

The system intelligently combines an admin's query with their mandatory access scope.

1.  An admin logs in (credentials from `admins.json`).
2.  Their "scope" (e.g., `{"region": "North"}`) is saved to their session.
3.  The admin asks a question: "Show students with pending work."
4.  The query is sent to the `LangChainQueryService` *along with* the admin's mandatory scope.
5.  The LLM generates a filter for the query: `{"submissionStatus": "pending"}`.
6.  The service merges the **mandatory admin scope** with the LLM's filter.
7.  **Final Effective Filter:** `{"region": "North", "submissionStatus": "pending"}`.
8.  The system searches `student-data.json` and returns *only* the students matching this combined, secure filter.

> **🔒 Security First:** If the "North" region admin asks, "Show students in the South region," the service will detect that the query requests data outside the admin's scope and return an empty result or an access denied warning.

## 🛠️ Tech Stack

  * **Frontend:** Streamlit
  * **AI Orchestration:** LangChain
  * **LLM:** Google Gemini (via `langchain-google-genai`)
  * **Data Handling:** Pandas

## 🏁 Getting Started

### 1\. Installation

1.  Clone the repository:

    ```bash
    git clone https://github.com/your-username/dumroo-ai-admin.git
    cd dumroo-ai-admin
    ```

2.  Install the required Python packages:

    ```bash
    pip install streamlit pandas langchain langchain-google-genai python-dotenv
    ```

### 2\. Environment Setup

Create a `.env` file in the root directory and add your Google Gemini API key:

```.env
GEMINI_API_KEY="your_api_key_here"
```

### 3\. Run the App

Run the Streamlit application from your terminal:

```bash
streamlit run app.py
```

-----

## 🧑‍💻 Demo Credentials

You can use these credentials (from `admins.json`) to test the different access scopes:

  * **Grade 8 Class A**: `admin_grade8` / `grade8pass123`
  * **Grade 9 Class A**: `admin_grade9` / `grade9pass123`
  * **North Region**: `admin_north` / `northpass123`
  * **South Region**: `admin_south` / `southpass123`
