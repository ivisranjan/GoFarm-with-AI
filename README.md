# 🌾 FarmWise – Intelligent Livestock & Farming Advisory Platform

A full-stack ML-powered web application for Indian farmers. It recommends the best livestock breeds, finds government subsidies and loans, estimates profits, and provides a buy/sell marketplace.

---

## ✅ Features

| Feature              | Description                                                |
| -------------------- | ---------------------------------------------------------- |
| 👤 Auth              | Register/Login with MongoDB                                |
| 🤖 FarmAdvisor       | Enter land, investment, animal → get breed recommendations |
| 📊 Profit Calculator | Annual profit, ROI, break-even for all breeds              |
| 🏛️ Subsidy Finder    | Government schemes with official apply links               |
| 🏦 Loan Schemes      | NABARD, KCC, Mudra, SBI loan info                          |
| 🧬 Breed Ranking     | Best breed for maximum profit with your budget             |
| 🛒 Marketplace       | Buy/sell Cows, Sheep, Goats, Chickens                      |
| 🛡️ Insurance         | Death compensation guide per animal                        |
| 🤖 LLM Advisory      | AI-powered farming tips via LLM API                        |
| 👤 Profile           | Edit profile with location, land info                      |

---

## 🚀 Quick Setup (Step by Step)

### Step 1: Prerequisites

```bash
# Install Python 3.9+
python --version

# Install MongoDB and start it
# Windows: Download MongoDB Community from https://www.mongodb.com/try/download/community
# Ubuntu/Mac:
sudo apt install mongodb    # Ubuntu
brew install mongodb-community  # Mac

# Start MongoDB
sudo systemctl start mongod   # Ubuntu
brew services start mongodb-community  # Mac
```

### Step 2: Clone / Create Project

```bash
# Navigate to project folder
cd farmer_app
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

Or manually:

```bash
pip install flask flask-cors pymongo werkzeug requests numpy scikit-learn joblib python-dotenv
```

### Step 4: Configure Environment

Edit `.env` file:

```
WEBUI_BASE_URL=https://chat.ivislabs.in/api
API_KEY=sk-39e043f189674b48b05c4b622aebafb1
DEFAULT_MODEL=llama3.2-vision:latest
SECRET_KEY=your-secret-key-here
MONGO_URI=mongodb://localhost:27017/
```

### Step 5: Train ML Model

```bash
python train_model.py
```

Expected output:

```
✅ Generated 5000 training samples
✅ Models saved to ./models/
   Classifier accuracy: ~85%
```

### Step 6: Start the Application

```bash
python app.py
```

Open browser: **http://localhost:5000**

---

## 📁 Project Structure

```
farmer_app/
├── app.py                  # Main Flask application
├── train_model.py          # ML model training script
├── requirements.txt        # Python dependencies
├── .env                    # Environment variables
├── models/                 # Trained ML models (auto-created)
│   ├── currency_model.pkl
│   ├── scaler.pkl
│   ├── profit_regressor.pkl
│   └── metadata.json
├── templates/              # HTML templates
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── advisor.html        # Main analysis page
│   ├── marketplace.html
│   └── profile.html
├── static/                 # CSS/JS assets
└── uploads/                # File uploads
```

---

## 🐄 Supported Animals & Breeds

### Cow / Buffalo (5 breeds)

- HF Cross, Jersey Cross, Sahiwal, Gir, Murrah Buffalo

### Sheep (5 breeds)

- Deccani, Nellore, Mandya, Bellary, Marwari

### Goat (5 breeds)

- Black Bengal, Boer Cross, Sirohi, Barbari, Jamunapari

### Chicken / Poultry (5 breeds)

- Broiler, Layer (BV-300), Kadaknath, Aseel, Vanaraja

---

## 🏛️ Government Schemes Covered

- National Livestock Mission (NLM)
- DEDS – Dairy Entrepreneurship Development Scheme
- Rashtriya Gokul Mission
- Kisan Credit Card (KCC) for Animal Husbandry
- NABARD Animal Husbandry Loans
- Mudra Loans (Shishu/Kishor/Tarun)
- PMEGP Poultry Scheme
- State-specific schemes (Karnataka, Tamil Nadu, AP, Maharashtra)
- Livestock Insurance Scheme (LIS) for death compensation

---

## 🧰 Troubleshooting

**MongoDB not connecting:**

```bash
# Check MongoDB status
sudo systemctl status mongod

# Start MongoDB manually
mongod --dbpath /data/db
```

**LLM API not responding:**

- The app falls back to rule-based advisory automatically
- Check your API_KEY in .env

**Port already in use:**

```bash
# Change port in app.py last line:
app.run(debug=True, host='0.0.0.0', port=5001)
```

---

## 📞 Government Helplines

| Service                 | Number        |
| ----------------------- | ------------- |
| DAHD Livestock Helpline | 1800-180-1551 |
| Kisan Call Centre       | 1800-180-1551 |
| NABARD                  | 1800-22-3021  |
| PM Kisan                | 155261        |
| RBI (Currency)          | 14440         |

---

## 🔒 MongoDB Compass Connection

Open MongoDB Compass and connect to:

```
mongodb://localhost:27017
```

Database: `farmwise_db`
Collections:

- `users` – registered farmers
- `animals_marketplace` – buy/sell listings
- `farmer_queries` – advisory history
