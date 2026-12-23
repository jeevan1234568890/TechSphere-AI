
import streamlit as st
import pandas as pd
import plotly.express as px
import io
import os
from google import genai
from dotenv import load_dotenv
from supabase import create_client
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from modules.traceability import (
    load_records,
    analyze_traceability
)

from modules.knowledge_store import (
    initialize_database,
    save_project,
    get_all_projects,
    get_project,
    search_records,
    get_all_records
)


load_dotenv()

# GEMINI CONFIGURATION
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

if not GEMINI_API_KEY:
    try:
        GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
    except Exception:
        GEMINI_API_KEY = ""

if GEMINI_API_KEY:
    gemini_client = genai.Client(api_key=GEMINI_API_KEY)
else:
    gemini_client = None

# EXISTING SUPABASE CONFIGURATION
try:
    SUPABASE_URL = st.secrets["SUPABASE_URL"]
    SUPABASE_KEY = st.secrets["SUPABASE_SECRET_KEY"]

except Exception:
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY = os.getenv("SUPABASE_SECRET_KEY", "")


if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Supabase credentials are missing.")
    st.stop()

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

initialize_database()


def retrieve_evidence(keyword, limit=50):
    keyword = keyword.strip()

    if not keyword:
        return []

    response = (
        supabase.table("records")
        .select("record_id, record_type, content, related_ids")
        .eq("record_id", keyword)
        .limit(limit)
        .execute()
    )

    return response.data



st.title("🚀 TechSphere AI")
st.caption("AI-Enabled Engineering Lifecycle Management")

st.sidebar.header("📁 Project Management")

with st.sidebar.form("create_project_form"):
    project_name = st.text_input("Project Name")
    project_description = st.text_area("Project Description")

    create_project = st.form_submit_button("Create Project")

    if create_project:
        if project_name.strip():
            save_project(project_name.strip(), project_description)
            st.sidebar.success("Project created successfully!")
            st.rerun()
        else:
            st.sidebar.warning("Enter a project name.")
projects = get_all_projects()

if projects:
    project_options = {
        f"{project[1]} (ID: {project[0]})": project[0]
        for project in projects
    }

    selected_project = st.sidebar.selectbox(
        "Select Project",
        list(project_options.keys())
    )
    selected_project_id = project_options[selected_project]
    st.session_state["project_id"] = selected_project_id

else:
    st.sidebar.info("Create a project to get started.")


st.sidebar.header("📂 Project Upload")

uploaded_file = st.sidebar.file_uploader(
    "Upload Engineering Dataset",
    type=["csv", "xlsx"]
)

