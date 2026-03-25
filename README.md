# Folio Blog — Flask App

A full-stack blog with SQLite database, REST API, and Jinja2 templates.

## Setup

```bash
pip install -r requirements.txt
python app.py
```

Visit http://localhost:5000

## Project Structure

```
blog/
├── app.py              # Flask app, DB layer, all routes + API
├── blog.db             # SQLite DB (auto-created on first run)
├── requirements.txt
└── templates/
    ├── base.html       # Nav, styles, create-post modal
    ├── index.html      # Feed with filters + stats
    └── post.html       # Post detail + comments
```

## REST API

### Posts
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET    | /api/posts | List posts. Params: `category`, `user_id`, `sort` (newest/oldest/popular) |
| GET    | /api/posts/<id> | Get single post |
| POST   | /api/posts | Create post. Body: `{user_id, title, body, category}` |
| DELETE | /api/posts/<id> | Delete post + its comments |

### Comments
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET    | /api/posts/<id>/comments | List comments for a post |
| POST   | /api/posts/<id>/comments | Add comment. Body: `{user_id, text}` |
| DELETE | /api/comments/<id> | Delete a comment |

### Example cURL

```bash
# Create a post
curl -X POST http://localhost:5000/api/posts \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u1","title":"Hello World","body":"My first post.","category":"Technology"}'

# Get posts filtered by user + sorted by popular
curl "http://localhost:5000/api/posts?user_id=u1&sort=popular"

# Add a comment
curl -X POST http://localhost:5000/api/posts/p1/comments \
  -H "Content-Type: application/json" \
  -d '{"user_id":"u2","text":"Great post!"}'

# Delete a comment
curl -X DELETE http://localhost:5000/api/comments/<comment_id>
```

## Features
- 100 seeded posts across 5 users × 6 categories
- Filter by category, user ID, sort by newest/oldest/most popular
- Post detail shows author User ID prominently
- Full comment CRUD (add, list, delete)
- REST API + HTML form fallbacks (works without JS)
- SQLite — zero external dependencies beyond Flask
