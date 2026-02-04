import os
import re
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)

# --- Helpers ---
def _parse_timeline_time_key(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)

    text = str(value).strip()
    if not text:
        return None

    text = text.replace("–", "-").replace("—", "-")
    m = re.match(
        r"^(?P<y1>\d{4})(?:[./-](?P<m1>\d{1,2}))?(?:[./-](?P<d1>\d{1,2}))?(?:\s*-\s*(?P<y2>\d{4})(?:[./-](?P<m2>\d{1,2}))?(?:[./-](?P<d2>\d{1,2}))?)?$",
        text
    )
    if not m:
        return None

    year = int(m.group("y1"))
    month = int(m.group("m1") or 1)
    day = int(m.group("d1") or 1)
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None

    return year * 10000 + month * 100 + day


def _timeline_sort_key(item, order):
    time_value = item.get("timestamp") or item.get("date") or item.get("year")
    key = _parse_timeline_time_key(time_value)
    invalid = key is None
    if order == "asc":
        return (invalid, key if key is not None else 0)
    return (invalid, -(key if key is not None else 0))


# --- Models ---
class Timeline(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.String(10), nullable=False)
    type = db.Column(db.String(20), nullable=False) # work, education, project
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    side = db.Column(db.String(10), nullable=False) # left, right

    def to_dict(self):
        return {
            'id': self.id,
            'year': self.year,
            'type': self.type,
            'title': self.title,
            'description': self.description,
            'side': self.side
        }

class Gallery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(200), nullable=False)
    caption = db.Column(db.String(100))

    def to_dict(self):
        return {'id': self.id, 'url': self.url, 'caption': self.caption}

class WeChat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    date = db.Column(db.String(20), nullable=False)
    url = db.Column(db.String(200), nullable=False)
    cover_image = db.Column(db.String(200), nullable=True) # New field for preview image

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'summary': self.summary,
            'date': self.date,
            'url': self.url,
            'cover_image': self.cover_image or 'https://images.unsplash.com/photo-1614624532983-4ce03382d63d?q=80&w=2662&auto=format&fit=crop' # Default gradient placeholder
        }

# --- Routes ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/admin')
def admin():
    return render_template('admin.html')

# --- API Endpoints ---

# Data Retrieval (All in one for initial load)
@app.route('/api/data', methods=['GET'])
def get_data():
    order = (request.args.get("timeline_order") or "desc").lower()
    if order not in ("asc", "desc"):
        order = "desc"

    timeline = [item.to_dict() for item in Timeline.query.all()]
    timeline.sort(key=lambda x: _timeline_sort_key(x, order))
    gallery = [item.to_dict() for item in Gallery.query.all()]
    wechat = [item.to_dict() for item in WeChat.query.all()]
    return jsonify({'timeline': timeline, 'gallery': gallery, 'wechat': wechat})

# Timeline CRUD
@app.route('/api/timeline', methods=['POST'])
def add_timeline():
    data = request.json
    new_item = Timeline(
        year=data['year'],
        type=data['type'],
        title=data['title'],
        description=data['description'],
        side=data['side']
    )
    db.session.add(new_item)
    db.session.commit()
    return jsonify(new_item.to_dict())

@app.route('/api/timeline/<int:id>', methods=['DELETE'])
def delete_timeline(id):
    item = Timeline.query.get_or_404(id)
    db.session.delete(item)
    db.session.commit()
    return '', 204

@app.route('/api/timeline/<int:id>', methods=['PUT'])
def update_timeline(id):
    item = Timeline.query.get_or_404(id)
    data = request.json
    item.year = data.get('year', item.year)
    item.type = data.get('type', item.type)
    item.title = data.get('title', item.title)
    item.description = data.get('description', item.description)
    item.side = data.get('side', item.side)
    db.session.commit()
    return jsonify(item.to_dict())

