import os
import requests
import sqlite3
import PyPDF2
from flask import Flask, request, jsonify
from flask_cors import CORS
from database import init_db, get_db_connection
from openai import OpenAI
import io

app = Flask(__name__)
CORS(app)

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
init_db()

@app.route('/')
def home():
    return "LLM-Powered Job Portal Backend is running!"

@app.route('/api/init_jobs', methods=['GET'])
def init_jobs():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM jobs')
    response = requests.get('https://jsonplaceholder.typicode.com/posts')
    jobs_data = response.json()
    for job in jobs_data:
        job_title = job['title']
        job_body = job['body']
        cursor.execute("INSERT INTO jobs (title, body) VALUES (?, ?)", (job_title, job_body))
    conn.commit()
    conn.close()
    return jsonify({"message": "Jobs data initialized successfully."})

@app.route('/api/jobs', methods=['GET'])
def get_jobs():
    conn = get_db_connection()
    search_query = request.args.get('title', '')
    if search_query:
        jobs = conn.execute("SELECT * FROM jobs WHERE title LIKE ?", ('%' + search_query + '%',)).fetchall()
    else:
        jobs = conn.execute("SELECT * FROM jobs").fetchall()
    conn.close()
    return jsonify([dict(row) for row in jobs])

@app.route('/api/upload-resume', methods=['POST'])
def upload_resume():
    if 'resume' not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files['resume']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
    if file and file.filename.endswith('.pdf'):
        file_stream = io.BytesIO(file.read())
        try:
            reader = PyPDF2.PdfReader(file_stream)
            resume_text = "".join(page.extract_text() or "" for page in reader.pages)
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO candidates (resume_text) VALUES (?)", (resume_text,))
            candidate_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return jsonify({"message": "Resume processed and stored.", "candidate_id": candidate_id})
        except Exception as e:
            return jsonify({"error": f"Failed to process PDF: {str(e)}"}), 500
    return jsonify({"error": "Invalid file type. Please upload a PDF."}), 400

def get_skills_from_text(text):
    prompt = f"Extract a comma-separated list of technical and soft skills from the following text:\n\n{text}\n\nSkills:"
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}]
    )
    skills = response.choices[0].message.content.strip()
    return [skill.strip() for skill in skills.split(',') if skill.strip()]

@app.route('/api/recommendations/<int:candidate_id>', methods=['GET'])
def get_recommendations(candidate_id):
    conn = get_db_connection()
    candidate = conn.execute("SELECT resume_text FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
    if not candidate:
        return jsonify({"error": "Candidate not found."}), 404
    resume_text = candidate['resume_text']
    try:
        resume_skills = set(get_skills_from_text(resume_text))
        jobs = conn.execute("SELECT * FROM jobs").fetchall()
        recommendations = []
        for job in jobs:
            job_skills = set(get_skills_from_text(job['body']))
            matching_skills = list(resume_skills.intersection(job_skills))
            missing_skills = list(job_skills.difference(resume_skills))
            match_score = (len(matching_skills) / len(job_skills)) * 100 if job_skills else 0
            explanation_prompt = f"Explain the match result for a candidate with skills '{', '.join(matching_skills)}' and missing skills '{', '.join(missing_skills)}' for a job requiring '{', '.join(job_skills)}'. Keep it concise."
            explanation_response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": explanation_prompt}]
            )
            explanation = explanation_response.choices[0].message.content.strip()
            conn.execute("INSERT INTO matches (candidate_id, job_id, match_score, matching_skills, missing_skills) VALUES (?, ?, ?, ?, ?)",
                         (candidate_id, job['id'], match_score, ','.join(matching_skills), ','.join(missing_skills)))
            recommendations.append({
                "job_title": job['title'],
                "match_score": round(match_score, 2),
                "matching_skills": matching_skills,
                "missing_skills": missing_skills,
                "explanation": explanation
            })
        conn.commit()
        conn.close()
        return jsonify(recommendations)
    except Exception as e:
        conn.close()
        return jsonify({"error": f"An error occurred during LLM analysis: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(debug=True)