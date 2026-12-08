import os
import time
from sqlalchemy import ForeignKey, create_engine, String, Text, Float, Integer, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

engine=create_engine(os.getenv('DATABASE_URL','sqlite:///repolens.db'),pool_pre_ping=True)
Session=sessionmaker(engine,expire_on_commit=False)
class Base(DeclarativeBase): pass
class Scan(Base):
    __tablename__='scans'
    id: Mapped[str]=mapped_column(String(36),primary_key=True)
    owner: Mapped[str]=mapped_column(String(64),index=True)
    repository: Mapped[str]=mapped_column(String(150))
    status: Mapped[str]=mapped_column(String(24),default='queued',index=True)
    created: Mapped[float]=mapped_column(Float,default=time.time,index=True)
    updated: Mapped[float]=mapped_column(Float,default=time.time)
    attempts: Mapped[int]=mapped_column(Integer,default=0)
    error: Mapped[str|None]=mapped_column(Text,nullable=True)
    report: Mapped[dict|None]=mapped_column(JSON,nullable=True)

class AuditChoice(Base):
    __tablename__ = 'audit_choices'
    scan_id: Mapped[str] = mapped_column(ForeignKey('scans.id', ondelete='CASCADE'), primary_key=True)
    mode: Mapped[str] = mapped_column(String(8))

def init_db(): Base.metadata.create_all(engine)

def serialize(scan,detail=False):
    result={k:getattr(scan,k) for k in ('id','repository','status','created','updated','error')}
    result['score']=scan.report.get('score') if scan.report else None
    if detail: result['report']=scan.report
    return result
