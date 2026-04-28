import os
os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["CHROMA_TELEMETRY"] = "False"

import chromadb
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
import re
import json

# ---------------- DB ----------------
client = chromadb.PersistentClient(path="chroma_db")
collection = client.get_or_create_collection(name="resumes")

model = SentenceTransformer("all-MiniLM-L6-v2")


# ---------------- HELPERS ----------------

def keyword_score(jd, resume):
    try:
        vectorizer = TfidfVectorizer()
        vectors = vectorizer.fit_transform([jd, resume])
        return (vectors * vectors.T).toarray()[0, 1]
    except:
        return 0


def extract_required_experience(jd):
    match = re.search(r"(\d+)\+?\s*years", jd.lower())
    return int(match.group(1)) if match else 0


def extract_jd_skills(jd):
    skills_list = [
        "python", "java", "sql", "machine learning",
        "aws", "docker", "kubernetes",
        "react", "javascript", "spring boot", "microservices",
        "excel", "data visualization"
    ]
    jd_lower = jd.lower()
    return [s for s in skills_list if s in jd_lower]


def clean_name(name):
    return name.replace("Name:", "").strip()


# ---------------- MATCH ENGINE ----------------

def match_job(job_description, top_k=50):

    jd_embedding = model.encode(job_description).tolist()
    required_exp = extract_required_experience(job_description)
    jd_skills = [s.lower() for s in extract_jd_skills(job_description)]

    results = collection.query(
        query_embeddings=[jd_embedding],
        n_results=top_k
    )

    candidate_map = {}

    for i in range(len(results["documents"][0])):

        resume_text = results["documents"][0][i]
        metadata = results["metadatas"][0][i]

        name = clean_name(metadata.get("name", "Unknown"))
        exp = metadata.get("experience_years", 0)
        skills = metadata.get("skills", "")
        resume_path = metadata.get("resume_path", "")

        # ---------- FILTERS ----------
        if exp < required_exp:
            continue

        resume_skills = [s.strip().lower() for s in skills.split(",") if s.strip()]
        matched_skills = [s for s in jd_skills if s in resume_skills]

        if len(matched_skills) == 0:
            continue

        # ---------- SCORES ----------
        semantic = 1 - results["distances"][0][i]
        keyword = keyword_score(job_description, resume_text)

        skill_score = len(matched_skills) / len(jd_skills) if jd_skills else 0
        exp_score = min((exp - required_exp + 1) / 3, 1)

        missing_skills = len(jd_skills) - len(matched_skills)
        penalty = 0.05 * missing_skills

        final = (
            0.35 * semantic +
            0.15 * keyword +
            0.35 * skill_score +
            0.15 * exp_score
        ) - penalty

        # ✅ FINAL SCORE (stable)
        final_score = round(max(0, final * 100), 2)

        # ---------- STORE BEST ----------
        if name not in candidate_map or candidate_map[name]["score"] < final_score:
            candidate_map[name] = {
                "candidate_name": name,
                "resume_path": resume_path,
                "score": final_score,
                "matched_skills": matched_skills,
                "exp": exp,
                "excerpt": resume_text[:150],

                # 🔥 SCORE BREAKDOWN
                "breakdown": {
                    "semantic": round(semantic * 100, 2),
                    "keyword": round(keyword * 100, 2),
                    "skill": round(skill_score * 100, 2),
                    "experience": round(exp_score * 100, 2),
                    "penalty": round(penalty * 100, 2)
                }
            }

    # ---------- SORT ----------
    sorted_results = sorted(
        candidate_map.values(),
        key=lambda x: (x["score"], x["exp"]),
        reverse=True
    )[:5]

    # ---------- REASONING ----------
    for c in sorted_results:

        reason = ""

        if len(c["matched_skills"]) >= 3:
            reason += f"Excellent skill match ({', '.join(c['matched_skills'])}). "
        elif len(c["matched_skills"]) == 2:
            reason += f"Good skill match ({', '.join(c['matched_skills'])}). "
        else:
            reason += f"Partial skill match ({', '.join(c['matched_skills'])}). "

        if c["exp"] > required_exp:
            reason += f"Has higher experience ({c['exp']} yrs) than required ({required_exp} yrs). "
        else:
            reason += f"Meets required experience ({required_exp} yrs). "

        if c["score"] >= 80:
            reason += "Highly recommended."
        elif c["score"] >= 65:
            reason += "Strong candidate."
        else:
            reason += "Moderate fit."

        c["reasoning"] = reason

    return sorted_results


# ---------------- MAIN ----------------

if __name__ == "__main__":

    jobs_folder = "data/jobs"
    files = sorted(os.listdir(jobs_folder))

    for file in files:

        path = os.path.join(jobs_folder, file)

        with open(path, "r", encoding="utf-8") as f:
            jd = f.read()

        print("\n" + "=" * 50)
        print(f"JOB FILE: {file}")
        print("=" * 50)

        matches = match_job(jd)

        output = {
            "job_description": jd,
            "top_matches": []
        }

        for c in matches:
            output["top_matches"].append({
                "candidate_name": c["candidate_name"],
                "resume_path": c["resume_path"],
                "match_score": c["score"],
                "matched_skills": c["matched_skills"],
                "relevant_excerpts": [c["excerpt"]],
                "reasoning": c["reasoning"],

                # 🔥 SHOW BREAKDOWN
                "score_breakdown": c["breakdown"]
            })

        output["recommended_candidate"] = (
            matches[0]["candidate_name"] if matches else "No suitable candidate"
        )

        print(json.dumps(output, indent=2))