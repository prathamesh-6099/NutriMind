# 🧠 NutriMind — Smart Food Coach

NutriMind is an AI-powered food coaching web app that helps users make better food choices and build healthier eating habits.

## Tech Stack

| Layer     | Technology                     |
| --------- | ------------------------------ |
| Frontend  | React (Firebase Hosting)       |
| Backend   | Python FastAPI (Cloud Run)     |
| Auth      | Firebase Authentication        |
| Database  | Cloud Firestore                |
| AI Engine | Google Gemini API              |

## Project Structure

```
nutrimind-app/
├── backend/          # FastAPI server
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/         # React client
│   ├── src/
│   ├── public/
│   └── .env.example
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- Google Cloud SDK (`gcloud`)
- Firebase CLI (`firebase-tools`)

### Backend Setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
cp .env.example .env         # Fill in your keys
uvicorn main:app --reload
```

### Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env         # Fill in your Firebase config
npm start
```

## Environment Variables

See `backend/.env.example` and `frontend/.env.example` for required variables.

> ⚠️ **Never commit `.env` or `service-account.json` to Git.**

## License

Private — All rights reserved.
