import React, { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import SyntheticResearch from './components/SyntheticResearch.jsx';
import './research/research.css';

createRoot(document.getElementById('research-root')).render(<StrictMode><SyntheticResearch lab /></StrictMode>);
