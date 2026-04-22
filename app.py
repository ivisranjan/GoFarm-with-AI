"""
FarmWise - Intelligent Livestock & Farming Advisory Platform
Main Flask Application
"""

import os
import re
import json
import logging
import uuid
import requests
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
from bson import ObjectId
import joblib

# ── App setup ─────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "farmwise-secret-key-2024")
CORS(app)

# ── MongoDB Setup ─────────────────────────────────────────────────────────────
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
try:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    client.server_info()
    db = client["farmwise_db"]
    users_col = db["users"]
    animals_col = db["animals_marketplace"]
    queries_col = db["farmer_queries"]
    logger.info("✅ MongoDB connected!")
except Exception as e:
    logger.error(f"❌ MongoDB connection failed: {e}")
    db = None
    users_col = None
    animals_col = None
    queries_col = None

# ── API Config (from reference) ───────────────────────────────────────────────
WEBUI_BASE_URL = os.getenv("WEBUI_BASE_URL", "https://chat.ivislabs.in/api")
API_KEY        = os.getenv("API_KEY", "sk-44371278273c49fc97847b5e5166bca1")
DEFAULT_MODEL  = os.getenv("DEFAULT_MODEL", "llama3.2-vision:latest")

# ── Knowledge Base ────────────────────────────────────────────────────────────
ANIMAL_BREEDS = {
    "cow": {
        "breeds": [
            {"name": "HF Cross (Holstein Friesian)", "avg_milk_litre_day": 20, "cost": 45000, "annual_profit": 85000, "climate": "all", "feed_cost_monthly": 3500},
            {"name": "Jersey Cross", "avg_milk_litre_day": 16, "cost": 35000, "annual_profit": 68000, "climate": "all", "feed_cost_monthly": 3000},
            {"name": "Sahiwal", "avg_milk_litre_day": 10, "cost": 30000, "annual_profit": 45000, "climate": "hot", "feed_cost_monthly": 2500},
            {"name": "Gir", "avg_milk_litre_day": 12, "cost": 40000, "annual_profit": 55000, "climate": "hot", "feed_cost_monthly": 2800},
            {"name": "Murrah Buffalo", "avg_milk_litre_day": 14, "cost": 55000, "annual_profit": 75000, "climate": "all", "feed_cost_monthly": 4000},
        ],
        "subsidy_schemes": [
            {"name": "National Livestock Mission (NLM)", "amount": "50% subsidy on breed purchase (up to ₹2 lakh)", "url": "https://nlm.udyamimitra.in/"},
            {"name": "DEDS - Dairy Entrepreneurship Development Scheme", "amount": "25% back-ended subsidy", "url": "https://www.nabard.org/content1.aspx?id=590"},
            {"name": "Rashtriya Gokul Mission", "amount": "Subsidy on indigenous breed purchase", "url": "https://dahd.nic.in/schemes/schemes-cattle-and-buffalo/rashtriya-gokul-mission"},
        ],
        "loan_schemes": [
            {"name": "Kisan Credit Card (KCC) for Animal Husbandry", "amount": "Up to ₹3 lakh @ 4% interest", "url": "https://www.nabard.org/content1.aspx?id=591"},
            {"name": "NABARD Animal Husbandry Loan", "amount": "Up to ₹10 lakh", "url": "https://www.nabard.org/"},
            {"name": "SBI Livestock Loan", "amount": "Up to ₹50,000 per animal", "url": "https://sbi.co.in/web/agri-rural/agriculture-banking/animal-husbandry"},
        ],
        "compensation": {
            "scheme": "Livestock Insurance Scheme (LIS)",
            "amount": "Market value of animal (50-100% coverage)",
            "premium": "1.5–3% of animal value annually",
            "url": "https://dahd.nic.in/schemes/livestock-health-and-disease-control/livestock-insurance-scheme",
            "helpline": "1800-180-1551"
        }
    },
    "sheep": {
        "breeds": [
            {"name": "Deccani", "wool_kg_year": 1.5, "meat_kg": 30, "cost": 5000, "annual_profit": 12000, "climate": "hot", "feed_cost_monthly": 600},
            {"name": "Nellore", "wool_kg_year": 1.0, "meat_kg": 40, "cost": 7000, "annual_profit": 18000, "climate": "hot", "feed_cost_monthly": 700},
            {"name": "Mandya (Bandur)", "wool_kg_year": 1.2, "meat_kg": 28, "cost": 6000, "annual_profit": 14000, "climate": "all", "feed_cost_monthly": 650},
            {"name": "Bellary", "wool_kg_year": 2.0, "meat_kg": 32, "cost": 6500, "annual_profit": 15000, "climate": "hot", "feed_cost_monthly": 680},
            {"name": "Marwari", "wool_kg_year": 2.5, "meat_kg": 25, "cost": 5500, "annual_profit": 13000, "climate": "arid", "feed_cost_monthly": 550},
        ],
        "subsidy_schemes": [
            {"name": "National Livestock Mission - Small Ruminant", "amount": "50% subsidy up to ₹50,000", "url": "https://nlm.udyamimitra.in/"},
            {"name": "State Sheep Development Corporation Schemes", "amount": "Varies by state (30-50% subsidy)", "url": "https://dahd.nic.in/"},
        ],
        "loan_schemes": [
            {"name": "KCC for Sheep Farming", "amount": "Up to ₹1.6 lakh per cycle @ 7%", "url": "https://www.nabard.org/"},
            {"name": "NABARD Sheep & Goat Loan", "amount": "Up to ₹5 lakh", "url": "https://www.nabard.org/"},
        ],
        "compensation": {
            "scheme": "Livestock Insurance Scheme",
            "amount": "Market value (₹3,000–₹8,000 per animal)",
            "premium": "1.5% of animal value",
            "url": "https://dahd.nic.in/schemes/livestock-health-and-disease-control/livestock-insurance-scheme",
            "helpline": "1800-180-1551"
        }
    },
    "goat": {
        "breeds": [
            {"name": "Black Bengal", "kids_per_year": 3, "meat_kg": 15, "cost": 6000, "annual_profit": 20000, "climate": "all", "feed_cost_monthly": 500},
            {"name": "Boer Cross", "kids_per_year": 2, "meat_kg": 35, "cost": 12000, "annual_profit": 35000, "climate": "all", "feed_cost_monthly": 900},
            {"name": "Sirohi", "kids_per_year": 2, "meat_kg": 25, "cost": 8000, "annual_profit": 25000, "climate": "arid", "feed_cost_monthly": 700},
            {"name": "Barbari", "kids_per_year": 3, "meat_kg": 18, "cost": 7000, "annual_profit": 22000, "climate": "all", "feed_cost_monthly": 600},
            {"name": "Jamunapari", "milk_litre_day": 2.5, "meat_kg": 20, "cost": 9000, "annual_profit": 28000, "climate": "all", "feed_cost_monthly": 750},
        ],
        "subsidy_schemes": [
            {"name": "NLM Goat Development", "amount": "33-50% subsidy on unit cost", "url": "https://nlm.udyamimitra.in/"},
            {"name": "RKVY Goat Farming Scheme", "amount": "State-wise subsidies up to 40%", "url": "https://rkvy.nic.in/"},
        ],
        "loan_schemes": [
            {"name": "Mudra Loan (Kishor/Shishu) for Goat Farming", "amount": "Up to ₹10 lakh", "url": "https://www.mudra.org.in/"},
            {"name": "KCC Animal Husbandry", "amount": "Up to ₹3 lakh @ 4%", "url": "https://www.nabard.org/"},
        ],
        "compensation": {
            "scheme": "Livestock Insurance Scheme",
            "amount": "Market value (₹5,000–₹12,000 per animal)",
            "premium": "1.5–3%",
            "url": "https://dahd.nic.in/schemes/livestock-health-and-disease-control/livestock-insurance-scheme",
            "helpline": "1800-180-1551"
        }
    },
    "chicken": {
        "breeds": [
            {"name": "Broiler (Commercial)", "weight_kg_42days": 2.5, "cost_per_bird": 40, "sale_price_per_kg": 90, "annual_profit_per_1000": 120000, "climate": "all", "feed_cost_per_bird": 120},
            {"name": "Layer Hen (BV-300)", "eggs_per_year": 300, "cost_per_bird": 100, "egg_price": 6, "annual_profit_per_1000": 90000, "climate": "all", "feed_cost_per_bird": 250},
            {"name": "Kadaknath (Black Chicken)", "weight_kg": 1.5, "cost_per_bird": 150, "premium_price_kg": 700, "annual_profit_per_1000": 250000, "climate": "all", "feed_cost_per_bird": 180},
            {"name": "Aseel (Desi Fighter)", "weight_kg": 2, "cost_per_bird": 500, "premium_price_kg": 500, "annual_profit_per_1000": 200000, "climate": "hot", "feed_cost_per_bird": 200},
            {"name": "Vanaraja (Backyard)", "eggs_per_year": 180, "weight_kg": 2, "cost_per_bird": 50, "annual_profit_per_1000": 75000, "climate": "all", "feed_cost_per_bird": 150},
        ],
        "subsidy_schemes": [
            {"name": "National Livestock Mission Poultry", "amount": "25-33% subsidy on project cost", "url": "https://nlm.udyamimitra.in/"},
            {"name": "PMEGP Poultry Scheme", "amount": "15-35% margin money subsidy", "url": "https://www.kviconline.gov.in/pmegpeportal/"},
            {"name": "State Poultry Development Schemes", "amount": "Varies by state", "url": "https://dahd.nic.in/"},
        ],
        "loan_schemes": [
            {"name": "NABARD Poultry Loan", "amount": "Up to ₹25 lakh", "url": "https://www.nabard.org/content1.aspx?id=591"},
            {"name": "SBI Poultry Plus Scheme", "amount": "Up to ₹5 crore", "url": "https://sbi.co.in/"},
            {"name": "Mudra Loan for Poultry", "amount": "Up to ₹10 lakh", "url": "https://www.mudra.org.in/"},
        ],
        "compensation": {
            "scheme": "Poultry Insurance / State Compensation",
            "amount": "Market value per bird on disease outbreak",
            "premium": "Variable",
            "url": "https://dahd.nic.in/schemes/livestock-health-and-disease-control",
            "helpline": "1800-180-1551"
        }
    },
    "pig": {
    "breeds": [
        {
            "name": "Large White Yorkshire",
            "avg_weight_kg_8months": 95,
            "cost": 12000,
            "annual_profit": 45000,
            "climate": "all",
            "feed_cost_monthly": 2200,
            "litter_size": 10
        },
        {
            "name": "Landrace",
            "avg_weight_kg_8months": 100,
            "cost": 13000,
            "annual_profit": 48000,
            "climate": "cool",
            "feed_cost_monthly": 2300,
            "litter_size": 11
        },
        {
            "name": "Duroc",
            "avg_weight_kg_8months": 105,
            "cost": 15000,
            "annual_profit": 52000,
            "climate": "all",
            "feed_cost_monthly": 2400,
            "litter_size": 9
        },
        {
            "name": "Hampshire",
            "avg_weight_kg_8months": 90,
            "cost": 14000,
            "annual_profit": 46000,
            "climate": "cool",
            "feed_cost_monthly": 2250,
            "litter_size": 8
        },
        {
            "name": "Desi / Local Pig",
            "avg_weight_kg_8months": 70,
            "cost": 7000,
            "annual_profit": 30000,
            "climate": "hot",
            "feed_cost_monthly": 1600,
            "litter_size": 7
        },
        {
            "name": "Ghungroo (Indian Breed)",
            "avg_weight_kg_8months": 85,
            "cost": 10000,
            "annual_profit": 40000,
            "climate": "hot",
            "feed_cost_monthly": 2000,
            "litter_size": 12
        }
    ],

    "subsidy_schemes": [
        {
            "name": "National Livestock Mission (Pig Farming)",
            "amount": "40–50% subsidy on piggery unit",
            "url": "https://nlm.udyamimitra.in/"
        },
        {
            "name": "NABARD Piggery Development Scheme",
            "amount": "25–33% subsidy for SC/ST & small farmers",
            "url": "https://www.nabard.org/"
        },
        {
            "name": "State Animal Husbandry Pig Farming Subsidy",
            "amount": "Up to ₹1.5 lakh for pig unit",
            "url": "https://dahd.nic.in/"
        }
    ],

    "loan_schemes": [
        {
            "name": "Kisan Credit Card (Animal Husbandry)",
            "amount": "Up to ₹2 lakh for pig farming",
            "url": "https://www.nabard.org/content1.aspx?id=591"
        },
        {
            "name": "NABARD Piggery Loan",
            "amount": "Up to ₹5 lakh",
            "url": "https://www.nabard.org/"
        },
        {
            "name": "SBI Livestock Pig Farming Loan",
            "amount": "₹10,000–₹15,000 per pig",
            "url": "https://sbi.co.in/"
        }
    ],

    "compensation": {
        "scheme": "Livestock Insurance Scheme (Pig)",
        "amount": "50–80% of pig value coverage",
        "premium": "2–3% annually",
        "url": "https://dahd.nic.in/schemes/livestock-insurance-scheme",
        "helpline": "1800-180-1551"
    }
},
"silkworm": {
    "breeds": [
        {
            "name": "Mulberry Silkworm (Bombyx mori) - Crossbreed",
            "cocoon_yield_per_cycle_kg": 65,
            "rearing_duration_days": 30,
            "cost": 12000,
            "annual_profit": 90000,
            "climate": "moderate",
            "feed_cost_monthly": 4000,
            "cycles_per_year": 5
        },
        {
            "name": "Bivoltine Hybrid",
            "cocoon_yield_per_cycle_kg": 75,
            "rearing_duration_days": 28,
            "cost": 15000,
            "annual_profit": 120000,
            "climate": "cool",
            "feed_cost_monthly": 4500,
            "cycles_per_year": 5
        },
        {
            "name": "Multivoltine (PM x CSR2)",
            "cocoon_yield_per_cycle_kg": 55,
            "rearing_duration_days": 25,
            "cost": 10000,
            "annual_profit": 75000,
            "climate": "hot",
            "feed_cost_monthly": 3500,
            "cycles_per_year": 6
        },
        {
            "name": "CSR2 x CSR4 Hybrid",
            "cocoon_yield_per_cycle_kg": 80,
            "rearing_duration_days": 30,
            "cost": 16000,
            "annual_profit": 135000,
            "climate": "moderate",
            "feed_cost_monthly": 4800,
            "cycles_per_year": 5
        },
        {
            "name": "Eri Silkworm",
            "cocoon_yield_per_cycle_kg": 40,
            "rearing_duration_days": 32,
            "cost": 9000,
            "annual_profit": 60000,
            "climate": "all",
            "feed_cost_monthly": 3000,
            "cycles_per_year": 5
        }
    ],

    "subsidy_schemes": [
        {
            "name": "Silk Samagra Scheme",
            "amount": "40–50% subsidy for sericulture farmers",
            "url": "https://csb.gov.in/"
        },
        {
            "name": "National Sericulture Project",
            "amount": "Subsidy for rearing house & equipment",
            "url": "https://sericulture.karnataka.gov.in/"
        },
        {
            "name": "State Sericulture Department Subsidy",
            "amount": "Up to ₹1 lakh for silkworm farming",
            "url": "https://dahd.nic.in/"
        }
    ],

    "loan_schemes": [
        {
            "name": "Kisan Credit Card for Sericulture",
            "amount": "Up to ₹2 lakh",
            "url": "https://www.nabard.org/"
        },
        {
            "name": "NABARD Sericulture Loan",
            "amount": "Up to ₹5 lakh",
            "url": "https://www.nabard.org/"
        },
        {
            "name": "SBI Agri Sericulture Loan",
            "amount": "Based on land & mulberry cultivation",
            "url": "https://sbi.co.in/"
        }
    ],

    "compensation": {
        "scheme": "Sericulture Crop Insurance",
        "amount": "Coverage for cocoon crop loss",
        "premium": "2% of crop value",
        "url": "https://csb.gov.in/",
        "helpline": "1800-102-8818"
    }
},
"fish": {
    "breeds": [
        {
            "name": "Rohu",
            "growth_period_months": 10,
            "avg_weight_kg": 1.5,
            "cost": 3,
            "annual_profit": 85000,
            "climate": "all",
            "feed_cost_monthly": 5000,
            "stock_density_per_acre": 4000
        },
        {
            "name": "Catla",
            "growth_period_months": 8,
            "avg_weight_kg": 2.0,
            "cost": 4,
            "annual_profit": 95000,
            "climate": "all",
            "feed_cost_monthly": 5500,
            "stock_density_per_acre": 3000
        },
        {
            "name": "Mriga (Mrigal)",
            "growth_period_months": 10,
            "avg_weight_kg": 1.2,
            "cost": 3,
            "annual_profit": 70000,
            "climate": "all",
            "feed_cost_monthly": 4800,
            "stock_density_per_acre": 3500
        },
        {
            "name": "Tilapia",
            "growth_period_months": 6,
            "avg_weight_kg": 0.8,
            "cost": 2,
            "annual_profit": 110000,
            "climate": "hot",
            "feed_cost_monthly": 6000,
            "stock_density_per_acre": 6000
        },
        {
            "name": "Pangasius",
            "growth_period_months": 7,
            "avg_weight_kg": 1.2,
            "cost": 5,
            "annual_profit": 125000,
            "climate": "all",
            "feed_cost_monthly": 6500,
            "stock_density_per_acre": 5000
        },
        {
            "name": "Common Carp",
            "growth_period_months": 9,
            "avg_weight_kg": 1.0,
            "cost": 3,
            "annual_profit": 80000,
            "climate": "all",
            "feed_cost_monthly": 5000,
            "stock_density_per_acre": 4000
        }
    ],

    "subsidy_schemes": [
        {
            "name": "Pradhan Mantri Matsya Sampada Yojana (PMMSY)",
            "amount": "40–60% subsidy for fish farming",
            "url": "https://pmmsy.dof.gov.in/"
        },
        {
            "name": "Blue Revolution Scheme",
            "amount": "Subsidy for pond construction & seed",
            "url": "https://dof.gov.in/"
        },
        {
            "name": "State Fisheries Department Subsidy",
            "amount": "Up to ₹2 lakh for fish pond",
            "url": "https://dahd.nic.in/"
        }
    ],

    "loan_schemes": [
        {
            "name": "Kisan Credit Card for Fisheries",
            "amount": "Up to ₹2 lakh",
            "url": "https://www.nabard.org/"
        },
        {
            "name": "NABARD Fisheries Loan",
            "amount": "Up to ₹10 lakh",
            "url": "https://www.nabard.org/"
        },
        {
            "name": "SBI Fish Farming Loan",
            "amount": "Loan for pond + seed + feed",
            "url": "https://sbi.co.in/"
        }
    ],

    "compensation": {
        "scheme": "Fisheries Insurance Scheme",
        "amount": "Coverage for fish mortality & pond loss",
        "premium": "2–3% annually",
        "url": "https://pmmsy.dof.gov.in/",
        "helpline": "1800-425-1660"
    }
}
}

