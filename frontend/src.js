import axios from 'axios';
import { useState } from 'react';
import './App.css';

const API_URL = 'http://localhost:5000/api';

function App() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [candidateId, setCandidateId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleFileChange = (event) => {
    setSelectedFile(event.target.files[0]);
    setError(null);
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      setError("Please select a file to upload.");
      return;
    }

    setLoading(true);
    const formData = new FormData();
    formData.append("resume", selectedFile);

    try {
      const response = await axios.post(`${API_URL}/upload-resume`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setCandidateId(response.data.candidate_id);
      setError(null);
    } catch (err) {
      setError("Failed to upload resume. Please try again.");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const getRecommendations = async () => {
    if (!candidateId) {
      setError("Please upload a resume first.");
      return;
    }
    setLoading(true);
    try {
      const response = await axios.get(`${API_URL}/recommendations/${candidateId}`);
      setRecommendations(response.data);
      setError(null);
    } catch (err) {
      setError("Failed to get recommendations. Please try again.");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="App">
      <header className="App-header">
        <h1>LLM-Powered Job Portal</h1>
      </header>

      <section className="resume-upload-section">
        <h2>1. Upload Your Resume</h2>
        <input type="file" accept=".pdf" onChange={handleFileChange} />
        <button onClick={handleUpload} disabled={loading}>
          {loading ? 'Uploading...' : 'Upload & Process Resume'}
        </button>
        {error && <p className="error-message">{error}</p>}
        {candidateId && (
          <p>Resume processed successfully. Candidate ID: {candidateId}</p>
        )}
      </section>

      {candidateId && (
        <section className="recommendations-section">
          <h2>2. Get Your Job Recommendations</h2>
          <button onClick={getRecommendations} disabled={loading}>
            {loading ? 'Analyzing...' : 'Get Recommendations'}
          </button>

          {recommendations.length > 0 && (
            <div className="recommendations-list">
              {recommendations.map((rec, index) => (
                <div key={index} className="recommendation-card">
                  <h3>{rec.job_title}</h3>
                  <p>Match Score: <strong>{rec.match_score}%</strong></p>
                  <p><strong>Explanation:</strong> {rec.explanation}</p>
                  <p><strong>Matching Skills:</strong> {rec.matching_skills.join(', ')}</p>
                  <p><strong>Missing Skills:</strong> {rec.missing_skills.join(', ')}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}

export default App;