try:
    if uploaded_file is not None:
        if uploaded_file.name.endswith(".csv"):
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

        records = pd.DataFrame(response.data).fillna("")
        st.sidebar.success("Using live Supabase dataset")

    # Validate columns
    required_columns = [
        "record_id",
        "record_type",
        "related_ids",
        "content"
    ]

    missing_columns = [
        col for col in required_columns
        if col not in records.columns
    ]

    if missing_columns:
        st.error(
            "Missing columns: " + ", ".join(missing_columns)
        )
        st.stop()

    # Analyse uploaded data
    report = analyze_traceability(records)
        # Automatic Evidence Link Validation
    st.subheader("🔍 Evidence Link Validation")

    known_ids = set(records["record_id"].astype(str).str.strip())
    

    invalid_links = []
    valid_links = 0

    for _, record in records.iterrows():
        source_id = str(record["record_id"]).strip()
        source_type = str(record["record_type"]).lower().strip()

        related_value = str(record["related_ids"]).strip()

        if related_value.lower() in ["", "empty", "none", "nan"]:
            continue

        linked_ids = [
            item.strip()
            for item in related_value.split(",")
            if item.strip()
        ]

        for linked_id in linked_ids:
            if linked_id not in known_ids:
                invalid_links.append({
                    "Source": source_id,
                    "Invalid Link": linked_id,
                    "Issue": "Referenced artifact does not exist"
                })
                continue

            target_type = str(
                records.loc[
                    records["record_id"].astype(str).str.strip() == linked_id,
                    "record_type"
                ].iloc[0]
            ).lower().strip()

            allowed_types = {
                "requirement": ["design", "test_case", "test_result"],
                "design": ["requirement"],
                "test_case": ["requirement"],
                "test_result": ["test_case"]
            }

            if target_type not in allowed_types.get(source_type, []):
                invalid_links.append({
                    "Source": source_id,
                    "Invalid Link": linked_id,
                    "Issue": "Incorrect artifact relationship"
                })
            else:
                reciprocal_pairs = {
                    ("requirement", "design"),
                    ("design", "requirement"),
                    ("requirement", "test_case"),
                    ("test_case", "requirement")
                }

                if (source_type, target_type) in reciprocal_pairs:

                    target_related_value = str(
                        records.loc[
                            records["record_id"].astype(str).str.strip() == linked_id,
                            "related_ids"
                        ].iloc[0]
                    ).strip()

                    target_linked_ids = [
                        item.strip()
                        for item in target_related_value.split(",")
                        if item.strip()
                    ]

                    if source_id not in target_linked_ids:
                        invalid_links.append({
                            "Source": source_id,
                            "Invalid Link": linked_id,
                            "Issue": "Missing reverse relationship"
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
        st.dataframe(pd.DataFrame(invalid_links), use_container_width=True)
    else:
        st.success("No invalid evidence links detected!")

    total = len(records)
    requirements = len(
        records[
            records["record_type"].astype(str).str.lower()
            == "requirement"
        ]
    )

    complete = len(
        report[report["Status"] == "COMPLETE"]
    )

    gaps = len(report) - complete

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
        "Count": [complete, gaps]
    })

    fig = px.pie(
        chart_data,
        names="Status",
        values="Count",
        hole=0.55,
        title="Requirement Coverage"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("📋 Requirement Traceability Matrix")

    st.dataframe(
        report,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🚨 Missing Evidence")

    flagged = report[
        report["Status"] == "GAP DETECTED"
    ]

    if flagged.empty:
        st.success("No traceability gaps detected.")
    else:
        for _, row in flagged.iterrows():
            with st.expander(
                f"{row['Requirement']} - GAP DETECTED"
            ):
                st.write("Description:", row["Description"])
                st.write("Issues:", row["Issues"])
                st.write("Design:", row["Design"])
                st.write("Test Cases:", row["Test Cases"])
                st.write("Test Results:", row["Test Results"])

    st.subheader("🤖 Ask TechSphere AI")

    question = st.text_input(
        "Ask about your engineering project",
        placeholder="Which requirements have missing test results?"
    )

    if st.button("Analyze Question"):

        if question.strip():

            q = question.lower()

            st.subheader("📊 Analysis Results")

            if "verified" in q or "complete" in q:
                result = report[
                    report["Status"] == "COMPLETE"
                ]
                st.write("Verified Requirements")
                st.dataframe(result, use_container_width=True)

            elif "missing test case" in q:
                result = report[
                    report["Test Cases"] == "Missing"
                ]
                st.write("Requirements with Missing Test Cases")
                st.dataframe(result, use_container_width=True)

            elif "missing test result" in q:
                result = report[
                    report["Test Results"] == "Missing"
                ]
                st.write("Requirements with Missing Test Results")
                st.dataframe(result, use_container_width=True)

            elif "missing design" in q:
                result = report[
                    report["Design"] == "Missing"
                ]
                st.write("Requirements with Missing Designs")
                st.dataframe(result, use_container_width=True)

            else:
                st.info(
                    "No specific traceability rule matched this question."
                )

            st.subheader("📚 Retrieved Project Evidence")
            st.success("Evidence retrieval section executed!")

            try:
                
                # Identify requirements relevant to the user's question
                if "missing test result" in q:
                    target_rows = report[
                        report["Test Results"].astype(str).str.lower() == "missing"
                    ]
                elif "missing test case" in q:
                    target_rows = report[
                        report["Test Cases"].astype(str).str.lower() == "missing"
                    ]
                elif "missing design" in q:
                    target_rows = report[
                        report["Design"].astype(str).str.lower() == "missing"
                    ]
                else:
                    target_rows = report

                # Retrieve evidence using actual artifact IDs
                artifact_ids = set()

                for _, target in target_rows.iterrows():
                    for column in [
                        "Requirement", "Design", "Test Cases", "Test Results"
                    ]:
                        value = str(target[column]).strip()

                        if value and value.lower() != "missing":
                            artifact_ids.add(value)

                evidence_by_id = {}

                for artifact_id in sorted(artifact_ids):
                    matching_records = retrieve_evidence(artifact_id)

                    for record in matching_records:
                        evidence_by_id[record["record_id"]] = record

                evidence = list(evidence_by_id.values())


                if evidence:
                    st.success(
                        f"Retrieved {len(evidence)} evidence records."
                    )

                    for record in evidence:
                        with st.expander(
                            f"{record['record_id']} - "
                            f"{record['record_type']}"
                        ):
                            st.write(record["content"])
                            st.caption(
                                f"Related IDs: {record['related_ids']}"
                            )

                else:
                    st.warning("No matching evidence found.")

                st.subheader("🧠 Gemini AI Analysis")

                if gemini_client is None:
                    st.warning("Gemini API key is not configured.")
                else:
                    try:
                        report_context = report.to_string(index=False)

                        evidence_context = "\n".join(
                            [
                                f"{r['record_id']} ({r['record_type']}): "
                                f"{r['content']} | Related IDs: {r['related_ids']}"
                                for r in evidence
                            ]
                        ) if evidence else "No matching evidence found."

                        prompt = f"""
                        You are TechSphere AI, an engineering lifecycle
                        management assistant.

                        User question:
                        {question}

                        Traceability report:
                        {report_context}

                        Retrieved project evidence:
                        {evidence_context}

                                                Instructions:
                        1. Treat the Requirement Traceability Matrix as the primary source of truth.
                        2. Check the Design, Test Cases, and Test Results columns separately for each requirement.
                        3. Never describe an artifact as missing if its corresponding column contains an ID.
                        4. Do not confuse a missing test result with a missing design or test case.
                        5. Identify incomplete requirements and explain their exact missing evidence.
                        6. Recommend corrective actions only for artifacts that are actually missing.
                        7. If the report and retrieved evidence appear inconsistent, clearly mention the inconsistency.
                        8. Do not invent IDs, documents, test cases, or test results.
                        9. Clearly state when information is unavailable.
                        """

                        response = gemini_client.models.generate_content(
                            model="gemini-3.5-flash-lite",
                            contents=prompt
                        )

                        st.session_state["gemini_analysis"] = response.text or ""
                        st.session_state["gemini_question"] = question

                        st.markdown(response.text or "", unsafe_allow_html=False)

                    except Exception as gemini_error:
                        st.error(f"Gemini analysis failed: {gemini_error}")


            except Exception as e:
                st.error(f"Evidence retrieval failed: {e}")

        else:
            st.warning("Please enter a question.")

     

        st.divider()

        st.subheader("📥 Download Project Analysis")

    csv_report = report.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="Download Traceability Report",
        data=csv_report,
        file_name="TechSphere_Analysis_Report.csv",
        mime="text/csv"
    )


    st.subheader("📄 PDF Project Analysis Report")

    def generate_pdf():
        buffer = io.BytesIO()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            rightMargin=30,
            leftMargin=30,
            topMargin=30,
            bottomMargin=30
        )

        styles = getSampleStyleSheet()
        elements = []

        elements.append(
            Paragraph("TechSphere AI", styles["Title"])
        )
        elements.append(
            Paragraph(
                "Engineering Project Analysis Report",
                styles["Heading2"]
            )
        )
        elements.append(Spacer(1, 15))

        elements.append(
            Paragraph(
                f"Total Records: {total} | "
                f"Requirements: {requirements} | "
                f"Complete: {complete} | Gaps: {gaps}",
                styles["Normal"]
            )
        )
        elements.append(Spacer(1, 15))

        elements.append(
            Paragraph("Requirement Traceability Matrix",
                      styles["Heading2"])
        )

        
        columns = [
            "Requirement", "Description", "Design",
            "Test Cases", "Test Results", "Status", "Issues"
        ]

        header_style = ParagraphStyle(
            "TableHeader",
            parent=styles["Normal"],
            textColor=colors.white,
            fontSize=7,
            leading=9
        )

        table_data = [
            [Paragraph(str(col), header_style) for col in columns]
        ]


       
        for _, row in report.iterrows():
            table_data.append([
                Paragraph(str(row[col]), styles["Normal"])
                for col in columns
            ])

        table = Table(
            table_data,
            repeatRows=1,
            colWidths=[65, 155, 75, 75, 75, 75, 120]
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

        elements.append(table)
        elements.append(Spacer(1, 15))

        elements.append(
            Paragraph("Missing Evidence Summary",
                      styles["Heading2"])
        )

        if flagged.empty:
            elements.append(
                Paragraph("No traceability gaps detected.",
                          styles["Normal"])
            )
        else:
            for _, row in flagged.iterrows():
                elements.append(
                    Paragraph(
                        f"<b>{row['Requirement']}</b>: "
                        f"{row['Issues']}",
                        styles["Normal"]
                    )
                )
                elements.append(Spacer(1, 5))

        
        gemini_analysis = st.session_state.get("gemini_analysis", "")

        from xml.sax.saxutils import escape
        from reportlab.lib.enums import TA_LEFT

        elements.append(Spacer(1, 15))
        elements.append(
            Paragraph("Gemini AI Analysis", styles["Heading2"])
        )

        pdf_ai_style = ParagraphStyle(
            "AIAnalysis",
            parent=styles["Normal"],
            fontSize=8,
            leading=12,
            alignment=TA_LEFT,
            wordWrap="CJK"
        )

        if gemini_analysis and gemini_analysis.strip():
            for line in gemini_analysis.splitlines():
                clean_line = line.strip()

                if clean_line:
                    clean_line = clean_line.replace("**", "")
                    clean_line = clean_line.replace("### ", "")
                    clean_line = clean_line.replace("## ", "")
                    clean_line = clean_line.replace("# ", "")
                    clean_line = clean_line.replace("* ", "• ")

                    elements.append(
                        Paragraph(escape(clean_line), pdf_ai_style)
                    )
                    elements.append(Spacer(1, 4))
        else:
            elements.append(
                Paragraph(
                    "No Gemini analysis available. Run Ask TechSphere AI first.",
                    styles["Normal"]
                )
            )

        doc.build(elements)
        buffer.seek(0)

        return buffer.getvalue()

    try:
        pdf_data = generate_pdf()

        st.download_button(
            label="📥 Download PDF Analysis Report",
            data=pdf_data,
            file_name="TechSphere_Project_Analysis.pdf",
            mime="application/pdf"
        )

    except Exception as e:
        st.error(f"PDF generation error: {e}")


except Exception as e:
    st.error(f"Application error: {e}")
# ==============================
# KNOWLEDGE BASE SEARCH
# ==============================


# ==============================
# KNOWLEDGE BASE SEARCH
# ==============================

st.divider()
st.header("📚 Knowledge Base")

st.write("Search project requirements, designs, test cases and results.")

keyword = st.text_input(
    "Search Knowledge Base",
    placeholder="Enter a keyword (e.g. temperature)"
)

if st.button("🔍 Search Records"):
    if keyword.strip():
        try:
            response = (
                supabase.table("records")
                .select("record_id, record_type, content, related_ids")
                .or_(
                    f"record_id.ilike.%{keyword.strip()}%,"
                    f"record_type.ilike.%{keyword.strip()}%,"
                    f"content.ilike.%{keyword.strip()}%,"
                    f"related_ids.ilike.%{keyword.strip()}%"
                )
                .execute()
            )

            results = response.data

            if results:
                st.success(f"Found {len(results)} records")

                for record in results:
                    with st.expander(
                        f"{record['record_id']} - {record['record_type']}"
                    ):
                        st.write(record["content"])
                        st.caption(
                            f"Related IDs: {record['related_ids']}"
                        )
            else:
                st.warning("No matching records found.")

        except Exception as e:
            st.error(f"Supabase search failed: {e}")

    else:
        st.warning("Please enter a search keyword.")