STATE_SPECIFIC_SUBSIDIES = {
    "karnataka": ["KSDB (Karnataka State Dairy Board) schemes", "Dr. B.R. Ambedkar SC/ST Farmer scheme"],
    "tamil_nadu": ["TANUVAS Farmer Support", "Tamil Nadu Livestock Development Agency schemes"],
    "andhra_pradesh": ["AP Livestock Development Agency", "YSR Pashu Seva scheme"],
    "maharashtra": ["Maharashtra Animal Husbandry Development schemes", "Gopalan Yojana"],
    "default": ["PM Kisan", "National Livestock Mission", "NABARD schemes"]
}

# ── Auth Decorator ─────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated

# ── ML Profit Prediction ───────────────────────────────────────────────────────
def calculate_profit_estimate(animal_type, breed_name, land_size, investment, num_animals=None):
    """Calculate estimated annual profit based on breed and inputs"""
    animal_data = ANIMAL_BREEDS.get(animal_type, {})
    breeds = animal_data.get("breeds", [])
    
    breed_info = next((b for b in breeds if b["name"] == breed_name), breeds[0] if breeds else {})
    if not breed_info:
        return {}

    animal_cost = breed_info.get("cost", 10000)
    if num_animals is None:
        num_animals = max(1, int(investment * 0.6 / animal_cost))
    
    monthly_feed = breed_info.get("feed_cost_monthly", 1000) * num_animals
    infra_cost = investment * 0.3
    annual_expense = monthly_feed * 12 + infra_cost
    annual_revenue = breed_info.get("annual_profit", 30000) * num_animals
    net_profit = annual_revenue - annual_expense
    
    roi = (net_profit / investment * 100) if investment > 0 else 0
    
    return {
        "num_animals": num_animals,
        "annual_revenue": round(annual_revenue),
        "annual_expense": round(annual_expense),
        "net_profit": round(net_profit),
        "roi_percent": round(roi, 1),
        "monthly_income": round(net_profit / 12),
        "break_even_months": round(investment / (net_profit / 12)) if net_profit > 0 else "N/A",
        "breed_details": breed_info
    }

