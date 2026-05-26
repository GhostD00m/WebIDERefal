from sqlalchemy.orm import Session
import models
import datetime


# =====================================================================
# 1. РЕАЛИЗАЦИЯ МНОГОПОЛЬЗОВАТЕЛЬСКОГО ДОСТУПА (RBAC)
# =====================================================================
def check_user_access(db: Session, login: str, project_id: int) -> bool:
    """Проверяет, имеет ли пользователь доступ к проекту"""
    project = db.query(models.Project).filter(models.Project.projectId == project_id).first()
    if not project:
        return False

    # 1. Если проект принадлежит самому пользователю
    if project.nsName == login:
        return True

    # 2. Если проект принадлежит группе, проверяем, состоит ли пользователь в ней
    role = db.query(models.Role).filter(
        models.Role.login == login,
        models.Role.groupName == project.nsName
    ).first()

    if role and role.role in ['admin', 'editor', 'viewer']:
        return True

    return False


# =====================================================================
# 2. СИСТЕМА ХРАНЕНИЯ ВЕРСИЙ И УПРАВЛЕНИЯ ФАЙЛАМИ
# =====================================================================
def commit_new_version(db: Session, project_id: int, commit_desc: str, files_data: dict):
    """
    Создает новую версию проекта.
    files_data = {file_id_1: "код рефала 1", file_id_2: "код рефала 2"}
    """
    last_version = db.query(models.Version).filter(
        models.Version.projectId == project_id
    ).order_by(models.Version.versionNumber.desc()).first()

    new_version_num = (last_version.versionNumber + 1) if last_version else 1

    new_version = models.Version(
        projectId=project_id,
        versionNumber=new_version_num,
        commitDescription=commit_desc
    )
    db.add(new_version)
    db.flush()

    # Сохраняем контент файлов
    for f_id, code_text in files_data.items():
        content = models.FileContent(
            fileId=f_id,
            versionId=new_version.versionId,
            code=code_text
        )
        db.add(content)

    db.commit()
    return new_version


# =====================================================================
# 3. ПОДСИСТЕМА ЛОГИРОВАНИЯ ЗАПУСКОВ
# =====================================================================
def log_execution(db: Session, version_id: int, stdout: str, stderr: str, status: int):
    """
    Сохраняет результаты компиляции/запуска Рефал-программы
    """
    new_log = models.Log(
        versionId=version_id,
        datetimeStart=datetime.datetime.utcnow(),
        stdout=stdout,
        stderr=stderr,
        status=status
    )
    db.add(new_log)
    db.commit()
    return new_log