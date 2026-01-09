"""Core business logic for Catalog Service"""
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional, Dict
from ..models import models, schemas

class CatalogService:

    def __init__(self, db: Session):
        self.db = db

    def register_dataset(self, dataset: schemas.DatasetCreate) -> schemas.DatasetResponse:
        """Register a new dataset or update existing"""
        # Check if exists
        existing = self.db.query(models.Dataset).filter(models.Dataset.id == dataset.id).first()

        if existing:
            # Update logic (simplified: overwrite metadata)
            existing.name = dataset.name
            existing.description = dataset.description
            existing.row_count = dataset.row_count
            existing.column_count = dataset.column_count
            existing.provenance = dataset.provenance
            # Drop old columns/tags to replace
            self.db.query(models.ColumnMetadata).filter(models.ColumnMetadata.dataset_id == dataset.id).delete()
            self.db.query(models.Tag).filter(models.Tag.dataset_id == dataset.id).delete()
            db_dataset = existing
        else:
            # Create new
            db_dataset = models.Dataset(
                id=dataset.id,
                name=dataset.name,
                description=dataset.description,
                modality=dataset.modality,
                row_count=dataset.row_count,
                column_count=dataset.column_count,
                size_bytes=dataset.size_bytes,
                provenance=dataset.provenance,
                fingerprint=dataset.fingerprint
            )
            self.db.add(db_dataset)

        self.db.commit()
        self.db.refresh(db_dataset)

        # Add Columns
        for col in dataset.columns:
            db_col = models.ColumnMetadata(
                dataset_id=db_dataset.id,
                name=col.name,
                dtype=col.dtype,
                is_pii=col.is_pii,
                stats=col.stats
            )
            self.db.add(db_col)

        # Add Tags
        for tag in dataset.tags:
            db_tag = models.Tag(
                dataset_id=db_dataset.id,
                key=tag.key,
                value=tag.value
            )
            self.db.add(db_tag)

        self.db.commit()
        self.db.refresh(db_dataset)
        return db_dataset

    def get_dataset(self, dataset_id: str) -> Optional[models.Dataset]:
        return self.db.query(models.Dataset).filter(models.Dataset.id == dataset_id).first()

    def list_datasets(self, limit: int = 100) -> List[models.Dataset]:
        return self.db.query(models.Dataset).limit(limit).all()

    def get_user_datasets(self, user_id: str, limit: int = 100) -> List[models.Dataset]:
        """Get all datasets uploaded by a specific user"""
        # Query datasets where provenance contains user_id
        return self.db.query(models.Dataset).filter(
            models.Dataset.provenance['user_id'].astext == user_id
        ).limit(limit).all()

    def search_datasets(self, request: schemas.SearchRequest) -> List[models.Dataset]:
        query = self.db.query(models.Dataset)

        if request.query:
            search = f"%{request.query}%"
            query = query.filter(
                or_(
                    models.Dataset.name.ilike(search),
                    models.Dataset.description.ilike(search)
                )
            )

        if request.min_rows:
            query = query.filter(models.Dataset.row_count >= request.min_rows)

        if request.tags:
            for k, v in request.tags.items():
                query = query.join(models.Tag).filter(
                    models.Tag.key == k,
                    models.Tag.value == v
                )

        return query.all()