def get_best_breed_recommendation(animal_type, investment, land_size, location=""):
    """Find the best breed for maximum profit"""
    animal_data = ANIMAL_BREEDS.get(animal_type, {})
    breeds = animal_data.get("breeds", [])
    
    results = []
    for breed in breeds:
        animal_cost = breed.get("cost", 10000)
        num_animals = max(1, int(investment * 0.6 / animal_cost))
        monthly_feed = breed.get("feed_cost_monthly", 1000) * num_animals
        annual_expense = monthly_feed * 12 + investment * 0.3
        annual_revenue = breed.get("annual_profit", 30000) * num_animals
        net_profit = annual_revenue - annual_expense
        roi = (net_profit / investment * 100) if investment > 0 else 0
        
        results.append({
            "breed": breed["name"],
            "num_animals": num_animals,
            "net_profit": round(net_profit),
            "roi": round(roi, 1),
            "details": breed
        })
    
    results.sort(key=lambda x: x["net_profit"], reverse=True)
    return results

# ── LLM FarmAdvisory ───────────────────────────────────────────────────────────
def get_ai_advisory(animal_type, breed_name, land_size, investment, location, profit_data):
    """Get LLM-powered farming advisory"""
    try:
        prompt = f"""You are an expert Indian livestock farming advisor. A farmer wants guidance.

Farmer Details:
- Animal: {animal_type.title()}
- Selected Breed: {breed_name}
- Land: {land_size} acres
- Investment: ₹{investment:,}
- Location: {location or 'India'}
- Estimated Annual Profit: ₹{profit_data.get('net_profit', 0):,}
- Number of Animals: {profit_data.get('num_animals', 0)}

Provide a concise advisory (under 200 words) covering:
1. Why this breed suits their investment and land
2. 3 key tips for maximum yield/profit with this breed
3. Best season to start
4. One common disease to watch out for and prevention
5. Nearest market/mandi tip for selling

Be specific to Indian farming context. Use simple language."""

        resp = requests.post(
            f"{WEBUI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={
                "model": DEFAULT_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 400,
                "temperature": 0.4,
            },
            timeout=30
        )

        if resp.status_code == 200:
            data = resp.json()
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            if text.strip():
                return text.strip()

    except Exception as e:
        logger.warning(f"LLM advisory failed: {e}")

    # Fallback advice
    return f"""Based on your investment of ₹{investment:,} for {breed_name} {animal_type} farming on {land_size} acres:

✅ Getting Started: Ensure proper shelter (shaded area, ventilation) before purchasing animals.
💊 Health: Vaccinate all animals within first week — consult local veterinarian.
🌾 Feed: Maintain 60% green fodder + 40% dry fodder for optimal growth.
📈 Profit Tip: Join the nearest farmer producer organization (FPO) for better market rates.
📞 Helpline: DAHD Toll Free: 1800-180-1551 | Kisan Call Centre: 1800-180-1551"""