# Gallery CRUD
@app.route('/api/gallery', methods=['POST'])
def add_gallery():
    data = request.json
    new_item = Gallery(url=data['url'], caption=data.get('caption', ''))
    db.session.add(new_item)
    db.session.commit()
    return jsonify(new_item.to_dict())

@app.route('/api/gallery/<int:id>', methods=['DELETE'])
def delete_gallery(id):
    item = Gallery.query.get_or_404(id)
    # Optional: Delete file from filesystem if it's local
    db.session.delete(item)
    db.session.commit()
    return '', 204

@app.route('/api/gallery/<int:id>', methods=['PUT'])
def update_gallery(id):
    item = Gallery.query.get_or_404(id)
    data = request.json
    item.url = data.get('url', item.url)
    item.caption = data.get('caption', item.caption)
    db.session.commit()
    return jsonify(item.to_dict())

# WeChat CRUD
@app.route('/api/wechat', methods=['POST'])
def add_wechat():
    data = request.json
    new_item = WeChat(
        title=data['title'],
        summary=data['summary'],
        date=data['date'],
        url=data['url'],
        cover_image=data.get('cover_image')
    )
    db.session.add(new_item)
    db.session.commit()
    return jsonify(new_item.to_dict())

@app.route('/api/wechat/<int:id>', methods=['DELETE'])
def delete_wechat(id):
    item = WeChat.query.get_or_404(id)
    db.session.delete(item)
    db.session.commit()
    return '', 204

@app.route('/api/wechat/<int:id>', methods=['PUT'])
def update_wechat(id):
    item = WeChat.query.get_or_404(id)
    data = request.json
    item.title = data.get('title', item.title)
    item.summary = data.get('summary', item.summary)
    item.date = data.get('date', item.date)
    item.url = data.get('url', item.url)
    item.cover_image = data.get('cover_image', item.cover_image)
    db.session.commit()
    return jsonify(item.to_dict())

# Metadata Fetcher
@app.route('/api/fetch-metadata', methods=['POST'])
def fetch_metadata():
    url = request.json.get('url')
    if not url:
        return jsonify({'error': 'URL required'}), 400
    
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        title = soup.find('meta', property='og:title')
        title = title['content'] if title else soup.title.string if soup.title else ''
        
        description = soup.find('meta', property='og:description')
        description = description['content'] if description else ''
        
        image = soup.find('meta', property='og:image')
        image = image['content'] if image else ''
        
        # WeChat specific fallbacks
        if 'weixin.qq.com' in url:
            if not title:
                title_tag = soup.find('h1', class_='rich_media_title')
                title = title_tag.get_text(strip=True) if title_tag else ''
            if not description:
                 desc_tag = soup.find('meta', attrs={'name': 'description'})
                 description = desc_tag['content'] if desc_tag else ''

        return jsonify({
            'title': title,
            'summary': description[:200] + '...' if len(description) > 200 else description,
            'cover_image': image
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# File Upload
@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    if file:
        filename = secure_filename(file.filename)
        # Add timestamp to filename to avoid collisions
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{timestamp}_{filename}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        file_url = f"/static/uploads/{filename}"
        return jsonify({'url': file_url})

# Init DB with Dummy Data if empty
def init_db():
    with app.app_context():
        db.create_all()
        if not Timeline.query.first():
            # Add some dummy data
            db.session.add(Timeline(year="2024", type="work", title="高级前端工程师", description="负责公司核心产品的架构重构与性能优化。", side="left"))
            db.session.add(Timeline(year="2023", type="education", title="硕士学位", description="计算机科学与技术。", side="right"))
            db.session.add(Gallery(url="https://images.unsplash.com/photo-1506744038136-46273834b3fb", caption="Nature"))
            db.session.add(WeChat(title="如何保持高效的 Coding 状态", summary="分享我在日常开发中保持专注和高效的几个小技巧...", date="2024-02-04", url="#", cover_image="https://images.unsplash.com/photo-1498050108023-c5249f4df085?auto=format&fit=crop&w=800&q=80"))
            db.session.commit()
            print("Database initialized with dummy data.")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
