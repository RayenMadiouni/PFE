import requests
import random

API_URL = "http://localhost:8089/api/products"

categories = ["Electronique", "Informatique", "Audio", "Telephonie", "Gaming", "Electromenager", "Photo", "Tablettes"]
seasons = ["summer", "winter", "spring", "fall"]

products = [
    # Electronique
    {"name": "Samsung Galaxy A54", "categoryEnc": "Telephonie", "seasonEnc": "summer", "unitPrice": 1299.0, "costPrice": 950.0, "stockQty": 8, "daysOfStockRemaining": 12.0, "sales7d": 25.0, "sales30d": 95.0, "sales90d": 280.0, "rating": 4.3, "reviewCount": 87, "month": 6, "marginPct": 26.8, "salesGrowthRate": 0.85},
    {"name": "iPhone 15 Pro", "categoryEnc": "Telephonie", "seasonEnc": "summer", "unitPrice": 3499.0, "costPrice": 2800.0, "stockQty": 5, "daysOfStockRemaining": 8.0, "sales7d": 18.0, "sales30d": 72.0, "sales90d": 210.0, "rating": 4.8, "reviewCount": 215, "month": 6, "marginPct": 20.0, "salesGrowthRate": 0.92},
    {"name": "Xiaomi Redmi Note 12", "categoryEnc": "Telephonie", "seasonEnc": "summer", "unitPrice": 699.0, "costPrice": 480.0, "stockQty": 45, "daysOfStockRemaining": 60.0, "sales7d": 5.0, "sales30d": 18.0, "sales90d": 52.0, "rating": 4.1, "reviewCount": 43, "month": 6, "marginPct": 31.3, "salesGrowthRate": 0.05},
    {"name": "Samsung Galaxy S24", "categoryEnc": "Telephonie", "seasonEnc": "spring", "unitPrice": 2999.0, "costPrice": 2200.0, "stockQty": 3, "daysOfStockRemaining": 5.0, "sales7d": 22.0, "sales30d": 88.0, "sales90d": 260.0, "rating": 4.7, "reviewCount": 178, "month": 5, "marginPct": 26.6, "salesGrowthRate": 0.78},
    {"name": "Oppo Reno 10", "categoryEnc": "Telephonie", "seasonEnc": "summer", "unitPrice": 899.0, "costPrice": 650.0, "stockQty": 28, "daysOfStockRemaining": 45.0, "sales7d": 4.0, "sales30d": 15.0, "sales90d": 40.0, "rating": 3.9, "reviewCount": 28, "month": 6, "marginPct": 27.6, "salesGrowthRate": -0.05},

    # Informatique
    {"name": "MacBook Air M2", "categoryEnc": "Informatique", "seasonEnc": "fall", "unitPrice": 4999.0, "costPrice": 3800.0, "stockQty": 6, "daysOfStockRemaining": 10.0, "sales7d": 12.0, "sales30d": 48.0, "sales90d": 145.0, "rating": 4.9, "reviewCount": 312, "month": 9, "marginPct": 24.0, "salesGrowthRate": 0.65},
    {"name": "Dell XPS 13", "categoryEnc": "Informatique", "seasonEnc": "fall", "unitPrice": 3799.0, "costPrice": 2900.0, "stockQty": 40, "daysOfStockRemaining": 70.0, "sales7d": 3.0, "sales30d": 12.0, "sales90d": 35.0, "rating": 4.2, "reviewCount": 65, "month": 9, "marginPct": 23.7, "salesGrowthRate": -0.10},
    {"name": "HP Pavilion 15", "categoryEnc": "Informatique", "seasonEnc": "winter", "unitPrice": 1899.0, "costPrice": 1400.0, "stockQty": 55, "daysOfStockRemaining": 90.0, "sales7d": 2.0, "sales30d": 8.0, "sales90d": 22.0, "rating": 3.8, "reviewCount": 34, "month": 12, "marginPct": 26.3, "salesGrowthRate": -0.15},
    {"name": "Lenovo ThinkPad E15", "categoryEnc": "Informatique", "seasonEnc": "fall", "unitPrice": 2499.0, "costPrice": 1850.0, "stockQty": 4, "daysOfStockRemaining": 7.0, "sales7d": 15.0, "sales30d": 60.0, "sales90d": 175.0, "rating": 4.5, "reviewCount": 142, "month": 9, "marginPct": 26.0, "salesGrowthRate": 0.72},
    {"name": "Asus ROG Strix G15", "categoryEnc": "Gaming", "seasonEnc": "summer", "unitPrice": 3299.0, "costPrice": 2500.0, "stockQty": 7, "daysOfStockRemaining": 9.0, "sales7d": 20.0, "sales30d": 78.0, "sales90d": 230.0, "rating": 4.6, "reviewCount": 198, "month": 6, "marginPct": 24.2, "salesGrowthRate": 0.88},

    # Audio
    {"name": "Sony WH-1000XM5", "categoryEnc": "Audio", "seasonEnc": "winter", "unitPrice": 999.0, "costPrice": 720.0, "stockQty": 35, "daysOfStockRemaining": 55.0, "sales7d": 4.0, "sales30d": 14.0, "sales90d": 38.0, "rating": 4.7, "reviewCount": 256, "month": 12, "marginPct": 27.9, "salesGrowthRate": -0.08},
    {"name": "AirPods Pro 2", "categoryEnc": "Audio", "seasonEnc": "fall", "unitPrice": 1299.0, "costPrice": 950.0, "stockQty": 4, "daysOfStockRemaining": 6.0, "sales7d": 28.0, "sales30d": 110.0, "sales90d": 320.0, "rating": 4.8, "reviewCount": 445, "month": 10, "marginPct": 26.8, "salesGrowthRate": 0.95},
    {"name": "JBL Charge 5", "categoryEnc": "Audio", "seasonEnc": "summer", "unitPrice": 499.0, "costPrice": 360.0, "stockQty": 60, "daysOfStockRemaining": 80.0, "sales7d": 2.0, "sales30d": 7.0, "sales90d": 18.0, "rating": 4.3, "reviewCount": 87, "month": 6, "marginPct": 27.8, "salesGrowthRate": -0.20},
    {"name": "Bose QuietComfort 45", "categoryEnc": "Audio", "seasonEnc": "winter", "unitPrice": 1199.0, "costPrice": 880.0, "stockQty": 3, "daysOfStockRemaining": 5.0, "sales7d": 16.0, "sales30d": 65.0, "sales90d": 190.0, "rating": 4.6, "reviewCount": 189, "month": 11, "marginPct": 26.6, "salesGrowthRate": 0.70},

    # Gaming
    {"name": "PlayStation 5", "categoryEnc": "Gaming", "seasonEnc": "winter", "unitPrice": 2999.0, "costPrice": 2200.0, "stockQty": 2, "daysOfStockRemaining": 3.0, "sales7d": 35.0, "sales30d": 140.0, "sales90d": 420.0, "rating": 4.9, "reviewCount": 678, "month": 12, "marginPct": 26.6, "salesGrowthRate": 0.98},
    {"name": "Nintendo Switch OLED", "categoryEnc": "Gaming", "seasonEnc": "summer", "unitPrice": 1599.0, "costPrice": 1150.0, "stockQty": 5, "daysOfStockRemaining": 8.0, "sales7d": 22.0, "sales30d": 88.0, "sales90d": 260.0, "rating": 4.7, "reviewCount": 423, "month": 7, "marginPct": 28.1, "salesGrowthRate": 0.80},
    {"name": "Xbox Series X", "categoryEnc": "Gaming", "seasonEnc": "winter", "unitPrice": 2599.0, "costPrice": 1950.0, "stockQty": 50, "daysOfStockRemaining": 75.0, "sales7d": 3.0, "sales30d": 10.0, "sales90d": 28.0, "rating": 4.5, "reviewCount": 234, "month": 12, "marginPct": 25.0, "salesGrowthRate": -0.12},

    # Photo
    {"name": "Canon EOS R50", "categoryEnc": "Photo", "seasonEnc": "spring", "unitPrice": 2299.0, "costPrice": 1700.0, "stockQty": 9, "daysOfStockRemaining": 14.0, "sales7d": 14.0, "sales30d": 55.0, "sales90d": 165.0, "rating": 4.5, "reviewCount": 112, "month": 4, "marginPct": 26.1, "salesGrowthRate": 0.62},
    {"name": "Sony Alpha A7 III", "categoryEnc": "Photo", "seasonEnc": "spring", "unitPrice": 5499.0, "costPrice": 4200.0, "stockQty": 45, "daysOfStockRemaining": 65.0, "sales7d": 2.0, "sales30d": 7.0, "sales90d": 19.0, "rating": 4.8, "reviewCount": 289, "month": 5, "marginPct": 23.6, "salesGrowthRate": -0.05},

    # Tablettes
    {"name": "iPad Pro 12.9", "categoryEnc": "Tablettes", "seasonEnc": "fall", "unitPrice": 3799.0, "costPrice": 2850.0, "stockQty": 6, "daysOfStockRemaining": 9.0, "sales7d": 18.0, "sales30d": 72.0, "sales90d": 215.0, "rating": 4.8, "reviewCount": 334, "month": 10, "marginPct": 25.0, "salesGrowthRate": 0.75},
    {"name": "Samsung Galaxy Tab S9", "categoryEnc": "Tablettes", "seasonEnc": "summer", "unitPrice": 2499.0, "costPrice": 1850.0, "stockQty": 38, "daysOfStockRemaining": 58.0, "sales7d": 3.0, "sales30d": 11.0, "sales90d": 30.0, "rating": 4.4, "reviewCount": 145, "month": 7, "marginPct": 26.0, "salesGrowthRate": -0.08},

    # Electromenager
    {"name": "Dyson V15 Detect", "categoryEnc": "Electromenager", "seasonEnc": "spring", "unitPrice": 1899.0, "costPrice": 1400.0, "stockQty": 40, "daysOfStockRemaining": 62.0, "sales7d": 3.0, "sales30d": 10.0, "sales90d": 27.0, "rating": 4.6, "reviewCount": 198, "month": 4, "marginPct": 26.3, "salesGrowthRate": -0.10},
    {"name": "Nespresso Vertuo Next", "categoryEnc": "Electromenager", "seasonEnc": "winter", "unitPrice": 499.0, "costPrice": 340.0, "stockQty": 3, "daysOfStockRemaining": 5.0, "sales7d": 25.0, "sales30d": 98.0, "sales90d": 295.0, "rating": 4.5, "reviewCount": 567, "month": 11, "marginPct": 31.9, "salesGrowthRate": 0.90},
]

print(f"Insertion de {len(products)} produits...\n")

success = 0
errors = 0

for p in products:
    try:
        res = requests.post(API_URL, json=p, timeout=5)
        if res.status_code in [200, 201]:
            print(f"  ✅ {p['name']}")
            success += 1
        else:
            print(f"  ❌ {p['name']} — {res.status_code}")
            errors += 1
    except Exception as e:
        print(f"  ❌ {p['name']} — {e}")
        errors += 1

print(f"\n✅ {success} produits insérés avec succès")
print(f"❌ {errors} erreurs")
print("\nMaintenant lance les prédictions :")
print("POST http://localhost:8089/api/predictions/run")
