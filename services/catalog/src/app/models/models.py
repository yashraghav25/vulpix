"""SQLAlchemy models for Catalog Service"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime
from ..core.database import Base

class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, index=True)
    user_id = Column(String, index=True, nullable=True)
    description = Column(String, nullable=True)
    modality = Column(String) # TABULAR, IMAGE, etc.
    row_count = Column(Integer)
    column_count = Column(Integer)
    size_bytes = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Metadata
    provenance = Column(JSON, default={}) # Source, lineage
    fingerprint = Column(String, nullable=True)
    
    # Relationships
    columns = relationship("ColumnMetadata", back_populates="dataset", cascade="all, delete-orphan")
    tags = relationship("Tag", back_populates="dataset", cascade="all, delete-orphan")

class ColumnMetadata(Base):
    __tablename__ = "columns"
    
    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(String, ForeignKey("datasets.id"))
    name = Column(String)
    dtype = Column(String)
    is_pii = Column(Boolean, default=False)
    stats = Column(JSON, default={}) # min, max, mean, distinct count
    
    dataset = relationship("Dataset", back_populates="columns")

class Tag(Base):
    __tablename__ = "tags"
    
    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(String, ForeignKey("datasets.id"))
    key = Column(String, index=True)
    value = Column(String)
    
    dataset = relationship("Dataset", back_populates="tags")
