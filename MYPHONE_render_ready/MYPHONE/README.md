# MYPHONE

A bilingual (Russian/English) smartphone community starter app built with Flask and SQLite.

## Features
- Sign up and sign in (passwords are hashed)
- User profiles with bio and phone model
- Create posts with text, phone model and image uploads
- Like posts and add comments
- Search posts by model, text or username
- RU / EN interface toggle
- Responsive layout for mobile and desktop

## Run locally
1. Install Python 3.10+.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`
4. Set a strong secret key in your environment:
   - macOS/Linux: `export SECRET_KEY='a-long-random-secret'`
   - Windows PowerShell: `$env:SECRET_KEY='a-long-random-secret'`
5. Start: `python app.py`
6. Open http://127.0.0.1:5000

SQLite database is created automatically as `myphone.db`.

## Before public launch
This is a working starter project, not a production-hardened deployment. Before publishing:
- Set a strong unique `SECRET_KEY`; never use the development fallback.
- Turn off Flask debug mode and run behind a production WSGI server (e.g. Gunicorn).
- Add CSRF protection, email verification, password reset and rate limiting.
- Configure HTTPS, secure cookie settings, backups and moderation/reporting tools.
- Store uploads in object storage and validate/re-encode image files.
- Add privacy policy, terms, age guidance and a process for deleting accounts/content.


## Deploy to Render
1. Push the contents of this folder to a GitHub repository.
2. In Render, choose **New → Web Service** and connect that repository.
3. Render detects `render.yaml`; otherwise use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. Add a strong `SECRET_KEY` environment variable in Render.
5. Deploy.

**Important data-storage note:** this starter uses SQLite and saves uploaded images on the local filesystem. On a free ephemeral web-service filesystem, data and uploads may be lost on redeploy/restart. Before inviting real users, migrate to managed PostgreSQL and persistent object storage, and add CSRF protection, email verification, password reset, rate limiting, moderation/reporting, backups, privacy policy and terms.
