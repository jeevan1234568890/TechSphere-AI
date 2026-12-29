# TechSphere AI

TechSphere AI is a Streamlit-based application for engineering requirement analysis, evidence management, traceability, test execution tracking, and project reporting.

## Features

- Project creation and management
- Engineering dataset upload (CSV, XLSX, PDF)
- PDF text extraction
- Requirement identification, classification, and normalization
- Matching requirements with project evidence
- Automatic evidence-link validation
- Project dashboard and traceability matrix
- Traceability coverage analysis
- Requirement quality and risk analysis
- Missing evidence identification
- Test execution recording (PASS/FAIL)
- Test execution history
- Evidence-grounded project question answering
- Gemini-powered analysis and recommendations
- CSV and PDF report downloads
- Knowledge Base search

## Technology Stack

- Python and Streamlit
- Pandas and Plotly
- SQLite and Supabase
- Google Gemini API
- pypdf
- ReportLab
- OpenPyXL
- python-dotenv
## Project Structure

```text
TechSphere-AI/
├── app.py
├── records.csv
├── requirements.txt
├── evaluation.py
├── traceability.py
├── knowledge_store.py
├── modules/
│   ├── __init__.py
│   ├── traceability.py
│   ├── knowledge_store.py
│   └── requirements.txt
└── data/
    └── techsphere.db
```

- `app.py` — Main Streamlit application.
- `modules/traceability.py` — Traceability analysis.
- `modules/knowledge_store.py` — Database and evidence storage.
- `records.csv` — Sample engineering dataset.
- `data/techsphere.db` — Local SQLite database.
## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/jeevan1234568890/TechSphere-AI.git
cd TechSphere-AI
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

**Windows**
```bash
venv\Scripts\activate
```

**Linux / macOS**
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
SUPABASE_URL=your_supabase_url
SUPABASE_SECRET_KEY=your_supabase_secret_key
GEMINI_API_KEY=your_gemini_api_key
```

- `SUPABASE_URL` and `SUPABASE_SECRET_KEY` are required.
- `GEMINI_API_KEY` is optional.
- The application checks Streamlit Secrets first, then environment variables.

For Streamlit Cloud, configure these values in the app's Secrets settings.

**Security:** Never commit `.env` files or API keys to GitHub.
## Run the Application

Start the application using:

```bash
streamlit run app.py
```

Streamlit will display the application URL in the terminal.

## Dataset Format

The structured engineering dataset uses the following columns:

| Column | Description |
|---|---|
| `record_id` | Unique record identifier |
| `record_type` | Type of engineering record |
| `content` | Record description or content |
| `related_ids` | Related evidence record identifiers |
| `version` | Record version |

Example record types:

- `requirement`
- `design`
- `test_case`
- `test_result`

The application accepts CSV, XLSX, and PDF uploads.
## Database

The application uses a local SQLite database located at `data/techsphere.db`.

The database contains three tables:

- `records` — Engineering evidence records.
- `projects` — Project information.
- `test_executions` — Test execution status, actual results, and timestamps.

The application also connects to Supabase for record retrieval and synchronization. Record synchronization uses `record_id` as the conflict key.

## Current Limitations

- Scanned PDFs without extractable text require OCR, which is not currently implemented.
- Knowledge Base search has limitations with some natural-language queries and punctuation.
- Gemini-powered functionality requires a valid Gemini API key.
- The standalone CSV import utility expects `data/records.csv`, while the supplied sample dataset is located in the project root as `records.csv`.

## Deployment

TechSphere AI can be deployed using Streamlit Community Cloud.

1. Push the project repository to GitHub.
2. Open Streamlit Community Cloud.
3. Connect your GitHub repository.
4. Select `app.py` as the application entry point.
5. Configure the required Supabase credentials in Streamlit Secrets.
6. Add the Gemini API key if Gemini-powered functionality is required.
7. Deploy and verify that the application loads successfully.

## License

Add the appropriate project license before distributing this repository.