def get_subsidy_advisory(animal_type, location, investment):
    """Get AI-powered subsidy information"""
    try:
        prompt = f"""List the top 5 government subsidies and 3 loan schemes available for {animal_type} farming in {location or 'India'} for an investment of ₹{investment:,}.

For each scheme provide:
- Scheme name
- Subsidy/loan amount  
- Eligibility
- Official website URL

Focus on 2024 active schemes. Be concise and accurate."""

        resp = requests.post(
            f"{WEBUI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={
                "model": DEFAULT_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 500,
                "temperature": 0.3,
            },
            timeout=30
        )

        if resp.status_code == 200:
            data = resp.json()
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            if text.strip():
                return text.strip()
    except Exception as e:
        logger.warning(f"Subsidy LLM failed: {e}")
    
    return None

# ── Routes: Auth ──────────────────────────────────────────────────────────────
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login_page'))

@app.route('/register')
def register_page():
    return render_template('register.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/api/register', methods=['POST'])
def api_register():
    if users_col is None:
        return jsonify({"error": "Database not connected"}), 500
    
    data = request.get_json()
    username = data.get('username', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    confirm = data.get('confirm_password', '')

    if not all([username, email, password, confirm]):
        return jsonify({"error": "All fields are required"}), 400
    if password != confirm:
        return jsonify({"error": "Passwords do not match"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
        return jsonify({"error": "Invalid email address"}), 400
    if users_col.find_one({"email": email}):
        return jsonify({"error": "Email already registered"}), 400

    user = {
        "username": username,
        "email": email,
        "password": generate_password_hash(password),
        "created_at": datetime.utcnow(),
        "profile": {
            "phone": "",
            "state": "",
            "district": "",
            "total_land": 0,
            "animals_owned": []
        }
    }
    result = users_col.insert_one(user)
    return jsonify({"success": True, "message": "Registration successful! Please login."})

@app.route('/api/login', methods=['POST'])
def api_login():
    if users_col is None:
        return jsonify({"error": "Database not connected"}), 500
    
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    user = users_col.find_one({"email": email})
    if not user or not check_password_hash(user['password'], password):
        return jsonify({"error": "Invalid email or password"}), 401

    session['user_id'] = str(user['_id'])
    session['username'] = user['username']
    session['email'] = user['email']
    return jsonify({"success": True, "username": user['username']})

@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({"success": True})

# ── Routes: Pages ─────────────────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', username=session.get('username'))

@app.route('/advisor')
@login_required
def advisor_page():
    return render_template('advisor.html', username=session.get('username'))

@app.route('/marketplace')
@login_required
def marketplace_page():
    return render_template('marketplace.html', username=session.get('username'))

@app.route('/profile')
@login_required
def profile_page():
    if users_col is None:
        return render_template('profile.html', user={}, username=session.get('username'))
    user = users_col.find_one({"_id": ObjectId(session['user_id'])})
    if user:
        user['_id'] = str(user['_id'])
        user.pop('password', None)
    return render_template('profile.html', user=user or {}, username=session.get('username'))

# ── Routes: API ───────────────────────────────────────────────────────────────
@app.route('/api/analyze', methods=['POST'])
@login_required
def analyze():
    data = request.get_json()
    land_size = float(data.get('land_size', 1))
    location = data.get('location', 'India')
    investment = float(data.get('investment', 50000))
    animal_type = data.get('animal', 'cow').lower()
    state = data.get('state', '').lower().replace(' ', '_')

    if animal_type not in ANIMAL_BREEDS:
        return jsonify({"error": "Unsupported animal type"}), 400

    animal_data = ANIMAL_BREEDS[animal_type]
    
    # Get breed recommendations
    breed_recommendations = get_best_breed_recommendation(animal_type, investment, land_size, location)
    best_breed = breed_recommendations[0] if breed_recommendations else {}
    
    # Profit estimates for all breeds
    all_estimates = []
    for br in breed_recommendations:
        est = calculate_profit_estimate(animal_type, br['breed'], land_size, investment)
        all_estimates.append({
            "breed": br['breed'],
            "num_animals": est.get('num_animals', 0),
            "net_profit": est.get('net_profit', 0),
            "roi": est.get('roi_percent', 0),
            "monthly_income": est.get('monthly_income', 0),
            "break_even": est.get('break_even_months', 'N/A'),
            "details": br.get('details', {})
        })

    # Best breed details
    best_estimate = calculate_profit_estimate(
        animal_type, best_breed.get('breed', ''), land_size, investment
    ) if best_breed else {}

    # Subsidies & loans
    subsidies = animal_data.get("subsidy_schemes", [])
    loans = animal_data.get("loan_schemes", [])
    compensation = animal_data.get("compensation", {})
    
    # State subsidies
    state_subsidies = STATE_SPECIFIC_SUBSIDIES.get(state, STATE_SPECIFIC_SUBSIDIES['default'])
    
    # Farmadvisory
    ai_advice = get_ai_advisory(
        animal_type, best_breed.get('breed', ''), land_size, investment, location, best_estimate
    )
    
    # Farmsubsidy advisory
    ai_subsidy = get_subsidy_advisory(animal_type, location, investment)

    # Save query to DB
    if queries_col is not None:
        queries_col.insert_one({
            "user_id": session.get('user_id'),
            "animal": animal_type,
            "land_size": land_size,
            "investment": investment,
            "location": location,
            "best_breed": best_breed.get('breed', ''),
            "timestamp": datetime.utcnow()
        })

    return jsonify({
        "animal": animal_type,
        "location": location,
        "land_size": land_size,
        "investment": investment,
        "best_breed": best_breed.get('breed', ''),
        "best_estimate": best_estimate,
        "all_breeds": all_estimates,
        "subsidies": subsidies,
        "loans": loans,
        "compensation": compensation,
        "state_subsidies": state_subsidies,
        "ai_advice": ai_advice,
        "ai_subsidy_info": ai_subsidy,
        "timestamp": datetime.utcnow().isoformat()
    })

# ── Marketplace Routes ────────────────────────────────────────────────────────
@app.route('/api/marketplace/list', methods=['GET'])
@login_required
def list_animals():
    if animals_col is None:
        return jsonify({"animals": [], "error": "DB not connected"})
    
    filter_type = request.args.get('type', '')
    query = {"status": "available"}
    if filter_type:
        query["animal_type"] = filter_type
    
    animals = list(animals_col.find(query).sort("created_at", -1).limit(50))
    for a in animals:
        a['_id'] = str(a['_id'])
    return jsonify({"animals": animals})

@app.route('/api/marketplace/sell', methods=['POST'])
@login_required
def sell_animal():
    if animals_col is None:
        return jsonify({"error": "DB not connected"}), 500
    
    data = request.get_json()
    listing = {
        "seller_id": session['user_id'],
        "seller_name": session['username'],
        "animal_type": data.get('animal_type', ''),
        "breed": data.get('breed', ''),
        "age_months": data.get('age_months', 0),
        "gender": data.get('gender', ''),
        "price": data.get('price', 0),
        "location": data.get('location', ''),
        "description": data.get('description', ''),
        "contact": data.get('contact', ''),
        "status": "available",
        "created_at": datetime.utcnow()
    }
    result = animals_col.insert_one(listing)
    return jsonify({"success": True, "listing_id": str(result.inserted_id)})

@app.route('/api/marketplace/buy/<listing_id>', methods=['POST'])
@login_required
def buy_animal(listing_id):
    if animals_col is None:
        return jsonify({"error": "DB not connected"}), 500
    
    listing = animals_col.find_one({"_id": ObjectId(listing_id)})
    if not listing:
        return jsonify({"error": "Listing not found"}), 404
    if listing.get('seller_id') == session['user_id']:
        return jsonify({"error": "You cannot buy your own listing"}), 400
    
    return jsonify({
        "success": True,
        "seller_contact": listing.get('contact', 'Contact via platform'),
        "seller_name": listing.get('seller_name', ''),
        "message": "Contact seller to complete transaction",
        "listing": {k: str(v) if k == '_id' else v for k, v in listing.items()}
    })

@app.route('/api/marketplace/my-listings', methods=['GET'])
@login_required
def my_listings():
    if animals_col is None:
        return jsonify({"listings": []})
    
    listings = list(animals_col.find({"seller_id": session['user_id']}).sort("created_at", -1))
    for l in listings:
        l['_id'] = str(l['_id'])
    return jsonify({"listings": listings})

@app.route('/api/marketplace/delete/<listing_id>', methods=['DELETE'])
@login_required
def delete_listing(listing_id):
    if animals_col is None:
        return jsonify({"error": "DB not connected"}), 500
    
    result = animals_col.delete_one({"_id": ObjectId(listing_id), "seller_id": session['user_id']})
    if result.deleted_count == 0:
        return jsonify({"error": "Listing not found or unauthorized"}), 404
    return jsonify({"success": True})

# ── Profile Routes ─────────────────────────────────────────────────────────────
@app.route('/api/profile/update', methods=['POST'])
@login_required
def update_profile():
    if users_col is None:
        return jsonify({"error": "DB not connected"}), 500
    
    data = request.get_json()
    update = {
        "profile.phone": data.get('phone', ''),
        "profile.state": data.get('state', ''),
        "profile.district": data.get('district', ''),
        "profile.total_land": float(data.get('total_land', 0)),
    }
    users_col.update_one({"_id": ObjectId(session['user_id'])}, {"$set": update})
    return jsonify({"success": True, "message": "Profile updated!"})

@app.route('/api/profile/history', methods=['GET'])
@login_required
def query_history():
    if queries_col is None:
        return jsonify({"history": []})
    
    history = list(queries_col.find({"user_id": session['user_id']}).sort("timestamp", -1).limit(10))
    for h in history:
        h['_id'] = str(h['_id'])
        h['timestamp'] = h['timestamp'].isoformat() if isinstance(h['timestamp'], datetime) else str(h['timestamp'])
    return jsonify({"history": history})

@app.route('/api/animals/info', methods=['GET'])
def animals_info():
    """Return all animal breed info for frontend"""
    info = {}
    for animal, data in ANIMAL_BREEDS.items():
        info[animal] = {
            "breeds": [b['name'] for b in data['breeds']],
            "subsidy_count": len(data['subsidy_schemes']),
            "loan_count": len(data['loan_schemes'])
        }
    return jsonify(info)

@app.route('/health')
def health():
    return jsonify({
        "status": "ok",
        "db": db is not None,
        "animals_supported": list(ANIMAL_BREEDS.keys())
    })

if __name__ == '__main__':
    logger.info("🌾 Starting FarmWise Server on http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)
