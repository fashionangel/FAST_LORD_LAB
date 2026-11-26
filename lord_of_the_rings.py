from datetime import datetime

from fastapi import FastAPI, Form, Request, File, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match
import pandas as pd
import hashlib
import shutil
import uuid
import os

SESSION_LIFE = 3600
white_urls = ["/", "/login", "/register", ""] 
AVATARS = "images"
os.makedirs(AVATARS, exist_ok=True)
AVATARS_TYPES = ["image/jpeg", "image/png", "image/webp"]

app = FastAPI()

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/images", StaticFiles(directory=AVATARS), name="images")
templates = Jinja2Templates(directory="templates")

app.add_middleware(
    SessionMiddleware,
    secret_key="ardachronicles_secret_key",
    max_age=SESSION_LIFE,     
    https_only=False
)

def hash_password(password: str) -> str:  
    return hashlib.sha256(password.encode("utf-8")).hexdigest()  

if not os.path.exists("lord_users.csv"):
    users = [{
        'username': 'admin',
        'password': hash_password('1234' + 'admin'),
        'avatar': 'images/name.png',
        'user_unique_id': 0
    }]
    df = pd.DataFrame(users)
    df.to_csv("lord_users.csv", index=False, encoding="utf-8") 


@app.middleware("http")
async def session_activity_middleware(request: Request, call_next):
    path = request.url.path
    
    if path.startswith("/static") or path in white_urls or path.startswith("/images"):
        return await call_next(request)
    
    route_exists = False
    for route in app.routes:
        match, _ = route.matches(request.scope)
        if match == Match.FULL:
            route_exists = True
            break
    if not route_exists:
        return await call_next(request)
    
    if not request.session.get("username"):
        return templates.TemplateResponse(
            request=request,
            name="403.html",
            status_code=403,
        )
    
    request.session["last_activity"] = str(datetime.now())
    return await call_next(request)

@app.get('/')
def base(request: Request):
    return RedirectResponse(url='/login')

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name='login.html')

@app.post("/login")
def login(request: Request,                          
          password: str = Form(...),
          username: str = Form(...)):
    df = pd.read_csv('lord_users.csv')
    users_new = df.to_dict(orient="records")

    result = 'fuuuuu'
    user_id = None

    for i in users_new:
        if username == i['username'] and hash_password(username + password) == i['password']:
            result = 'correct'
            user_id = i['user_unique_id']
            break

    if result == 'correct':
        request.session["username"] = username
        request.session["password_hash"] = hash_password(username + password)
        request.session["session_starttime"] = str(datetime.now())
        request.session['user_unique_id'] = user_id
        return RedirectResponse(url="/home", status_code=302)
    else:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": "Неверный пароль или логин"}
        )

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request=request, name='register.html')

@app.post("/register")
def register(request: Request,
             password: str = Form(...),
             username: str = Form(...),
             avatar: UploadFile = File(...)):
    df = pd.read_csv('lord_users.csv')
    users_new = df.to_dict(orient="records")

    for i in users_new:
        if username == i['username']:
            return templates.TemplateResponse(
                request=request,
                name="register.html",
                context={"error": "Такое имя уже существует"}
            )

    if not avatar.filename:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "Пожалуйста, выберите фото профиля."}
        )

    if avatar.content_type not in AVATARS_TYPES:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "Неверный формат картинки. Разрешены JPG, PNG и WEBP."}
        )

    ext = os.path.splitext(avatar.filename)[1]
    new_filename = f'{uuid.uuid4()}{ext}'
    file_path = os.path.join(AVATARS, new_filename) 
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(avatar.file, buffer)
    avatar_url = f"/images/{new_filename}"

    new_user = pd.DataFrame([{
        'username': username,
        'password': hash_password(password + username),
        'avatar': avatar_url,
        'user_unique_id': len(users_new)
    }])
    new_user.to_csv('lord_users.csv', mode="a", index=False, header=False, encoding="utf-8")  
    
    request.session['username'] = username
    request.session['password_hash'] = hash_password(password + username)
    request.session['session_starttime'] = str(datetime.now())
    request.session['user_unique_id'] = len(users_new)
    
    return RedirectResponse(url="/home", status_code=302)

@app.get("/home", response_class=HTMLResponse)
def home(request: Request):
    username = request.session.get('username', 'Странник')
    df = pd.read_csv('lord_users.csv')
    users_new = df.to_dict(orient="records")
    user_id = request.session.get('user_unique_id', 0)
    avatar_path = users_new[user_id]['avatar'] if user_id < len(users_new) else 'images/name.png'
    return templates.TemplateResponse(
        request=request,
        name='home.html',
        context={'username': username, 'avatar': avatar_path}
    )

@app.get("/main", response_class=HTMLResponse)
def main_page(request: Request):
    return templates.TemplateResponse(request=request, name='main.html')

@app.get("/profile", response_class=HTMLResponse)
def profile(request: Request):
    username = request.session.get('username', 'Странник')
    df = pd.read_csv('lord_users.csv')
    users_new = df.to_dict(orient="records")
    user_id = request.session.get('user_unique_id', 0)
    avatar_path = users_new[user_id]['avatar'] if user_id < len(users_new) else 'images/name.png'
    return templates.TemplateResponse(
        request=request,
        name='profile.html',
        context={'username': username, 'avatar': avatar_path}
    )

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=302)

@app.exception_handler(404)
def not_found_exception_handler(request: Request, exc: StarletteHTTPException):
    return templates.TemplateResponse(request=request, name="404.html", status_code=404)

@app.get("/403", response_class=HTMLResponse)
def forbidden_page(request: Request):
    return templates.TemplateResponse(request=request, name="403.html", status_code=403)