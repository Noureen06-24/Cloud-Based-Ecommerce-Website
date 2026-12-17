# ShopEase – Cloud-Based E-Commerce Website

A Flask and SQLite e-commerce demo with registration/login, product search, shopping cart, demo checkout, and order history.

## Run on Windows

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Features
- User registration and login with hashed passwords
- Product catalogue and search
- Session-based shopping cart
- Demo checkout and order history
- SQLite database initialized automatically

## Note
This is an educational demo. Checkout does not process real payments. Before production deployment, configure a strong secret key via environment variables, add CSRF protection and rate limiting, use a production database, and enable HTTPS. Sample product data is included.
