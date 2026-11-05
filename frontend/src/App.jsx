import { useEffect, useState } from "react";
import "./App.css";

function App() {
  const [project, setProject] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("http://127.0.0.1:8000/api/project")
      .then((response) => {
        if (!response.ok) {
          throw new Error("Backend connection failed");
        }
        return response.json();
      })
      .then((data) => setProject(data))
      .catch((err) => setError(err.message));
  }, []);

  return (
    <main className="app">
      <h1>RentWise Yerevan</h1>
      <p>Smart Rental Price Estimation Platform</p>

      {project ? (
        <div className="card">
          <h2>{project.name}</h2>
          <p>City: {project.city}</p>
          <p>Currency: {project.currency}</p>
          <p>{project.description}</p>
          <span className="status">Backend Connected</span>
        </div>
      ) : error ? (
        <p className="error">{error}</p>
      ) : (
        <p>Connecting to backend...</p>
      )}
    </main>
  );
}

export default App;