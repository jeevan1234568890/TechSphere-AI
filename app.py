import io
import os
import re
from xml.sax.saxutils import escape

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from google import genai
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from supabase import create_client

from modules.traceability import analyze_traceability
from modules.knowledge_store import (
    initialize_database,
    save_project,
    get_all_projects,
)


# -----------------------------------------------------------------------------
# CONFIGURATION
# -----------------------------------------------------------------------------
load_dotenv()
st.set_page_config(page_title="TechSphere AI", page_icon="🚀", layout="wide")


def get_secret(name: str) -> str:
    """Read a setting from Streamlit secrets first, then environment variables."""
    try:
        value = st.secrets.get(name, "")
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, "")


GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_SECRET_KEY")

if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception as exc:
        gemini_client = None
        st.warning(f"Gemini could not be initialized: {exc}")
else:
    gemini_client = None

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Supabase credentials are missing. Add SUPABASE_URL and SUPABASE_SECRET_KEY to Streamlit secrets or your local .env file.")
    st.stop()

try:
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    initialize_database()
except Exception as exc:
    st.error(f"Could not connect to Supabase or initialize the database: {exc}")
    st.stop()


def retrieve_evidence(record_id: str):
    """Retrieve one evidence record by its exact record ID."""
    record_id = str(record_id).strip()
    if not record_id:
        return []

    response = (
        supabase.table("records")
        .select("record_id, record_type, content, related_ids")
        .eq("record_id", record_id)
        .limit(50)
        .execute()
    )
    return response.data or []


