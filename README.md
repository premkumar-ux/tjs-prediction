# T.J.S. Engineering College - Student Performance Prediction System

Production-ready AI-powered early warning system for student success prediction.

## Features

- **College Branding**: Custom T.J.S. Engineering College banner & logo
- **ML Model**: Random Forest classifier predicting 3 risk levels (Low/Medium/High)
- **Web Interface**: Clean, responsive Flask frontend with modern UI
- **REST API**: `/api/train`, `/api/predict`, `/api/model-info` endpoints
- **CSV Training**: Upload your own student dataset to retrain
- **Sample Data**: Includes template CSV for quick start
- **Docker Support**: Containerized deployment
- **Production Config**: Environment-based settings, logging, health checks

## Quick Start (Local)

### 1. Prerequisites
- Python 3.10+ installed
- Git (optional)

### 2. Setup
```bash
cd tjs-student-prediction
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Add College Assets (Optional)
Place in `static/images/`:
- `tjs-logo.png` — College logo (80×80px, transparent background)
- `tjs-banner.jpg` — College banner (300×80px)

App shows styled placeholders if missing.

### 4. Train Model
```bash
python ml/train_model.py
```
Or use web UI: upload `data/sample_student_data.csv` via "Train Model" section.

### 5. Run Development Server
```bash
python app.py
```
Open **http://localhost:5000**

## Production Deployment

### Option 1: Render (Free, Recommended)
1. Push to GitHub
2. Connect repo at [render.com](https://render.com)
3. **Build Command**: `pip install -r requirements.txt`
4. **Start Command**: `gunicorn --bind 0.0.0.0:$PORT app:app`
5. Add environment variable: `FLASK_ENV=production`

### Option 2: Railway (Free Tier)
1. Connect GitHub repo at [railway.app](https://railway.app)
2. Auto-detects Python, uses `Procfile` or `Dockerfile`

### Option 3: Docker (Any Cloud VPS)
```bash
docker build -t tjs-prediction .
docker run -p 5000:5000 -e FLASK_ENV=production tjs-prediction
```

### Option 4: PythonAnywhere (Free)
1. Upload files via Files tab
2. Create virtualenv, `pip install -r requirements.txt`
3. Configure WSGI file (see below)
4. Reload web app

**WSGI file (`/var/www/yourusername_pythonanywhere_com_wsgi.py`):**
```python
import sys
path = '/home/yourusername/tjs-student-prediction'
if path not in sys.path:
    sys.path.insert(0, path)

os.environ['FLASK_ENV'] = 'production'
from app import app as application
```

## Project Structure

```
tjs-student-prediction/
├── app.py                 # Flask app factory
├── config.py              # Configuration management
├── requirements.txt       # Python dependencies
├── Dockerfile             # Container definition
├── .gitignore             # Git ignore rules
├── README.md              # This file
├── data/
│   └── sample_student_data.csv
├── ml/
│   ├── train_model.py     # Standalone training script
│   ├── model.pkl          # Generated model
│   └── scaler.pkl         # Generated scaler
├── routes/
│   ├── __init__.py
│   ├── main.py            # Web page routes
│   └── api.py             # REST API endpoints
├── static/
│   ├── css/style.css      # TJS-branded styling
│   ├── js/app.js          # Frontend logic
│   └── images/            # Logo & banner (add yours)
└── templates/
    └── index.html         # Main page template
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Main web interface |
| GET | `/health` | Health check |
| GET | `/sample-data` | Download sample CSV |
| POST | `/api/train` | Train model (multipart: `dataset` file) |
| POST | `/api/predict` | Predict risk (JSON with features) |
| GET | `/api/model-info` | Model metadata |

### Prediction Request
```json
{
  "age": 20,
  "gender": 0,
  "parent_education": 2,
  "study_hours": 3.5,
  "attendance": 78,
  "previous_grade": 72,
  "internet_access": 1,
  "extracurricular": 1,
  "family_income": 1
}
```

### Prediction Response
```json
{
  "success": true,
  "prediction": 0,
  "risk_level": "Low Risk",
  "confidence": 92.5,
  "probabilities": {
    "Low Risk": 92.5,
    "Medium Risk": 5.2,
    "High Risk": 2.3
  }
}
```

## CSV Data Format

Required columns:
```
age, gender, parent_education, study_hours, attendance,
previous_grade, internet_access, extracurricular, family_income, target
```

**Encodings:**
| Column | Values |
|--------|--------|
| `gender` | 0=Male, 1=Female |
| `parent_education` | 0=High School, 1=Diploma, 2=Bachelor's, 3=Master's+ |
| `internet_access` | 0=No, 1=Yes |
| `extracurricular` | 0=No, 1=Yes |
| `family_income` | 0=Low, 1=Medium, 2=High |
| `target` | 0=Low Risk, 1=Medium Risk, 2=High Risk |

## Customization

### College Branding
Edit `config.py`:
```python
COLLEGE_NAME = "Your College Name"
COLLEGE_TAGLINE = "Your Tagline"
COLLEGE_LOCATION = "Your Address"
```

### Colors
Edit `static/css/style.css` — CSS variables at top:
```css
--tjs-blue: #1e3a5f;
--tjs-gold: #c8a642;
```

### ML Model
Modify `ml/train_model.py`:
- Change algorithm (XGBoost, LogisticRegression, etc.)
- Adjust hyperparameters
- Add/remove features in `config.py`

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `FLASK_ENV` | `development` | `development`/`production`/`testing` |
| `SECRET_KEY` | auto-generated | Flask secret key |
| `LOG_LEVEL` | `INFO` | Logging level |
| `PORT` | `5000` | Server port |

## Next Steps for Your Project

1. **Collect real data** from college student records
2. **Add features**: semester, department, backlogs, placement status
3. **Improve UI**: charts (Chart.js), student dashboard, admin panel
4. **Add authentication**: faculty login, student portal (Flask-Login)
5. **Database**: Replace CSV with PostgreSQL/SQLite (Flask-SQLAlchemy)
6. **Deploy** to college server or cloud

## License

College project — T.J.S. Engineering College, Thiruvallur