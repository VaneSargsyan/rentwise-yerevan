# RentWise Yerevan

**A Data-Driven Apartment Rental Analysis Platform for Yerevan, Armenia**

RentWise Yerevan is a full-stack web application designed to help users explore apartment rental prices, analyze neighborhoods, and make more informed rental decisions in Yerevan.

The project combines data analysis, machine learning, geospatial information, and interactive visualizations.

**Project Status:** Under Active Development

## Features

### Apartment Rent Price Prediction

- Experimental machine learning model for estimating monthly apartment rental prices.
- Uses apartment characteristics such as district, area, number of rooms, floor, and condition.
- Built with Python and Scikit-learn.

**Note:** The prediction model is experimental and requires a larger, verified dataset before its estimates can be considered reliable.

### Interactive Location Analysis

- Interactive map powered by Leaflet.
- Apartment location selection.
- Nearest metro station analysis.
- Nearby schools, kindergartens, pharmacies, and universities.

### Rental Market Analysis

- District-level rental price comparisons.
- Market indicators based on WSE.AM and YerevanEstate datasets.
- Interactive price visualizations.
- Preliminary rental price assessment features.

### Multilingual Interface

- Armenian (default)
- English
- Russian

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| Data Analysis | Pandas, NumPy, Matplotlib |
| Machine Learning | Scikit-learn |
| Maps | Leaflet, React Leaflet |
| Version Control | Git, GitHub |

## Project Structure

```text
rentwise-yerevan/
├── automation/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── models/
│   │   └── services/
│   ├── tests/
│   └── requirements.txt
├── data/
│   ├── raw/
│   └── processed/
├── frontend/
│   └── src/
├── ml/
│   └── training/
├── scripts/
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.9 or later, with compatible dependencies
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/VaneSargsyan/rentwise-yerevan.git
cd rentwise-yerevan
```

**Note:** The repository is currently private. Access is required to clone it.

### 2. Backend Setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend URL: `http://127.0.0.1:8000`

Interactive API documentation: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup

Open a new terminal in the project directory:

```bash
cd frontend
npm install
npm run dev
```

Frontend URL: `http://localhost:5173`

**Note:** The backend must be running for API-dependent features. Some analytics and location features require local datasets that are not included in the repository.

## Data and Model Limitations

- Rental listings must be verified before being used for model training.
- Some market and location datasets are excluded from GitHub pending publication-rights review.
- Missing datasets may result in empty analytics responses or unavailable features.
- The trained ML model is not included in the repository and must be generated locally.
- The current prediction pipeline is experimental and requires additional data and evaluation before its estimates can be considered reliable.

## Development Roadmap

- [x] Build the React frontend
- [x] Implement FastAPI endpoints
- [x] Add interactive map functionality
- [x] Implement neighborhood and amenity analysis
- [x] Integrate rental market indicators
- [x] Develop an initial ML prediction pipeline
- [ ] Expand and verify the rental dataset
- [ ] Retrain and evaluate prediction models
- [ ] Complete frontend/backend integration testing
- [ ] Improve error handling and user experience
- [ ] Deploy the application

## Author

**Vane Sargsyan**

- GitHub: https://github.com/VaneSargsyan
- Portfolio: https://vane-portfolio.vercel.app/

## Disclaimer

RentWise Yerevan is an educational and experimental software project. Rental estimates and market indicators are provided for research and informational purposes and should not be treated as verified real-time market valuations.