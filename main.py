import json
import datetime
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from passlib.context import CryptContext
import jwt
import executor
import models
from database import engine, get_db
from pydantic import BaseModel
from typing import List, Dict

models.Base.metadata.create_all(bind=engine)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

SECRET_KEY = "super_secret_refal_key"
ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


class RegisterSchema(BaseModel):
    login: str
    email: str
    password: str


@app.post("/register")
def register(user: RegisterSchema, db: Session = Depends(get_db)):
    if db.query(models.User).filter(models.User.login == user.login).first():
        raise HTTPException(status_code=400, detail="Логин уже занят")
    if db.query(models.User).filter(models.User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email уже используется")
    new_ns = models.Namespace(nsName=user.login, type="USER")
    db.add(new_ns)
    db.flush()
    hashed_pw = pwd_context.hash(user.password)
    new_user = models.User(login=user.login, email=user.email, password=hashed_pw)
    db.add(new_user)
    db.commit()
    return {"message": "Успешная регистрация"}


@app.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.login == form_data.username).first()
    if not user or not pwd_context.verify(form_data.password, user.password):
        raise HTTPException(status_code=400, detail="Неверный логин или пароль")
    token = jwt.encode(
        {"sub": user.login, "email": user.email, "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24)},
        SECRET_KEY, algorithm=ALGORITHM)
    return {"access_token": token, "token_type": "bearer"}


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        login, email = payload.get("sub"), payload.get("email")
        if not login or not email or not db.query(models.User).filter(models.User.login == login).first():
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Устаревший токен")
        return {"sub": login, "email": email}
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Невалидный токен")


def check_project_access(db, proj_id, user, required_roles=None):
    proj = db.query(models.Project).filter(models.Project.projectId == proj_id).first()
    if not proj: raise HTTPException(status_code=404, detail="Проект не найден")
    if proj.nsName == user["sub"]: return proj, "owner"
    member = db.query(models.ProjectMember).filter(models.ProjectMember.projectId == proj_id,
                                                   models.ProjectMember.userEmail == user["email"]).first()
    if not member or (required_roles and member.role not in required_roles):
        raise HTTPException(status_code=403, detail="Нет доступа")
    return proj, member.role


@app.get("/api/projects")
def get_projects(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    my_projs = db.query(models.Project).filter(models.Project.nsName == user["sub"]).all()
    shared_members = db.query(models.ProjectMember).filter(models.ProjectMember.userEmail == user["email"]).all()

    owned = [{"projectId": p.projectId, "projectName": p.projectName, "role": "owner"} for p in my_projs]
    shared = []
    for m in shared_members:
        p = db.query(models.Project).filter(models.Project.projectId == m.projectId).first()
        if p: shared.append({"projectId": p.projectId, "projectName": p.projectName, "role": m.role})

    return {"owned": owned, "shared": shared}


@app.post("/api/projects")
def create_project(name: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    new_project = models.Project(nsName=user["sub"], projectName=name, description="")
    db.add(new_project)
    db.flush()
    init_version = models.Version(projectId=new_project.projectId, versionNumber=1, commitDescription="Init",
                                  projectState={})
    db.add(init_version)
    db.commit()
    return new_project


@app.put("/api/projects/{proj_id}")
def rename_project(proj_id: int, new_name: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    proj, _ = check_project_access(db, proj_id, user, ["owner", "editor"])
    proj.projectName = new_name
    db.commit()
    return {"status": "ok", "new_name": new_name}


@app.put("/api/files/{file_id}")
def rename_file(file_id: int, new_name: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    file_node = db.query(models.File).filter(models.File.fileId == file_id).first()
    if not file_node:
        raise HTTPException(status_code=404, detail="Файл не найден")
    check_project_access(db, file_node.projectId, user, ["owner", "editor"])
    file_node.fileName = new_name
    db.commit()
    return {"status": "ok"}


@app.get("/api/projects/{proj_id}/members")
def get_members(proj_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user)
    return db.query(models.ProjectMember).filter(models.ProjectMember.projectId == proj_id).all()


@app.post("/api/projects/{proj_id}/members")
def invite_member(proj_id: int, email: str, role: str, user: dict = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user, ["owner"])
    if not db.query(models.User).filter(models.User.email == email).first():
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if db.query(models.ProjectMember).filter(models.ProjectMember.projectId == proj_id,
                                             models.ProjectMember.userEmail == email).first():
        raise HTTPException(status_code=400, detail="Уже в проекте")
    db.add(models.ProjectMember(projectId=proj_id, userEmail=email, role=role))
    db.commit()
    return {"status": "ok"}


@app.delete("/api/projects/{proj_id}/members/{email}")
def remove_member(proj_id: int, email: str, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user, ["owner"])
    db.query(models.ProjectMember).filter(models.ProjectMember.projectId == proj_id,
                                          models.ProjectMember.userEmail == email).delete()
    db.commit()
    return {"status": "ok"}


@app.put("/api/projects/{proj_id}/members/{email}")
def update_member_role(proj_id: int, email: str, role: str, user: dict = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user, ["owner"])
    member = db.query(models.ProjectMember).filter(models.ProjectMember.projectId == proj_id,
                                                   models.ProjectMember.userEmail == email).first()
    if not member:
        raise HTTPException(status_code=404, detail="Участник не найден")
    if role not in ["editor", "viewer"]:
        raise HTTPException(status_code=400, detail="Недопустимая роль")
    member.role = role
    db.commit()
    return {"status": "ok", "new_role": role}


@app.post("/api/files")
def create_file(proj_id: int, name: str, is_folder: int, parent_id: int = None, user: dict = Depends(get_current_user),
                db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user, ["owner", "editor"])
    new_file = models.File(projectId=proj_id, fileName=name, is_folder=is_folder, parent_id=parent_id)
    db.add(new_file)
    db.commit()
    return new_file


@app.delete("/api/files/{file_id}")
def delete_file(file_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    file_node = db.query(models.File).filter(models.File.fileId == file_id).first()
    if not file_node: return {"status": "ok"}
    check_project_access(db, file_node.projectId, user, ["owner", "editor"])

    def recursive_delete(fid):
        for c in db.query(models.File).filter(models.File.parent_id == fid).all(): recursive_delete(c.fileId)
        db.query(models.File).filter(models.File.fileId == fid).delete()

    recursive_delete(file_id)
    db.commit()
    return {"status": "ok"}


class PushRequest(BaseModel):
    version: int
    files: Dict[int, str]
    commit_message: str = "Обновление файлов"


class PullRequest(BaseModel):
    version: int
    files: Dict[int, str]


def parse_safe_dict(raw_data):
    """Гарантированно превращает любую входную переменную в словарь Python."""
    if not raw_data:
        return {}
    if type(raw_data) is dict:
        return raw_data
    if type(raw_data) is str:
        try:
            parsed = json.loads(raw_data)
            if type(parsed) is str:
                parsed = json.loads(parsed)
            if type(parsed) is dict:
                return parsed
        except Exception:
            pass
    return {}


@app.post("/api/projects/{proj_id}/pull")
def pull_project(proj_id: int, req: PullRequest, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    proj, _ = check_project_access(db, proj_id, user)
    server_files = db.query(models.File).filter(models.File.projectId == proj_id).all()

    if proj.version <= req.version:
        return {"version": proj.version, "files": server_files}

    base_version = db.query(models.Version).filter(
        models.Version.projectId == proj_id,
        models.Version.versionNumber == req.version
    ).first()

    raw_state = base_version.projectState if base_version else None
    base_state = parse_safe_dict(raw_state)

    added_conflict_files = False

    for sf in server_files:
        if sf.is_folder:
            continue

        fid_str = str(sf.fileId)
        server_text = sf.content or ""
        local_text = req.files.get(sf.fileId)

        base_text = base_state.get(fid_str, "")

        is_changed_locally = (local_text is not None and local_text != base_text)

        is_changed_on_server = (server_text != base_text)

        if is_changed_locally and is_changed_on_server and (server_text != local_text):
            new_file = models.File(
                projectId=proj_id,
                fileName=sf.fileName + ".new",
                is_folder=0,
                parent_id=sf.parent_id,
                content=server_text
            )
            db.add(new_file)
            added_conflict_files = True

    if added_conflict_files:
        db.commit()
        server_files = db.query(models.File).filter(models.File.projectId == proj_id).all()

    return {"version": proj.version, "files": server_files}


@app.get("/api/projects/{proj_id}/versions")
def get_project_versions(proj_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user)
    versions = db.query(models.Version).filter(models.Version.projectId == proj_id) \
        .order_by(models.Version.versionNumber.desc()).all()

    result = []
    for v in versions:
        dt_str = v.timestamp.strftime("%Y-%m-%d %H:%M:%S") if v.timestamp else "Неизвестно"
        result.append({
            "versionNumber": v.versionNumber,
            "commitDescription": v.commitDescription,
            "date": dt_str
        })
    return result


@app.post("/api/projects/{proj_id}/push")
def push_project(proj_id: int, req: PushRequest, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    proj, _ = check_project_access(db, proj_id, user, ["owner", "editor"])

    if proj.version != req.version:
        raise HTTPException(status_code=409, detail=f"Конфликт версий (У вас v{req.version}, на сервере v{proj.version}). Сначала сделайте Pull.")

    for f_id, content in req.files.items():
        db.query(models.File).filter(models.File.fileId == int(f_id)).update({"content": content})

    proj.version += 1
    db.flush()

    all_files = db.query(models.File).filter(models.File.projectId == proj_id).all()
    state = {str(f.fileId): f.content for f in all_files if f.is_folder == 0}

    new_version = models.Version(
        projectId=proj_id,
        versionNumber=proj.version,
        commitDescription=req.commit_message,
        projectState=state
    )
    db.add(new_version)
    db.commit()
    return {"status": "ok", "new_version": proj.version}


@app.get("/api/projects/{proj_id}/versions/{v_num}")
def get_version_state(proj_id: int, v_num: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user)
    version = db.query(models.Version).filter(models.Version.projectId == proj_id,
                                              models.Version.versionNumber == v_num).first()

    if not version:
        raise HTTPException(status_code=404, detail="Версия не найдена")

    state = parse_safe_dict(version.projectState)
    return {"version": version.versionNumber, "state": state}


class RunProjectRequest(BaseModel):
    compiler: str
    files: Dict[str, str]


@app.get("/api/projects/{proj_id}/logs")
def get_project_logs(proj_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    check_project_access(db, proj_id, user)
    versions = db.query(models.Version).filter(models.Version.projectId == proj_id).all()
    if not versions: return []

    version_ids = [v.versionId for v in versions]
    logs = db.query(models.Log).filter(models.Log.versionId.in_(version_ids)) \
        .order_by(models.Log.datetimeStart.desc()).limit(50).all()

    result = []
    for i, log in enumerate(logs):
        v = next((x for x in versions if x.versionId == log.versionId), None)
        v_num = v.versionNumber if v else 0
        dt_str = log.datetimeStart.strftime("%Y-%m-%d %H:%M:%S") if log.datetimeStart else "Неизвестно"
        result.append({
            "logId": i,
            "versionNumber": v_num,
            "date": dt_str,
            "status": log.status or 0,
            "stdout": log.stdout or "",
            "stderr": log.stderr or ""
        })
    return result


@app.post("/api/projects/{proj_id}/run")
def execute_project(proj_id: int, req: RunProjectRequest, user: dict = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    proj, role = check_project_access(db, proj_id, user)

    result = executor.run_refal_in_docker(req.files, req.compiler)

    try:
        version = db.query(models.Version).filter(
            models.Version.projectId == proj_id,
            models.Version.versionNumber == proj.version
        ).first()

        if not version:
            version = models.Version(projectId=proj_id, versionNumber=proj.version, commitDescription="Запуск проекта",
                                     projectState={})
            db.add(version)
            db.flush()

        new_log = models.Log(
            versionId=version.versionId,
            datetimeStart=datetime.datetime.utcnow(),
            stdout=result.get("stdout", ""),
            stderr=result.get("stderr", ""),
            status=result.get("status", 0)
        )
        db.add(new_log)
        db.commit()

        if role in ["owner", "editor"]:
            generated_files = result.get("generated_files", {})
            files_changed = False

            current_files = db.query(models.File).filter(models.File.projectId == proj_id).all()
            file_map = {f.fileName: f for f in current_files if f.is_folder == 0}

            import os
            for filepath, content in generated_files.items():
                filename = os.path.basename(filepath)

                if filename.endswith(".ref"):
                    continue

                if filename in file_map:
                    if file_map[filename].content != content:
                        file_map[filename].content = content
                        files_changed = True
                else:
                    new_f = models.File(projectId=proj_id, fileName=filename, is_folder=0, parent_id=None,
                                        content=content)
                    db.add(new_f)
                    files_changed = True

            if files_changed:
                proj.version += 1
                db.flush()

                all_files = db.query(models.File).filter(models.File.projectId == proj_id).all()
                state = {str(f.fileId): f.content for f in all_files if f.is_folder == 0}

                new_v = models.Version(
                    projectId=proj_id,
                    versionNumber=proj.version,
                    commitDescription="Сгенерировано во время выполнения",
                    projectState=state
                )
                db.add(new_v)
                db.commit()

    except Exception:
        db.rollback()

    if "generated_files" in result:
        del result["generated_files"]

    return result


@app.get("/")
def read_root(): return FileResponse("static/index.html")