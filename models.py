from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
import datetime
from database import Base

class Namespace(Base):
    __tablename__ = "namespaces"
    nsName = Column(String(256), primary_key=True, index=True)
    type = Column(String(50), nullable=False) # 'USER' или 'GROUP'

class User(Base):
    __tablename__ = "users"
    login = Column(String(256), ForeignKey("namespaces.nsName"), primary_key=True)
    password = Column(String(256), nullable=False)
    email = Column(String(256), unique=True, nullable=False)

class ProjectMember(Base):
    __tablename__ = "project_members"
    id = Column(Integer, primary_key=True, autoincrement=True)
    projectId = Column(Integer, ForeignKey("projects.projectId", ondelete="CASCADE"), nullable=False)
    userEmail = Column(String(256), ForeignKey("users.email", ondelete="CASCADE"), nullable=False)
    role = Column(String(50), nullable=False) # 'editor', 'viewer'

class Project(Base):
    __tablename__ = "projects"
    projectId = Column(Integer, primary_key=True, autoincrement=True)
    nsName = Column(String(256), ForeignKey("namespaces.nsName"), nullable=False) # Владелец
    projectName = Column(String(256), nullable=False)
    description = Column(Text)
    createDate = Column(DateTime, default=datetime.datetime.utcnow)
    version = Column(Integer, default=1)

class File(Base):
    __tablename__ = "files"
    fileId = Column(Integer, primary_key=True, autoincrement=True)
    projectId = Column(Integer, ForeignKey("projects.projectId", ondelete="CASCADE"), nullable=False)
    fileName = Column(String(256), nullable=False)
    is_folder = Column(Integer, default=0)
    parent_id = Column(Integer, ForeignKey("files.fileId", ondelete="CASCADE"), nullable=True)
    content = Column(Text, default="")

class Version(Base):
    __tablename__ = "versions"
    versionId = Column(Integer, primary_key=True, autoincrement=True)
    projectId = Column(Integer, ForeignKey("projects.projectId", ondelete="CASCADE"), nullable=False)
    versionNumber = Column(Integer, nullable=False)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    commitDescription = Column(String, nullable=False, default="Run execution")
    projectState = Column(JSON, default={}) 

class Log(Base):
    __tablename__ = "logs"
    versionId = Column(Integer, ForeignKey("versions.versionId", ondelete="CASCADE"), primary_key=True)
    datetimeStart = Column(DateTime, primary_key=True, default=datetime.datetime.utcnow)
    stdout = Column(Text)
    stderr = Column(Text)
    status = Column(Integer, nullable=False)