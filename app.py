
import streamlit as st
import pandas as pd
import plotly.express as px

from modules.knowledge_store import (
    initialize_database,
    import_csv,
    search_records,
    get_all_records
)

from modules.traceability import (
    load_records,
    analyze_traceability
)

st.set_page_config(
    page_title="TechSphere AI",
    page_icon="🚀",
    layout="wide"
)

st.title("🚀 TechSphere AI")
st.caption(
    "AI-Enabled Engineering Lifecycle Management"
)

try:
    records = load_records()
    report = analyze_traceability()

    total = len(records)
    requirements = len(
        records[records["record_type"] == "requirement"]
    )
    complete = len(
        report[report["Status"] == "COMPLETE"]
    )
    gaps = len(report) - complete

    st.divider()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Records", total)
    c2.metric("Requirements", requirements)
    c3.metric("Complete", complete)
    c4.metric("Requirements with Gaps", gaps)

    st.divider()

    st.subheader("📊 Traceability Overview")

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
                f"{row['Requirement']} - {row['Status']}"
            ):
                st.write("Description:", row["Description"])
                st.write("Issues:", row["Issues"])
                st.write("Design:", row["Design"])
                st.write("Test cases:", row["Test Cases"])
                st.write("Test results:", row["Test Results"])

    st.subheader("🤖 Ask TechSphere AI")
	

    question = st.text_input(
    "Ask about your engineering project",
    placeholder="Which requirements have missing test results?"
)
    
    
    if st.button("Analyze Question"):
        if question.strip():
            q = question.lower()

            if "completely verified" in q or "fully verified" in q or "verified" in q:
                verified = report[
                    report["Status"].astype(str).str.strip().str.upper() == "COMPLETE"
                ]

                st.subheader("Completely Verified Requirements")

                if not verified.empty:
                    for _, row in verified.iterrows():
                        st.success(f"{row['Requirement']} - Verified")
                        st.write("Description:", row["Description"])
                        st.write("Design:", row["Design"])
                        st.write("Test Case:", row["Test Cases"])
                        st.write("Test Results:", row["Test Results"])
                else:
                    st.info("No completely verified requirements found.")

            elif "missing test case" in q or "test cases" in q:
                missing = report[
                    report["Test Cases"].astype(str)
                    .str.strip().str.lower().isin(["missing", "", "nan", "none"])
                ]

                st.subheader("Requirements with Missing Test Cases")

                if not missing.empty:
                    for _, row in missing.iterrows():
                        st.error(f"{row['Requirement']} - Missing Test Case")
                        st.write("Description:", row["Description"])
                        st.write("Issues:", row["Issues"])
                        st.divider()
                else:
                    st.success("No missing test cases found.")

            elif "missing test result" in q or "test results" in q:
                missing = report[
                    report["Test Results"].astype(str)
                    .str.strip().str.lower().isin(["missing", "", "nan", "none"])
                ]

                st.subheader("Requirements with Missing Test Results")

                if not missing.empty:
                    for _, row in missing.iterrows():
                        st.error(f"{row['Requirement']} - Missing Test Result")
                        st.write("Description:", row["Description"])
                        st.write("Test Case:", row["Test Cases"])
                        st.write("Issues:", row["Issues"])
                        st.divider()
                else:
                    st.success("No missing test results found.")

            else:
                st.info("Try asking about verified requirements, missing test cases or missing test results.")

        else:
            st.warning("Please enter a question.")
    
	

except Exception as e:
    st.error(f"Application error: {e}")