def clean_value(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


# -----------------------------------------------------------------------------
# SIDEBAR: PROJECT MANAGEMENT AND DATASET
# -----------------------------------------------------------------------------
st.title("🚀 TechSphere AI")
st.caption("AI-Enabled Engineering Lifecycle Management")
st.sidebar.header("📁 Project Management")

with st.sidebar.form("create_project_form"):
    project_name = st.text_input("Project Name")
    project_description = st.text_area("Project Description")
    create_project = st.form_submit_button("Create Project")

    if create_project:
        if project_name.strip():
            try:
                save_project(project_name.strip(), project_description)
                st.sidebar.success("Project created successfully!")
                st.rerun()
            except Exception as exc:
                st.sidebar.error(f"Could not create project: {exc}")
        else:
            st.sidebar.warning("Enter a project name.")

try:
    projects = get_all_projects() or []
except Exception as exc:
    projects = []
    st.sidebar.error(f"Could not load projects: {exc}")

if projects:
    project_options = {
        f"{project[1]} (ID: {project[0]})": project[0]
        for project in projects
    }
    selected_project = st.sidebar.selectbox(
        "Select Project", list(project_options.keys())
    )
    st.session_state["project_id"] = project_options[selected_project]
else:
    st.sidebar.info("Create a project to get started.")

st.sidebar.header("📂 Project Upload")
uploaded_file = st.sidebar.file_uploader(
    "Upload Engineering Dataset", type=["csv", "xlsx"]
)


# -----------------------------------------------------------------------------
# LOAD AND VALIDATE DATA
# -----------------------------------------------------------------------------
try:
    if uploaded_file is not None:
        if uploaded_file.name.lower().endswith(".csv"):
            records = pd.read_csv(uploaded_file).fillna("")
        else:
            records = pd.read_excel(uploaded_file).fillna("")
        st.sidebar.success("Dataset uploaded successfully!")
    else:
        response = (
            supabase.table("records")
            .select("record_id, record_type, related_ids, content")
            .execute()
        )
        records = pd.DataFrame(response.data or []).fillna("")
        st.sidebar.success("Using live Supabase dataset")

    required_columns = ["record_id", "record_type", "related_ids", "content"]
    missing_columns = [col for col in required_columns if col not in records.columns]
    if missing_columns:
        st.error("Missing columns: " + ", ".join(missing_columns))
        st.stop()

    report = analyze_traceability(records)
    if not isinstance(report, pd.DataFrame):
        report = pd.DataFrame(report)

    expected_report_columns = [
        "Requirement", "Description", "Design", "Test Cases",
        "Test Results", "Status", "Issues"
    ]
    missing_report_columns = [
        col for col in expected_report_columns if col not in report.columns
    ]
    if missing_report_columns:
        st.error(
            "Traceability analysis did not return expected columns: "
            + ", ".join(missing_report_columns)
        )
        st.stop()

except Exception as exc:
    st.error(f"Dataset loading or traceability analysis failed: {exc}")
    st.stop()


# -----------------------------------------------------------------------------
# AUTOMATIC EVIDENCE LINK VALIDATION
# -----------------------------------------------------------------------------
st.subheader("🔍 Evidence Link Validation")
known_ids = set(records["record_id"].astype(str).str.strip())
invalid_links = []
valid_links = 0

allowed_types = {
    "requirement": ["design", "test_case", "test_result"],
    "design": ["requirement"],
    "test_case": ["requirement"],
    "test_result": ["test_case"],
}
reciprocal_pairs = {
    ("requirement", "design"),
    ("design", "requirement"),
    ("requirement", "test_case"),
    ("test_case", "requirement"),
}

for _, record in records.iterrows():
    source_id = clean_value(record["record_id"])
    source_type = clean_value(record["record_type"]).lower()
    related_value = clean_value(record["related_ids"])

    if related_value.lower() in {"", "empty", "none", "nan"}:
        continue

    linked_ids = [item.strip() for item in related_value.split(",") if item.strip()]

    for linked_id in linked_ids:
        if linked_id not in known_ids:
            invalid_links.append({
                "Source": source_id,
                "Invalid Link": linked_id,
                "Issue": "Referenced artifact does not exist",
            })
            continue

        matching_target = records.loc[
            records["record_id"].astype(str).str.strip() == linked_id
        ]
        if matching_target.empty:
            continue

        target_type = clean_value(matching_target.iloc[0]["record_type"]).lower()
        if target_type not in allowed_types.get(source_type, []):
            invalid_links.append({
                "Source": source_id,
                "Invalid Link": linked_id,
                "Issue": "Incorrect artifact relationship",
            })
            continue

        if (source_type, target_type) in reciprocal_pairs:
            target_related_value = clean_value(matching_target.iloc[0]["related_ids"])
            target_linked_ids = [
                item.strip() for item in target_related_value.split(",") if item.strip()
            ]
            if source_id not in target_linked_ids:
                invalid_links.append({
                    "Source": source_id,
                    "Invalid Link": linked_id,
                    "Issue": "Missing reverse relationship",
                })
            else:
                valid_links += 1
        else:
            valid_links += 1

col1, col2 = st.columns(2)
col1.metric("Valid Evidence Links", valid_links)
col2.metric("Invalid Evidence Links", len(invalid_links))

if invalid_links:
    st.error("Invalid evidence links detected!")
    st.dataframe(pd.DataFrame(invalid_links), use_container_width=True, hide_index=True)
else:
    st.success("No invalid evidence links detected!")


# -----------------------------------------------------------------------------
# PROJECT DASHBOARD AND TRACEABILITY
# -----------------------------------------------------------------------------
total = len(records)
requirements = int(
    (records["record_type"].astype(str).str.lower() == "requirement").sum()
)
complete = int((report["Status"].astype(str).str.upper() == "COMPLETE").sum())
gaps = len(report) - complete
flagged = report[report["Status"].astype(str).str.upper() == "GAP DETECTED"]

st.divider()
st.subheader("📊 Project Dashboard")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Records", total)
c2.metric("Requirements", requirements)
c3.metric("Complete", complete)
c4.metric("Requirements with Gaps", gaps)

st.divider()
st.subheader("📈 Traceability Overview")
chart_data = pd.DataFrame({
    "Status": ["Complete", "Gap Detected"],
    "Count": [complete, gaps],
})
fig = px.pie(
    chart_data, names="Status", values="Count", hole=0.55,
    title="Requirement Coverage"
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("📋 Requirement Traceability Matrix")
st.dataframe(report, use_container_width=True, hide_index=True)

st.subheader("🚨 Missing Evidence")
if flagged.empty:
    st.success("No traceability gaps detected.")
else:
    for _, row in flagged.iterrows():
        with st.expander(f"{row['Requirement']} - GAP DETECTED"):
            st.write("Description:", row["Description"])
            st.write("Issues:", row["Issues"])
            st.write("Design:", row["Design"])
            st.write("Test Cases:", row["Test Cases"])
            st.write("Test Results:", row["Test Results"])


# -----------------------------------------------------------------------------
# ASK TECHSPHERE AI
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# ASK TECHSPHERE AI
# -----------------------------------------------------------------------------

st.subheader("🤖 Ask TechSphere AI")

question = st.text_input(
    "Ask about your engineering project",
    placeholder="Which requirements have missing test results?"
)

if st.button("Analyze Question"):

    if not question.strip():
        st.warning("Please enter a question.")

    else:
        q = question.lower()

        # Identify a specific requirement, if mentioned.
        req_match = re.search(
            r"\bREQ-\d+\b",
            question,
            re.IGNORECASE
        )

        target_req = (
            req_match.group(0).upper()
            if req_match
            else None
        )

        # Clear the previous Gemini result before a new analysis.
        st.session_state.pop("gemini_analysis", None)
        st.session_state.pop("gemini_question", None)

        # ---------------------------------------------------------
        # 1. FILTER REQUIREMENT DATA
        # ---------------------------------------------------------

        if target_req:
            requirement_rows = report[
                report["Requirement"].astype(str).str.upper()
                == target_req
            ].copy()
        else:
            requirement_rows = report.copy()

        # Determine which missing artifact types were requested.
        missing_columns = []

        if "missing test case" in q:
            missing_columns.append("Test Cases")

        if "missing test result" in q:
            missing_columns.append("Test Results")

        if "missing design" in q:
            missing_columns.append("Design")

        # Build the Analysis Results table.
        if target_req:
            # Show the complete row for a specific requirement.
            result = requirement_rows.copy()

        elif missing_columns:
            # Show requirements with any requested missing artifact.
            missing_mask = False

            for column in missing_columns:
                missing_mask = missing_mask | (
                    requirement_rows[column]
                    .astype(str)
                    .str.strip()
                    .str.lower() == "missing"
                )

            result = requirement_rows[missing_mask].copy()

        elif any(word in q for word in ["verified", "complete", "completed"]):
            result = requirement_rows[
                requirement_rows["Status"]
                .astype(str)
                .str.upper() == "COMPLETE"
            ].copy()

        else:
            result = requirement_rows.copy()

        # ---------------------------------------------------------
        # 2. DISPLAY ANALYSIS RESULTS
        # ---------------------------------------------------------

        st.subheader("📊 Analysis Results")

        if not result.empty:
            st.dataframe(
                result,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info(
                "No matching requirements found for this question."
            )

        # ---------------------------------------------------------
        # 3. RETRIEVE PROJECT EVIDENCE
        # ---------------------------------------------------------

        st.subheader("📚 Retrieved Project Evidence")

        try:
            artifact_ids = set()

            # Use the complete target requirement row to retrieve
            # all available linked evidence.
            for _, target in requirement_rows.iterrows():

                for column in [
                    "Requirement",
                    "Design",
                    "Test Cases",
                    "Test Results"
                ]:
                    value = clean_value(target[column])

                    if value and value.lower() != "missing":
                        artifact_ids.add(value)

            evidence_by_id = {}

            for artifact_id in sorted(artifact_ids):

                matching_records = retrieve_evidence(artifact_id)

                for item in matching_records:
                    evidence_by_id[item["record_id"]] = item

            evidence = list(evidence_by_id.values())

            if evidence:
                st.success(
                    f"Retrieved {len(evidence)} evidence records."
                )

                for item in evidence:

                    with st.expander(
                        f"{item['record_id']} - {item['record_type']}"
                    ):
                        st.write(item["content"])
                        st.caption(
                            f"Related IDs: {item['related_ids']}"
                        )

            else:
                st.warning("No matching evidence found.")

            # -----------------------------------------------------
            # 4. GEMINI AI ANALYSIS
            # -----------------------------------------------------

            st.subheader("🧠 Gemini AI Analysis")

            if gemini_client is None:

                st.warning(
                    "Gemini API key is not configured."
                )

            else:

                # Pass only the current requirement rows.
                if not requirement_rows.empty:
                    report_context = requirement_rows.to_string(
                        index=False
                    )
                else:
                    report_context = (
                        "No matching requirement was found "
                        "in the traceability report."
                    )

                evidence_context = "\n".join(
                    [
                        (
                            f"{item['record_id']} "
                            f"({item['record_type']}): "
                            f"{item['content']} | "
                            f"Related IDs: {item['related_ids']}"
                        )
                        for item in evidence
                    ]
                ) if evidence else "No matching evidence found."

                target_context = (
                    target_req
                    if target_req
                    else "No specific requirement selected"
                )

                prompt = f"""
You are TechSphere AI, an engineering lifecycle
management assistant.

IMPORTANT: This is a NEW analysis. Do not reuse
or refer to any previous response.

CURRENT USER QUESTION:
{question}

TARGET REQUIREMENT:
{target_context}

CURRENT REQUIREMENT TRACEABILITY DATA:
{report_context}

CURRENT RETRIEVED PROJECT EVIDENCE:
{evidence_context}

STRICT INSTRUCTIONS:

1. Analyse only the target requirement when one is specified.
2. Use only the current traceability data and retrieved evidence.
3. Treat the Requirement Traceability Matrix as the
   primary source of truth.
4. Check Design, Test Cases, and Test Results separately.
5. Never describe an artifact as missing if its
   corresponding report column contains an ID.
6. Do not confuse a missing test result with a
   missing design or test case.
7. Identify exactly which artifacts are missing.
8. Recommend corrective actions only for genuinely
   missing artifacts.
9. If the report and retrieved evidence are inconsistent,
   clearly explain the inconsistency.
10. Never invent IDs, documents, test cases, or results.
11. Clearly state when information is unavailable.
12. Do not discuss unrelated requirements.
13. Base every conclusion on the current data above.

Provide the response in a clear format with:
- Requirement ID
- Design status
- Test case status
- Test result status
- Missing evidence
- Recommended corrective actions
"""

                response = gemini_client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt,
                )

                answer = (
                    response.text
                    or "Gemini returned an empty response."
                )

                st.session_state["gemini_analysis"] = answer
                st.session_state["gemini_question"] = question

                st.markdown(
                    answer,
                    unsafe_allow_html=False
                )

        except Exception as exc:

            st.error(
                f"Evidence retrieval or Gemini analysis failed: {exc}"
            )



# -----------------------------------------------------------------------------
# CSV AND PDF REPORT DOWNLOADS
# -----------------------------------------------------------------------------
st.divider()
st.subheader("📥 Download Project Analysis")
csv_report = report.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Traceability Report",
    data=csv_report,
    file_name="TechSphere_Analysis_Report.csv",
    mime="text/csv",
)


def generate_pdf_report() -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("TechSphere AI", styles["Title"]),
        Paragraph("Engineering Project Analysis Report", styles["Heading2"]),
        Spacer(1, 15),
        Paragraph(
            f"Total Records: {total} | Requirements: {requirements} | "
            f"Complete: {complete} | Gaps: {gaps}",
            styles["Normal"],
        ),
        Spacer(1, 15),
        Paragraph("Requirement Traceability Matrix", styles["Heading2"]),
    ]

    columns = [
        "Requirement", "Description", "Design", "Test Cases",
        "Test Results", "Status", "Issues",
    ]
    header_style = ParagraphStyle(
        "TableHeader", parent=styles["Normal"], textColor=colors.white,
        fontSize=7, leading=9,
    )
    cell_style = ParagraphStyle(
        "TableCell", parent=styles["Normal"], fontSize=7, leading=9,
        wordWrap="CJK",
    )
    table_data = [[Paragraph(escape(str(col)), header_style) for col in columns]]
    for _, row in report.iterrows():
        table_data.append([
            Paragraph(escape(clean_value(row[col])), cell_style)
            for col in columns
        ])

    table = Table(
        table_data, repeatRows=1,
        colWidths=[65, 155, 75, 75, 75, 75, 120],
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263B5A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#EDF2F7")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.extend([table, Spacer(1, 15)])
    elements.append(Paragraph("Missing Evidence Summary", styles["Heading2"]))

    if flagged.empty:
        elements.append(Paragraph("No traceability gaps detected.", styles["Normal"]))
    else:
        for _, row in flagged.iterrows():
            summary = (
                f"<b>{escape(clean_value(row['Requirement']))}</b>: "
                f"{escape(clean_value(row['Issues']))}"
            )
            elements.append(Paragraph(summary, styles["Normal"]))
            elements.append(Spacer(1, 5))

    gemini_analysis = st.session_state.get("gemini_analysis", "")
    elements.extend([
        Spacer(1, 15),
        Paragraph("Gemini AI Analysis", styles["Heading2"]),
    ])
    pdf_ai_style = ParagraphStyle(
        "AIAnalysis", parent=styles["Normal"], fontSize=8,
        leading=12, alignment=TA_LEFT, wordWrap="CJK",
    )

    if gemini_analysis.strip():
        for line in gemini_analysis.splitlines():
            clean_line = line.strip()
            if clean_line:
                clean_line = clean_line.replace("**", "")
                clean_line = clean_line.replace("### ", "")
                clean_line = clean_line.replace("## ", "")
                clean_line = clean_line.replace("# ", "")
                clean_line = clean_line.replace("* ", "• ")
                elements.append(Paragraph(escape(clean_line), pdf_ai_style))
                elements.append(Spacer(1, 4))
    else:
        elements.append(Paragraph(
            "No Gemini analysis available. Run Ask TechSphere AI first.",
            styles["Normal"],
        ))

    doc.build(elements)
    buffer.seek(0)
    return buffer.getvalue()


st.subheader("📄 PDF Project Analysis Report")
try:
    pdf_data = generate_pdf_report()
    st.download_button(
        label="📥 Download PDF Analysis Report",
        data=pdf_data,
        file_name="TechSphere_Project_Analysis.pdf",
        mime="application/pdf",
    )
except Exception as exc:
    st.error(f"PDF generation error: {exc}")


# -----------------------------------------------------------------------------
# KNOWLEDGE BASE SEARCH
# -----------------------------------------------------------------------------
st.divider()
st.header("📚 Knowledge Base")
st.write("Search project requirements, designs, test cases and results.")
keyword = st.text_input(
    "Search Knowledge Base",
    placeholder="Enter a keyword (e.g. temperature)",
)

if st.button("🔍 Search Records"):
    if keyword.strip():
        try:
            search_term = keyword.strip().replace("%", "")
            response = (
                supabase.table("records")
                .select("record_id, record_type, content, related_ids")
                .or_(
                    f"record_id.ilike.%{search_term}%,"
                    f"record_type.ilike.%{search_term}%,"
                    f"content.ilike.%{search_term}%,"
                    f"related_ids.ilike.%{search_term}%"
                )
                .execute()
            )
            results = response.data or []
            if results:
                st.success(f"Found {len(results)} records")
                for item in results:
                    with st.expander(f"{item['record_id']} - {item['record_type']}"):
                        st.write(item["content"])
                        st.caption(f"Related IDs: {item['related_ids']}")
            else:
                st.warning("No matching records found.")
        except Exception as exc:
            st.error(f"Supabase search failed: {exc}")
    else:
        st.warning("Please enter a search keyword.")

