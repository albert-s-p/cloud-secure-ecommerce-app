import requests
import mysql.connector
import boto3
import os
from dotenv import load_dotenv

load_dotenv()

# ── Load all from .env ────────────────────────────────────────────────
PEXELS_API_KEY = os.getenv('PEXELS_API_KEY')

s3 = boto3.client(
    's3',
    region_name           = os.getenv('AWS_REGION'),
    aws_access_key_id     = os.getenv('AWS_ACCESS_KEY'),
    aws_secret_access_key = os.getenv('AWS_SECRET_KEY')
)

BUCKET = os.getenv('AWS_BUCKET')
REGION = os.getenv('AWS_REGION')

db = mysql.connector.connect(
    host     = os.getenv('DB_HOST'),
    user     = os.getenv('DB_USER'),
    password = os.getenv('DB_PASSWORD'),
    database = os.getenv('DB_NAME')
)
cur = db.cursor()

# ── 50 products with search keywords ─────────────────────────────────
product_keywords = {
    'Basmati Rice'      : 'basmati rice grains',
    'Wheat Flour'       : 'wheat flour white',
    'Sooji / Rava'      : 'semolina flour bowl',
    'Poha'              : 'flattened rice poha',
    'Oats'              : 'oats breakfast bowl',
    'Toor Dal'          : 'yellow lentils bowl',
    'Moong Dal'         : 'mung beans green',
    'Chana Dal'         : 'chickpea lentils yellow',
    'Masoor Dal'        : 'red lentils bowl',
    'Rajma'             : 'red kidney beans',
    'Tomato'            : 'fresh red tomato',
    'Onion'             : 'fresh onion vegetable',
    'Potato'            : 'fresh potato vegetable',
    'Carrot'            : 'fresh orange carrot',
    'Cabbage'           : 'fresh green cabbage',
    'Spinach'           : 'fresh green spinach',
    'Green Chilli'      : 'green chilli pepper',
    'Ginger'            : 'fresh ginger root',
    'Garlic'            : 'fresh garlic cloves',
    'Banana'            : 'fresh yellow banana',
    'Apple'             : 'fresh red apple fruit',
    'Mango'             : 'fresh yellow mango',
    'Orange'            : 'fresh orange fruit',
    'Coconut'           : 'fresh coconut tropical',
    'Milk'              : 'fresh white milk glass',
    'Curd'              : 'yogurt curd white bowl',
    'Paneer'            : 'paneer cottage cheese',
    'Butter'            : 'butter yellow block',
    'Ghee'              : 'ghee clarified butter jar',
    'Turmeric Powder'   : 'turmeric yellow powder',
    'Red Chilli Powder' : 'red chilli powder spice',
    'Coriander Powder'  : 'coriander powder spice',
    'Cumin Seeds'       : 'cumin seeds spice',
    'Mustard Seeds'     : 'mustard seeds small',
    'Garam Masala'      : 'garam masala spice mix',
    'Sunflower Oil'     : 'sunflower cooking oil',
    'Coconut Oil'       : 'coconut oil jar',
    'Groundnut Oil'     : 'peanut oil bottle',
    'Sugar'             : 'white sugar crystals',
    'Salt'              : 'white sea salt',
    'Tea Powder'        : 'tea leaves dry',
    'Coffee Powder'     : 'ground coffee powder',
    'Coconut Water'     : 'coconut water drink',
    'Tamarind'          : 'tamarind fruit pod',
    'Tomato Ketchup'    : 'tomato ketchup sauce bottle',
    'Pickle'            : 'pickle jar indian',
    'Papad'             : 'papadum indian crispy',
    'Chakli'            : 'chakli indian snack spiral',
    'Biscuits'          : 'biscuits cookies snack',
    'Bread'             : 'fresh bread loaf white',
}

def search_pexels(keyword):
    try:
        url      = f"https://api.pexels.com/v1/search?query={keyword}&per_page=1&orientation=square"
        headers  = {'Authorization': PEXELS_API_KEY}
        response = requests.get(url, headers=headers, timeout=10)
        data     = response.json()

        if data.get('photos') and len(data['photos']) > 0:
            return data['photos'][0]['src']['medium']
        return None

    except Exception as e:
        print(f"    Pexels search error: {str(e)}")
        return None

print("Fetching images from Pexels and uploading to S3...")
print("=" * 55)

success_count = 0
fail_count    = 0

for product_name, keyword in product_keywords.items():
    try:
        # ── Search Pexels for image URL ───────────────────────────
        image_url = search_pexels(keyword)

        if not image_url:
            print(f"❌ {product_name} — not found on Pexels")
            fail_count += 1
            continue

        # ── Download image ────────────────────────────────────────
        headers  = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(
            image_url,
            stream         = True,
            timeout        = 15,
            headers        = headers,
            allow_redirects= True
        )

        if response.status_code != 200:
            print(f"❌ {product_name} — download failed "
                  f"({response.status_code})")
            fail_count += 1
            continue

        # ── Upload to S3 ──────────────────────────────────────────
        filename = (
            f"products/"
            f"{product_name.lower().replace(' ', '_').replace('/', '_')}.jpg"
        )

        s3.upload_fileobj(
            response.raw,
            BUCKET,
            filename,
            ExtraArgs={'ContentType': 'image/jpeg'}
        )

        s3_url = (
            f"https://{BUCKET}.s3.{REGION}"
            f".amazonaws.com/{filename}"
        )

        # ── Update MySQL ──────────────────────────────────────────
        cur.execute(
            "UPDATE products SET image = %s WHERE product_name = %s",
            (s3_url, product_name)
        )
        db.commit()
        print(f"✅ {product_name}")
        success_count += 1

    except Exception as e:
        print(f"❌ {product_name} — Error: {str(e)}")
        fail_count += 1

print("=" * 55)
print(f"✅ Success : {success_count} products")
print(f"❌ Failed  : {fail_count} products")
print("Done!")

cur.close()
db.close()