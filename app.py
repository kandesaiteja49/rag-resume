import streamlit as st
from job_matcher import match_job

st.set_page_config(page_title="AI Resume Matcher", layout="wide")

st.title("AI Resume Matching System")

jd_input = st.text_area("Paste Job Description Here", height=200)

if st.button("Find Best Candidates"):

    if jd_input.strip():
        results = match_job(jd_input)

        st.subheader("Top Matches")

        for c in results:
            st.markdown(f"### {c['candidate_name']}")
            st.write(f"Score: {c['score']}")
            st.write(f"Skills: {', '.join(c['matched_skills'])}")
            st.write(c["reasoning"])
            st.write("---")

    else:
        st.warning("Please enter a job description")